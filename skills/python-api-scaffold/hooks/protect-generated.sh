#!/bin/bash
# PreToolUse hook: 生成したリポジトリの entrypoints/http/generated/ を手で編集するのをブロックする。
# Claude Code(Edit / Write)と Codex(apply_patch)の両方の入力を読む。
#
# 入力: stdin に JSON
#   Claude Code: {"tool_name":"Edit","tool_input":{"file_path":"..."}}
#   Codex:       {"tool_name":"apply_patch","tool_input":{"command":"*** Begin Patch\n*** Update File: ...\n..."}}
# exit 2 = ブロック(stderr がエージェントへのフィードバックになる)
#
# make check が生成物で失敗したとき、生成物を直して通すのが最も起きやすい誤り。
# 生成物は make gen が毎回すべて上書きするので、手で直しても次の生成で消える。
set -euo pipefail

INPUT=$(cat)

PATHS=$(printf '%s' "$INPUT" | python3 -c '
import json, re, sys
d = json.load(sys.stdin).get("tool_input", {}) or {}
out = [d.get("file_path") or d.get("path")]
for line in (d.get("command") or "").split("\n"):
    m = re.match(r"^\*\*\* (?:Add File|Update File|Delete File|Move to): (.+)$", line)
    if m:
        out.append(m.group(1))
print("\n".join(p for p in out if p))')

[ -z "$PATHS" ] && exit 0

while IFS= read -r FILE_PATH; do
  case "$FILE_PATH" in
    */entrypoints/http/generated/* | entrypoints/http/generated/*)
      echo "$FILE_PATH: entrypoints/http/generated/ は openapi.yaml から生成する。openapi.yaml を直して make gen を実行する。生成物そのものが壊れているなら、datamodel-code-generator を 1 つ前の版に下げる(SKILL.md の Step 5)。" >&2
      exit 2
      ;;
  esac
done <<<"$PATHS"

exit 0
