#!/bin/bash
# PreToolUse hook: ラベルの新規作成をブロックする。
#
# 入力: stdin の JSON。exit 2 でブロックし、stderr がエージェントへのフィードバックになる。
# 対象: gh label create / gh label clone / gh api の POST /labels。
#
# ラベル体系はリポジトリ運用者が決めるもので、起票のたびに増やしてよいものではない。
# 「既存ラベルのみ使う」を指示だけで守らせると、適切なラベルが無かったときに
# その場で作ってしまう。ここで機械的に止める。
set -uo pipefail

INPUT=$(cat)
if command -v jq >/dev/null 2>&1; then
  CMD=$(printf '%s' "$INPUT" | jq -r '.tool_input.command // empty')
else
  CMD=$(printf '%s' "$INPUT" | python3 -c \
    'import json,sys; print(json.load(sys.stdin).get("tool_input",{}).get("command") or "")')
fi
[ -z "$CMD" ] && exit 0

# 行末の \ による継続をつなぎ、&& ; || と改行で区切った断片ごとに検査する。
# 別のコマンドの -f / -F を、gh api のフィールドと取り違えないため
PARTS=$(printf '%s' "$CMD" | sed -e ':a' -e '/\\$/N' -e 's/\\\n/ /' -e 'ta' | awk '{gsub(/&&|\|\||;/, "\n")} 1')

block() {
  cat >&2 <<MSG
$1

このスキルは既存ラベルだけを使います。ラベル体系はリポジトリ運用者が決めるものなので、
起票のついでに増やしません。

次のどちらかで進めてください:
  1. \`gh label list --limit 200\` の中から近いものを選ぶ
  2. 適切なラベルが無いなら、ラベルを付けずに起票し、
     「<候補名> というラベルが必要そうです」と報告してユーザーの判断を仰ぐ
MSG
  exit 2
}

# gh api がデータを作るか。メソッドを省くと、フィールドか --input があるときに POST になる
is_post() {
  local method
  method=$(printf '%s' "$1" | grep -oE -- '(-X|--method)[[:space:]=]*[A-Za-z]+' | head -1 | sed -E 's/^(-X|--method)[[:space:]=]*//' | tr '[:lower:]' '[:upper:]')
  if [ -n "$method" ]; then
    [ "$method" = POST ]
    return
  fi
  grep -qE -- '(^|[[:space:]])(-f|-F|--field|--raw-field|--input)' <<<"$1"
}

while IFS= read -r part; do
  if grep -qE '(^|[^[:alnum:]_-])gh([[:space:]]+(-R|--repo)([[:space:]]+|=)[^[:space:]]+)*[[:space:]]+label[[:space:]]+(create|clone)([[:space:]]|$)' <<<"$part"; then
    block "ラベルを新規作成しようとしています。"
  fi
  if grep -qE '(^|[^[:alnum:]_-])gh[[:space:]]+api([[:space:]]|$)' <<<"$part" \
    && grep -qE '/labels([^[:alnum:]_-]|$)' <<<"$part" \
    && is_post "$part"; then
    block "gh api 経由でラベルを新規作成しようとしています。"
  fi
done <<<"$PARTS"

exit 0
