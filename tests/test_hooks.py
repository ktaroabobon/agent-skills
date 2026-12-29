"""スキルの PreToolUse hook に JSON を渡し、止めるもの(exit 2)と通すもの(exit 0)を確かめる。

実行: python3 -m unittest discover -s tests -v
"""
from __future__ import annotations

import json
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

SKILLS = Path(__file__).resolve().parent.parent / "skills"
BLOCK, PASS = 2, 0


def run_hook(script: str, command: str) -> subprocess.CompletedProcess:
    path = SKILLS / script
    runner = [sys.executable] if path.suffix == ".py" else ["bash"]
    payload = json.dumps({"tool_name": "Bash", "tool_input": {"command": command}})
    return subprocess.run([*runner, str(path)], input=payload, capture_output=True, text=True, timeout=30)


class HookCase(unittest.TestCase):
    def check(self, script: str, expected: int, commands: list[str]) -> None:
        for command in commands:
            with self.subTest(script=script, command=command):
                done = run_hook(script, command)
                self.assertEqual(done.returncode, expected, done.stderr)
                # 止めるときは、次にどうするかを stderr で伝える
                self.assertEqual(bool(done.stderr.strip()), expected == BLOCK)


class NoDestructiveGit(HookCase):
    SCRIPT = "goal/hooks/no-destructive-git.py"

    def test_作業ツリーか履歴を失う操作を止める(self) -> None:
        self.check(self.SCRIPT, BLOCK, [
            "git reset --hard",
            "git reset HEAD~1 --hard",
            "git clean -f",
            "git clean -fd",
            "git clean -xdf",
            "git clean --force",
            "git checkout .",
            "git checkout -- .",
            "git restore .",
            "git restore --staged --worktree .",
            "git restore -SW .",
            "git push --force",
            "git push -f origin x",
            "git push origin x --force-with-lease",
            "git push --force-with-lease=x origin x",
            "git stash drop",
            "git stash clear",
            "git branch -D x",
            "git branch --delete --force x",
        ])

    def test_オプションの書き方を変えても止める(self) -> None:
        self.check(self.SCRIPT, BLOCK, [
            "git -C /tmp/x reset --hard",
            "git -c core.pager=cat reset --hard",
            "git --no-pager -c a=b stash drop",
            "git --git-dir /tmp/x/.git reset --hard",
            "git clean -d -f",
            "git clean -d --force",
            "git clean -e keep -f",
            "git checkout HEAD -- .",
            "git checkout HEAD .",
            "git checkout -f",
            "git checkout --force main",
            "git switch -f main",
            "git switch --discard-changes main",
            "git restore -s HEAD .",
            "git restore --source HEAD .",
            "git restore --source=HEAD :/",
            "git push -fu origin x",
            "git push origin +main",
            "git push origin +x:main",
            "git branch -f main HEAD~3",
        ])

    def test_ほかのコマンドの中にあっても止める(self) -> None:
        self.check(self.SCRIPT, BLOCK, [
            "cd x && git reset --hard",
            "cd x; git clean -fd",
            "cd x\ngit reset --hard",
            "true || git stash clear",
            "(git reset --hard)",
            "{ git reset --hard; }",
            "GIT_DIR=x git reset --hard",
            "sudo git clean -fd",
            "/usr/bin/git reset --hard",
            "git \\\n  reset \\\n  --hard",
            "git reset '--hard'",
            "git reset --hard>/dev/null",
            "git push 2>&1 --force",
            "echo $(git reset --hard)",
            'echo "$(git reset --hard)"',
            "echo `git reset --hard`",
            "bash -c 'git reset --hard'",
            'eval "git reset --hard"',
            "bash <<'EOF'\ngit reset --hard\nEOF",
            "cat <<'EOF' | sh\ngit reset --hard\nEOF",
            "find . -name .git -execdir git clean -fd \\;",
        ])

    def test_引用符が閉じていなくても止める(self) -> None:
        self.check(self.SCRIPT, BLOCK, ["echo it's; git reset --hard"])

    def test_失うものが無い操作は通す(self) -> None:
        self.check(self.SCRIPT, PASS, [
            "ls -la",
            "git status --short",
            "git reset --soft HEAD~1",
            "git reset HEAD a.ts",
            "git clean -n",
            "git clean -nfd",
            "git checkout main",
            "git checkout -b feat/x",
            "git checkout -- src/a.ts",
            "git switch main",
            "git restore src/a.ts",
            "git restore .github/workflows/ci.yml",
            "git restore --staged .",
            "git restore -S .",
            "git push -u origin feat/x",
            "git push origin main 2>&1 | tail -3",
            "git stash",
            "git stash pop",
            "git branch -d x",
            "git branch --show-current",
            "rm -f a.txt && git add .",
            "git add . && tail -f log",
        ])

    def test_操作の名前を文章に書いただけなら通す(self) -> None:
        self.check(self.SCRIPT, PASS, [
            'git commit -m "docs: git reset --hard を止める理由を書く"',
            "git commit -m 'docs: `git clean -fd` の説明'",
            "git commit -F - <<'EOF'\nfix: it's about git reset --hard\nEOF",
            "git commit -m \"$(cat <<'EOF'\nfix: don't run git reset --hard\nEOF\n)\"",
            "grep -rn 'git push --force' docs",
            "ls # git reset --hard",
        ])


class NoNewLabel(HookCase):
    SCRIPT = "create-issue/hooks/no-new-label.sh"

    def test_ラベルの作成を止める(self) -> None:
        self.check(self.SCRIPT, BLOCK, [
            "gh label create x",
            "gh label  create x",
            "gh label clone o/r",
            "gh -R o/r label create x",
            "gh --repo=o/r label create x",
            "gh api -X POST repos/o/r/labels -f name=x",
            "gh api -XPOST repos/o/r/labels -f name=x",
            "gh api --method POST repos/o/r/labels",
            "gh api --method=POST repos/o/r/labels",
            "gh api -X post repos/o/r/labels -f name=x",
        ])

    def test_メソッドを省いた作成も止める(self) -> None:
        # gh api は、フィールドか --input を渡すと既定で POST になる
        self.check(self.SCRIPT, BLOCK, [
            "gh api repos/o/r/labels -f name=x",
            "gh api repos/o/r/labels -F name=x",
            "gh api repos/o/r/labels --field name=x",
            "gh api repos/o/r/labels --raw-field=name=x",
            "gh api repos/o/r/labels --input label.json",
            "gh api \\\n  repos/o/r/labels \\\n  -f name=x",
        ])

    def test_読むだけの操作と起票は通す(self) -> None:
        self.check(self.SCRIPT, PASS, [
            "gh label list --limit 200",
            "gh api repos/o/r/labels",
            "gh api repos/o/r/labels --paginate --jq '.[].name'",
            "gh api -X GET repos/o/r/labels -f per_page=100",
            "gh api --method=GET repos/o/r/labels -f per_page=100",
            "gh api repos/o/r/labels && gh issue create --title x -F body.md",
            "gh issue create --title x --label bug",
        ])


class NoSingleComment(HookCase):
    SCRIPT = "pr-request-changes/hooks/no-single-comment.sh"

    def test_単発のコメントの投稿を止める(self) -> None:
        self.check(self.SCRIPT, BLOCK, [
            "gh api -X POST repos/o/r/pulls/1/comments -f body=x",
            "gh api --method=POST repos/o/r/pulls/1/comments",
            "gh api repos/o/r/pulls/1/comments -f body=x -f path=a.ts",
            "gh api repos/o/r/pulls/1/comments --input a.json",
            "gh api \\\n  repos/o/r/pulls/1/comments \\\n  -f body=x",
        ])

    def test_取得とレビューの投稿は通す(self) -> None:
        self.check(self.SCRIPT, PASS, [
            "gh api repos/o/r/pulls/1/comments",
            "gh api repos/o/r/pulls/1/comments --paginate --jq '.[].body'",
            "gh api -X GET repos/o/r/pulls/1/comments -F per_page=100",
            "gh api -X POST repos/o/r/pulls/1/reviews --input review.json",
            "gh api repos/o/r/pulls/1/reviews --input review.json",
            "gh api repos/o/r/pulls/1/comments; gh issue create -F body.md",
        ])


class NoAiAttribution(HookCase):
    SCRIPTS = [f"{name}/hooks/no-ai-attribution.sh" for name in ("commit", "commit2push", "commit2pr", "goal")]

    def test_4_つのスキルの_hook_が同じ内容である(self) -> None:
        bodies = {(SKILLS / script).read_text(encoding="utf-8") for script in self.SCRIPTS}
        self.assertEqual(len(bodies), 1)

    def test_署名を止める(self) -> None:
        self.check(self.SCRIPTS[0], BLOCK, [
            "git commit -m 'x' -m 'Co-Authored-By: Claude <noreply@anthropic.com>'",
            "gh pr create --body '🤖 Generated with [Claude Code](https://claude.com/claude-code)'",
        ])

    def test_ファイルに書いた署名も止める(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            plain, spaced = Path(tmp, "m.txt"), Path(tmp, "a b.txt")
            for path in (plain, spaced):
                path.write_text("x\n\nCo-Authored-By: Claude <noreply@anthropic.com>\n", encoding="utf-8")
            self.check(self.SCRIPTS[0], BLOCK, [
                f"git commit -F {plain}",
                f'git commit -F "{plain}"',
                f"git commit --file='{plain}'",
                f'git commit -F "{spaced}"',
                f'gh pr create --title x --body-file "{plain}"',
            ])

    def test_本文が長くても止める(self) -> None:
        # pipefail の下で grep -q にパイプで渡すと、一致した時点で書き込み側が失敗し、一致しなかった扱いになる
        body = "Co-Authored-By: Claude <noreply@anthropic.com>\n" + "x" * 80 + "\n"
        self.check(self.SCRIPTS[0], BLOCK, [f"git commit -m '{body + ('y' * 99 + chr(10)) * 5000}'"])

    def test_ツールの名前を書いただけなら通す(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            clean = Path(tmp, "m.txt")
            clean.write_text("docs: Claude Code の設定を直す\n", encoding="utf-8")
            self.check(self.SCRIPTS[0], PASS, [
                "git commit -m 'docs: Claude Code の設定を直す'",
                f'git commit -F "{clean}"',
                "git commit -F /nonexistent",
            ])


if __name__ == "__main__":
    unittest.main()
