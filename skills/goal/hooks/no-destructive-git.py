#!/usr/bin/env python3
"""PreToolUse hook: 作業ツリーや履歴を人手で取り戻せない形で巻き戻す git 操作をブロックする。

goal スキルは複数サイクルを自律的に回す。その途中で「実験の残骸を消す」つもりの
git reset --hard / git clean -f / 作業ツリー全体の checkout・restore は、ユーザーが
目標とは無関係に置いていた未コミットの変更(Step 0 で「触らない」と決めたもの)まで消す。
force push と stash drop / clear、branch -D も同様に履歴を失う。

入力: stdin の JSON。exit 2 でブロックし、stderr がエージェントへのフィードバックになる。

コマンドはシェルと同じ規則で単語に分けてから、git の引数として判定する。文字列のまま
正規表現で探すと、`git clean -d -f` のような書き方の違いを見逃し、コミットメッセージに
操作の名前を書いただけのコマンドを止めてしまう。&& や ; の後続、$( ) と ` ` の中、
bash -c と eval に渡した文字列、シェルに渡したヒアドキュメントも判定する。

対象ファイルを指定した restore / checkout(git restore src/a.ts)は通す —
自分が壊した 1 ファイルを戻す操作まで止めると、作業が進まなくなる。
"""
from __future__ import annotations

import json
import os
import re
import sys

SHELLS = {"bash", "sh", "zsh", "dash", "ksh", "eval", "ssh"}
# git の共通オプションのうち、次の単語を値として取るもの
GLOBAL_WITH_VALUE = {"-C", "-c", "--git-dir", "--work-tree", "--namespace", "--config-env", "--super-prefix"}
WHOLE_TREE = {".", "./", ":/", ":/.", "*", "./*", ":/*"}
HEREDOC = re.compile(r"<<-?\s*(['\"]?)([A-Za-z_][A-Za-z0-9_]*)\1")

RESET = "git reset --hard は、ユーザーが置いていた未コミットの変更ごと作業ツリーを巻き戻します。戻したいファイルだけを git restore <path> で戻すか、コミットを取り消すなら git reset --soft / --mixed を使ってください。"
CLEAN = "git clean -f は、追跡されていないファイル(ユーザーの作業途中のファイルを含む)を消します。消したい実験の残骸だけを rm <path> で消してください。git clean -n で対象を確認するだけなら通ります。"
CHECKOUT = "作業ツリー全体の git checkout は、ユーザーの未コミットの変更まで捨てます。戻したいファイルを指定してください(git restore <path>)。"
SWITCH = "git checkout -f / git switch --discard-changes は、ユーザーの未コミットの変更を捨てて切り替えます。-f を付けずに切り替え、拒否されたら変更を残したまま報告してください。"
RESTORE = "作業ツリー全体の git restore は、ユーザーの未コミットの変更まで捨てます。戻したいファイルを指定してください(git restore <path>)。ステージだけを外す git restore --staged . は通ります。"
PUSH = "force push はリモートの履歴を人手で取り戻せない形で書き換えます。このスキルは push しません。必要ならユーザーに依頼してください。"
STASH = "git stash drop / clear は退避した変更を消します。stash はユーザーの無関係な変更も巻き込んでいる可能性があるため、消さずに残してください。"
BRANCH = "git branch -D / -f はマージされていないコミットへの参照を失わせます。git branch -d(未マージなら拒否される)を使うか、ユーザーに確認してください。"


def strip_heredocs(text: str) -> str:
    """文章として渡すだけのヒアドキュメントの本文を除く。シェルに渡すものと、展開を含むものは残す。"""
    lines = text.split("\n")
    kept: list[str] = []
    i = 0
    while i < len(lines):
        line = lines[i]
        kept.append(line)
        i += 1
        for match in HEREDOC.finditer(line):
            end = next((j for j in range(i, len(lines)) if lines[j].strip() == match.group(2)), None)
            if end is None:
                break
            body = lines[i:end]
            runs = any(re.search(rf"(^|[^\w.-]){shell}($|[^\w.-])", line) for shell in SHELLS)
            expands = not match.group(1) and any("$(" in b or "`" in b for b in body)
            if runs or expands:
                kept += body
            i = end + 1
    return "\n".join(kept)


def skip_single(text: str, i: int) -> int:
    """i は開きの ' の次。閉じの ' の位置を返す。閉じていなければ ValueError。"""
    return text.index("'", i)


def skip_double(text: str, i: int) -> int:
    """i は開きの " の次。閉じの " の位置を返す。"""
    while i < len(text):
        if text[i] == "\\":
            i += 2
        elif text[i] == '"':
            return i
        elif text.startswith("$(", i):
            i = skip_paren(text, i + 2) + 1
        else:
            i += 1
    raise ValueError("引用符が閉じていない")


def skip_paren(text: str, i: int) -> int:
    """i は開きの ( の次。対応する ) の位置を返す。"""
    depth = 1
    while i < len(text):
        c = text[i]
        if c == "\\":
            i += 2
            continue
        if c == "'":
            i = skip_single(text, i + 1)
        elif c == '"':
            i = skip_double(text, i + 1)
        elif c == "(":
            depth += 1
        elif c == ")":
            depth -= 1
            if depth == 0:
                return i
        i += 1
    raise ValueError("括弧が閉じていない")


def parse(text: str) -> tuple[list[list[str]], list[str]]:
    """コマンドを、単語の列(1 コマンドごと)と、$( ) や ` ` の中のコマンドに分ける。"""
    commands: list[list[str]] = []
    nested: list[str] = []
    words: list[str] = []
    word: list[str] | None = None

    def end_word() -> None:
        nonlocal word
        if word is not None:
            words.append("".join(word))
        word = None

    def end_command() -> None:
        nonlocal words
        end_word()
        if words:
            commands.append(words)
        words = []

    i = 0
    while i < len(text):
        c = text[i]
        if c == "\\" and i + 1 < len(text):
            if text[i + 1] != "\n":
                word = (word or []) + [text[i + 1]]
            i += 2
            continue
        if c == "'":
            end = skip_single(text, i + 1)
            word = (word or []) + [text[i + 1 : end]]
            i = end
        elif c == '"':
            end = skip_double(text, i + 1)
            inner = text[i + 1 : end]
            nested += substitutions(inner)
            word = (word or []) + [re.sub(r'\\([\\"$`])', r"\1", inner)]
            i = end
        elif text.startswith("$(", i):
            end = skip_paren(text, i + 2)
            nested.append(text[i + 2 : end])
            word = (word or []) + ["$()"]
            i = end
        elif c == "`":
            end = text.index("`", i + 1)
            nested.append(text[i + 1 : end])
            word = (word or []) + ["$()"]
            i = end
        elif c == "&" and (text[i - 1 : i] in ("<", ">") or text[i + 1 : i + 2] == ">"):
            end_word()  # 2>&1 や &> はリダイレクトで、コマンドの区切りではない
        elif c in "<>" or c in " \t":
            end_word()
        elif c in ";|&()\n":
            end_command()
        elif c == "#" and word is None:
            while i + 1 < len(text) and text[i + 1] != "\n":
                i += 1
        else:
            word = (word or []) + [c]
        i += 1
    end_command()
    return commands, nested


def substitutions(text: str) -> list[str]:
    """二重引用符の中の $( ) と ` ` の中身。"""
    found: list[str] = []
    i = 0
    while i < len(text):
        if text[i] == "\\":
            i += 2
            continue
        if text.startswith("$(", i):
            end = skip_paren(text, i + 2)
            found.append(text[i + 2 : end])
            i = end
        elif text[i] == "`":
            end = text.index("`", i + 1)
            found.append(text[i + 1 : end])
            i = end
        i += 1
    return found


def options(args: list[str], with_value: str = "", long_with_value: tuple[str, ...] = ()) -> tuple[set[str], list[str]]:
    """引数を、オプション(短いものは 1 文字ずつ)と、それ以外に分ける。with_value は値を取る短いオプション。"""
    flags: set[str] = set()
    rest: list[str] = []
    i = 0
    while i < len(args):
        arg = args[i]
        if arg == "--":
            rest += args[i + 1 :]
            break
        if arg.startswith("--"):
            flags.add(arg.split("=", 1)[0])
            if arg in long_with_value:
                i += 1
        elif arg.startswith("-") and len(arg) > 1:
            for pos, letter in enumerate(arg[1:], start=1):
                flags.add("-" + letter)
                if letter in with_value:
                    if pos == len(arg) - 1:
                        i += 1
                    break
        else:
            rest.append(arg)
        i += 1
    return flags, rest


def judge(args: list[str]) -> str | None:
    """git に続く引数を見て、止める理由を返す。通してよければ None。"""
    i = 0
    while i < len(args) and args[i].startswith("-"):
        i += 2 if args[i] in GLOBAL_WITH_VALUE else 1
    if i >= len(args):
        return None
    sub, rest = args[i], args[i + 1 :]

    if sub == "reset" and "--hard" in rest:
        return RESET
    if sub == "clean":
        flags, _ = options(rest, "e", ("--exclude",))
        if flags & {"-f", "--force"} and not flags & {"-n", "--dry-run"}:
            return CLEAN
    if sub == "checkout":
        flags, paths = options(rest, "bB")
        if flags & {"-f", "--force"}:
            return SWITCH
        if WHOLE_TREE & set(paths):
            return CHECKOUT
    if sub == "switch":
        flags, _ = options(rest, "cC")
        if flags & {"-f", "--force", "--discard-changes"}:
            return SWITCH
    if sub == "restore":
        flags, paths = options(rest, "s", ("--source",))
        only_staged = flags & {"-S", "--staged"} and not flags & {"-W", "--worktree"}
        if WHOLE_TREE & set(paths) and not only_staged:
            return RESTORE
    if sub == "push":
        flags, refs = options(rest, "o", ("--push-option", "--repo", "--receive-pack", "--exec"))
        if flags & {"-f", "--force", "--force-with-lease", "--force-if-includes"} or any(r.startswith("+") for r in refs):
            return PUSH
    if sub == "stash" and rest[:1] in (["drop"], ["clear"]):
        return STASH
    if sub == "branch":
        flags, _ = options(rest, "u")
        if flags & {"-D", "-f", "--force"}:
            return BRANCH
    return None


def inspect(text: str, depth: int = 0) -> str | None:
    if depth > 5:
        return None
    text = strip_heredocs(text)
    try:
        commands, nested = parse(text)
    except ValueError:
        # シェルとして読めないときは、引用符を無視して区切る。見逃すより、余分に止める
        bare = re.sub(r"['\"`]", " ", text.replace("\\\n", " "))
        commands, nested = [part.split() for part in re.split(r"[;|&()\n]", bare)], []

    for words in commands:
        for i, word in enumerate(words):
            name = os.path.basename(word)
            if name == "git":
                reason = judge(words[i + 1 :])
                if reason:
                    return reason
            elif name in SHELLS:
                nested += [w for w in words[i + 1 :] if re.search(r"\s", w)]
    for command in nested:
        reason = inspect(command, depth + 1)
        if reason:
            return reason
    return None


def main() -> int:
    try:
        command = (json.load(sys.stdin).get("tool_input") or {}).get("command")
    except (ValueError, AttributeError):
        return 0
    if not isinstance(command, str) or "git" not in command:
        return 0
    reason = inspect(command)
    if reason:
        print(reason, file=sys.stderr)
        return 2
    return 0


if __name__ == "__main__":
    sys.exit(main())
