#!/usr/bin/env python3
"""templates/ を、選んだ設定と調べた版で埋めて書き出す。

使い方:
  python3 render.py --versions versions.json --dest <dir> --package <name> \
      --target lambda|ecs|container [--coderabbit] [--lang ja|en] [--project-name <name>] [--force]

テンプレートの書式:
  {{NAME}}                      値に置き換える(NAME は大文字・数字・_)
  {{#if flag}} ... {{/if}}      flag が真のときだけ残す({{else}} 可、入れ子可)
  {{#unless flag}} ... {{/unless}}
  タグだけの行は行ごと消える。GitHub Actions の ${{ expr }} は空白を含むので触らない。

パスの書式:
  dot-<name>   -> .<name>(テンプレートのドットファイルがこのリポジトリ自身に効かないようにするため)
  __package__  -> パッケージ名
  <name>.ja.md / <name>.en.md -> --lang に合うほうだけを <name>.md として書き出す
  <name>.tmpl  -> <name>(CLAUDE.md のように、置くだけでエージェントに読まれるファイルに使う)
"""

from __future__ import annotations

import argparse
import json
import os
import re
import sys
from pathlib import Path
from typing import Any

SKILL_DIR = Path(__file__).resolve().parent.parent
TEMPLATES = SKILL_DIR / "templates"

# 生成するプロジェクト自身の最初の版。ツールの版ではない。
INITIAL_PROJECT_VERSION = "0.1.0"

TARGETS = ("lambda", "ecs", "container")
LANGS = ("ja", "en")
# 条件つきで書き出すファイル(テンプレート上のパス -> flag)
CONDITIONAL_FILES = {"dot-coderabbit.yaml": "coderabbit"}
# 事前にあってよいもの(空のリポジトリに最初からあるもの)
ALLOWED_EXISTING = {".git", "LICENSE"}

PACKAGE_RE = re.compile(r"^[a-z][a-z0-9_]*$")
VAR_RE = re.compile(r"\{\{([A-Z][A-Z0-9_]*)\}\}")
CTRL_RE = re.compile(r"\{\{(#if|#unless) ([a-z_]+)\}\}|\{\{(else|/if|/unless)\}\}")
LEFTOVER_RE = re.compile(r"\{\{[#/]?[A-Za-z_]+(?: [a-z_]+)?\}\}")


class RenderError(RuntimeError):
    pass


def render_text(text: str, values: dict[str, str], flags: dict[str, bool], where: str) -> str:
    # タグだけの行は改行ごと 1 つのタグにまとめてから処理する
    text = re.sub(
        r"^[ \t]*(\{\{(?:#if [a-z_]+|#unless [a-z_]+|else|/if|/unless)\}\})[ \t]*\n",
        r"\1",
        text,
        flags=re.MULTILINE,
    )
    out: list[str] = []
    stack: list[tuple[str, bool, bool]] = []  # (kind, parent_active, branch_active)
    active = True
    pos = 0
    for m in CTRL_RE.finditer(text):
        if active:
            out.append(text[pos : m.start()])
        pos = m.end()
        opener, flag, closer = m.group(1), m.group(2), m.group(3)
        if opener:
            if flag not in flags:
                raise RenderError(f"{where}: 知らない flag: {flag}")
            cond = flags[flag] if opener == "#if" else not flags[flag]
            stack.append((opener[1:], active, cond))
            active = active and cond
        elif closer == "else":
            if not stack:
                raise RenderError(f"{where}: 対応する #if の無い else")
            kind, parent, cond = stack[-1]
            stack[-1] = (kind, parent, not cond)
            active = parent and not cond
        else:
            if not stack or stack[-1][0] != closer[1:]:
                raise RenderError(f"{where}: 対応の取れない {closer}")
            _, parent, _ = stack.pop()
            active = parent
    if stack:
        raise RenderError(f"{where}: 閉じていない {stack[-1][0]}")
    out.append(text[pos:])
    rendered = "".join(out)

    def sub(m: re.Match[str]) -> str:
        if m.group(1) not in values:
            raise RenderError(f"{where}: 値の無いプレースホルダー: {m.group(0)}")
        return values[m.group(1)]

    rendered = VAR_RE.sub(sub, rendered)
    if leftover := LEFTOVER_RE.search(rendered):
        raise RenderError(f"{where}: 埋まっていないタグ: {leftover.group(0)}")
    return rendered


def dest_path(rel: Path, package: str, lang: str) -> Path | None:
    parts = []
    for part in rel.parts:
        part = "." + part[4:] if part.startswith("dot-") else part
        parts.append(part.replace("__package__", package))
    name = parts[-1].removesuffix(".tmpl")
    parts[-1] = name
    m = re.match(r"^(.*)\.(ja|en)\.md$", name)
    if m:
        if m.group(2) != lang:
            return None
        parts[-1] = f"{m.group(1)}.md"
    return Path(*parts)


def build_values(versions: dict[str, Any], args: argparse.Namespace) -> tuple[dict[str, str], dict[str, bool]]:
    t = versions["tools"]

    def uses(repo: str) -> str:
        return f"{repo}@{t[repo]['sha']} # {t[repo]['tag']}"

    values = {
        "PACKAGE": args.package,
        "PROJECT_NAME": args.project_name,
        "PROJECT_VERSION": INITIAL_PROJECT_VERSION,
        "TARGET": args.target,
        "PYTHON_VERSION": t["python"]["version"],
        "PYTHON_MINOR": t["python"]["minor"],
        "PYTHON_NODOT": t["python"]["nodot"],
        "PYTHON_IMAGE": t["python"]["image"]["ref"],
        "UV_VERSION": t["uv"]["version"],
        "UV_IMAGE": t["uv"]["image"]["ref"],
        "LWA_IMAGE": t["lambda-web-adapter"]["image"]["ref"],
        "MISE_VERSION": t["mise"]["version"],
        "RUNNER": t["runner"]["version"],
        "OPENAPI_VERSION": t["openapi"]["version"],
        "DMCG_PRESET": t["datamodel-codegen-preset"]["version"],
        "USES_CHECKOUT": uses("actions/checkout"),
        "USES_MISE": uses("jdx/mise-action"),
        "USES_AWS_CREDENTIALS": uses("aws-actions/configure-aws-credentials"),
        "PRECOMMIT_HOOKS_REV": t["pre-commit/pre-commit-hooks"]["sha"],
        "PRECOMMIT_HOOKS_TAG": t["pre-commit/pre-commit-hooks"]["tag"],
        "CODERABBIT_LANGUAGE": "ja-JP" if args.lang == "ja" else "en-US",
        "RESOLVED_AT": versions.get("resolved_at", ""),
    }
    for name, entry in t.items():
        if entry.get("kind") == "pypi":
            values["PYPI_" + re.sub(r"[^A-Z0-9]", "_", name.upper())] = entry["version"]

    notes = []
    for name, entry in t.items():
        if d := entry.get("downgraded"):
            notes.append(f"- `{name}`: {d['from']} → {entry['version']}: {d['reason']}")
    values["DOWNGRADE_NOTES"] = "\n".join(notes)

    flags = {target: args.target == target for target in TARGETS}
    flags |= {
        "aws": args.target in ("lambda", "ecs"),
        "coderabbit": args.coderabbit,
        "ja": args.lang == "ja",
        "en": args.lang == "en",
        "downgrades": bool(notes),
    }
    return values, flags


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--versions", required=True, help="resolve_versions.py が書いた JSON")
    ap.add_argument("--dest", required=True, help="書き出し先(空のリポジトリ)")
    ap.add_argument("--package", required=True, help="Python のパッケージ名(小文字・数字・_)")
    ap.add_argument("--project-name", help="配布名。既定はパッケージ名の _ を - にしたもの")
    ap.add_argument("--target", required=True, choices=TARGETS, help="動かす先")
    ap.add_argument("--lang", default="ja", choices=LANGS, help="文書の言語(既定 ja)")
    ap.add_argument("--coderabbit", action="store_true", help=".coderabbit.yaml を置く")
    ap.add_argument("--force", action="store_true", help="既存のファイルを上書きする")
    args = ap.parse_args()

    if not PACKAGE_RE.match(args.package):
        ap.error(f"パッケージ名が不正: {args.package}(小文字で始まり、小文字・数字・_ だけ)")
    args.project_name = args.project_name or args.package.replace("_", "-")

    with open(args.versions, encoding="utf-8") as f:
        versions = json.load(f)
    dest = Path(args.dest).resolve()
    dest.mkdir(parents=True, exist_ok=True)

    try:
        values, flags = build_values(versions, args)
        plan: list[tuple[Path, str, int]] = []
        for src in sorted(TEMPLATES.rglob("*")):
            if src.is_dir():
                continue
            rel = src.relative_to(TEMPLATES)
            if (flag := CONDITIONAL_FILES.get(rel.as_posix())) and not flags[flag]:
                continue
            out = dest_path(rel, args.package, args.lang)
            if out is None:
                continue
            text = render_text(src.read_text(encoding="utf-8"), values, flags, rel.as_posix())
            plan.append((out, text, src.stat().st_mode))
    except (RenderError, KeyError) as e:
        print(f"error: {e}", file=sys.stderr)
        return 1

    conflicts = [str(out) for out, _, _ in plan if (dest / out).exists()]
    others = sorted(p.name for p in dest.iterdir() if p.name not in ALLOWED_EXISTING)
    if (conflicts or others) and not args.force:
        print("error: 書き出し先が空ではない。--force で上書きする", file=sys.stderr)
        for name in conflicts or others:
            print(f"  {name}", file=sys.stderr)
        return 1

    for out, text, mode in plan:
        path = dest / out
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(text, encoding="utf-8")
        if mode & 0o111 or path.suffix == ".sh":
            path.chmod(0o755)

    # コーディング規約は .agents/ が正本。Claude Code には .claude/rules から読ませる。
    rules_link = dest / ".claude" / "rules"
    rules_link.parent.mkdir(parents=True, exist_ok=True)
    if rules_link.is_symlink() or rules_link.exists():
        if not args.force:
            print(f"error: {rules_link} が既にある", file=sys.stderr)
            return 1
        rules_link.unlink()
    os.symlink(Path("..") / ".agents" / "coding-rules", rules_link)

    print(f"wrote {len(plan)} files + .claude/rules -> {dest}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
