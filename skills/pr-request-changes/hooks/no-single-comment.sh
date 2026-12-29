#!/bin/bash
# PreToolUse hook: 単発の inline comment 投稿をブロックする。
#
# 入力: stdin の JSON。exit 2 でブロックし、stderr がエージェントへのフィードバックになる。
# 対象: POST /repos/{owner}/{repo}/pulls/{n}/comments
#
# このスキルが存在する理由がここにある。単発の inline comment
# (POST /pulls/{n}/comments) を何本投げても PR の reviewDecision は
# CHANGES_REQUESTED にならない。指摘は付くのにマージがブロックされないという、
# 最も気づきにくい失敗になる。必ず POST /pulls/{n}/reviews に束ねる。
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
  cat >&2 <<'MSG'
単発の inline comment (POST /pulls/{n}/comments) を投稿しようとしています。

この endpoint は何本投げても PR の reviewDecision を CHANGES_REQUESTED にしません。
指摘は付くのにマージがブロックされない状態になります。

review として束ねて投稿してください:
  POST /repos/{owner}/{repo}/pulls/{n}/reviews
  body: {commit_id, event: "REQUEST_CHANGES", body, comments: [{path, line, side, body}, ...]}

このスキルの scripts/submit_review.py がこの形で投げます。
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

# pulls/<n>/comments への POST だけを止める。pulls/<n>/reviews と取得は通す。
while IFS= read -r part; do
  if grep -qE '(^|[^[:alnum:]_-])gh[[:space:]]+api([[:space:]]|$)' <<<"$part" \
    && grep -qE 'pulls/[^/[:space:]]+/comments([^[:alnum:]_-]|$)' <<<"$part" \
    && is_post "$part"; then
    block
  fi
done <<<"$PARTS"

exit 0
