#!/usr/bin/env bash
# Start the runtime image and wait until GET /healthz answers {"status":"ok"}.
# usage: scripts/image_check.sh <image:tag> [platform]
set -euo pipefail

image="${1:?usage: image_check.sh <image:tag> [platform]}"
platform="${2:-linux/amd64}"
timeout="${IMAGE_CHECK_TIMEOUT:-90}"

container="$(docker run -d --platform "$platform" -e PORT=8080 -p 127.0.0.1::8080 "$image")"
cleanup() { docker rm -f "$container" >/dev/null 2>&1 || true; }
trap cleanup EXIT

port="$(docker port "$container" 8080/tcp | head -n1 | sed 's/.*://')"
url="http://127.0.0.1:${port}/healthz"

for _ in $(seq "$timeout"); do
  if [[ "$(docker inspect -f '{{.State.Running}}' "$container")" != "true" ]]; then
    echo "error: $image exited before answering on /healthz" >&2
    break
  fi
  if body="$(curl -fsS "$url" 2>/dev/null)"; then
    if [[ "$(tr -d '[:space:]' <<<"$body")" == '{"status":"ok"}' ]]; then
      echo "ok: $image answered $body on /healthz"
      exit 0
    fi
    echo "unexpected body from $url: $body" >&2
    break
  fi
  sleep 1
done

echo "error: $image did not answer on /healthz within ${timeout}s" >&2
docker logs "$container" >&2 || true
exit 1
