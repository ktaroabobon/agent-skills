#!/usr/bin/env python3
"""土台が使うツールの最新の安定版を調べ、1 つの JSON にまとめる。

使い方:
  python3 resolve_versions.py --output versions.json [--python X.Y | X.Y.Z]
  python3 resolve_versions.py --input versions.json --output versions.json \
      --downgrade <tool> --reason "<下げた理由>"
  python3 resolve_versions.py --list-tools

調べる先:
  Python             endoflife.date(系列と最新パッチ) + Docker Hub(イメージの有無)
  Python パッケージ   PyPI の JSON API
  GitHub のリリース   GitHub の releases API(gh があれば認証付きの gh api)
  コンテナイメージ    各レジストリの manifest(タグの実在とダイジェスト)
  GitHub の runner    actions/runner-images の README(ubuntu-latest が指す版)
  datamodel-codegen   uvx で --help を読み、Python の系列に合う最新の preset を選ぶ

プレリリース(alpha / beta / rc / dev / preview)は常に除く。
"""

from __future__ import annotations

import argparse
import base64
import datetime as dt
import json
import os
import re
import shutil
import subprocess
import sys
import urllib.error
import urllib.parse
import urllib.request
from typing import Any

USER_AGENT = "python-api-scaffold-resolver"

# 土台が使う Python パッケージ。値は pyproject.toml での役割。
PYPI_PACKAGES: dict[str, str] = {
    "fastapi": "runtime",
    "pydantic": "runtime",
    "typing-extensions": "runtime",
    "uvicorn": "runtime",
    "datamodel-code-generator": "dev",
    "ruff": "dev",
    "mypy": "dev",
    "pytest": "dev",
    "httpx2": "dev",
    "import-linter": "dev",
    "pre-commit": "dev",
    "uv-build": "build",
}

# GitHub のリリースから版を取るツール。
GITHUB_TOOLS: dict[str, dict[str, Any]] = {
    "uv": {
        "repo": "astral-sh/uv",
        "image": "ghcr.io/astral-sh/uv",
    },
    "mise": {"repo": "jdx/mise"},
    "lambda-web-adapter": {
        "repo": "awslabs/aws-lambda-web-adapter",
        "image": "public.ecr.aws/awsguru/aws-lambda-adapter",
    },
}

# コミットの SHA で固定する GitHub Actions と pre-commit のリポジトリ。
PINNED_REPOS: dict[str, str] = {
    "actions/checkout": "action",
    "jdx/mise-action": "action",
    "aws-actions/configure-aws-credentials": "action",
    "pre-commit/pre-commit-hooks": "pre-commit",
}

NUMERIC = re.compile(r"^v?(\d+(?:\.\d+)*)$")


class ResolveError(RuntimeError):
    pass


def log(msg: str) -> None:
    print(f"[resolve] {msg}", file=sys.stderr)


# ---------------------------------------------------------------- HTTP


def http(url: str, headers: dict[str, str] | None = None, method: str = "GET") -> tuple[int, dict[str, str], bytes]:
    req = urllib.request.Request(url, method=method, headers={"User-Agent": USER_AGENT, **(headers or {})})
    try:
        with urllib.request.urlopen(req, timeout=30) as res:
            return res.status, {k.lower(): v for k, v in res.headers.items()}, res.read()
    except urllib.error.HTTPError as e:
        return e.code, {k.lower(): v for k, v in e.headers.items()}, e.read()


def http_json(url: str, headers: dict[str, str] | None = None) -> Any:
    status, _, body = http(url, headers)
    if status != 200:
        raise ResolveError(f"GET {url} -> HTTP {status}")
    return json.loads(body)


_GH_OK: bool | None = None


def gh_available() -> bool:
    global _GH_OK
    if _GH_OK is None:
        _GH_OK = shutil.which("gh") is not None and (
            subprocess.run(["gh", "auth", "status"], capture_output=True).returncode == 0
        )
        if not _GH_OK:
            log("gh が使えないため認証なしで GitHub API を呼ぶ(1 時間に 60 回まで)。GITHUB_TOKEN があれば使う")
    return _GH_OK


def github(path: str) -> Any:
    if gh_available():
        res = subprocess.run(["gh", "api", path], capture_output=True, text=True)
        if res.returncode != 0:
            raise ResolveError(f"gh api {path}: {res.stderr.strip()}")
        return json.loads(res.stdout)
    headers = {"Accept": "application/vnd.github+json"}
    if token := os.environ.get("GITHUB_TOKEN"):
        headers["Authorization"] = f"Bearer {token}"
    return http_json(f"https://api.github.com/{path}", headers)


# ---------------------------------------------------------------- 版の比較


def parse_version(text: str) -> tuple[int, ...] | None:
    """純粋な数字だけの版(先頭の v は可)を tuple にする。プレリリースは None。"""
    m = NUMERIC.match(text.strip())
    return tuple(int(x) for x in m.group(1).split(".")) if m else None


def pick(candidates: list[str], below: str | None = None) -> str:
    """安定版の中で最大のもの。below があれば、それより小さい中で最大のもの。"""
    parsed = [(v, c) for c in candidates if (v := parse_version(c)) is not None]
    if below is not None:
        limit = parse_version(below)
        if limit is None:
            raise ResolveError(f"版として読めない: {below}")
        parsed = [p for p in parsed if p[0] < limit]
    if not parsed:
        raise ResolveError(f"候補に安定版が無い(below={below})")
    return max(parsed)[1]


# ---------------------------------------------------------------- 調べる先ごとの処理


def pypi_latest(name: str, below: str | None = None) -> str:
    data = http_json(f"https://pypi.org/pypi/{name}/json")
    versions = [
        v for v, files in data["releases"].items() if files and not all(f.get("yanked") for f in files)
    ]
    return pick(versions, below)


def github_release_tags(repo: str) -> list[str]:
    releases = github(f"repos/{repo}/releases?per_page=100")
    return [r["tag_name"] for r in releases if not r["draft"] and not r["prerelease"]]


def github_tag_sha(repo: str, tag: str) -> str:
    ref = github(f"repos/{repo}/git/ref/tags/{urllib.parse.quote(tag)}")
    obj = ref["object"]
    while obj["type"] == "tag":  # 注釈付きタグはコミットまでたどる
        obj = github(f"repos/{repo}/git/tags/{obj['sha']}")["object"]
    if obj["type"] != "commit":
        raise ResolveError(f"{repo}@{tag} がコミットを指していない: {obj['type']}")
    return obj["sha"]


def registry_digest(image: str, tag: str) -> str | None:
    """レジストリの manifest からダイジェストを取る。タグが無ければ None。"""
    if "/" not in image or "." not in image.split("/")[0]:
        host, repo = "registry-1.docker.io", image if "/" in image else f"library/{image}"
    else:
        host, repo = image.split("/", 1)
    url = f"https://{host}/v2/{repo}/manifests/{tag}"
    accept = ", ".join(
        [
            "application/vnd.oci.image.index.v1+json",
            "application/vnd.docker.distribution.manifest.list.v2+json",
            "application/vnd.oci.image.manifest.v1+json",
            "application/vnd.docker.distribution.manifest.v2+json",
        ]
    )
    status, headers, _ = http(url, {"Accept": accept}, method="HEAD")
    if status == 401:
        challenge = headers.get("www-authenticate", "")
        params = dict(re.findall(r'(\w+)="([^"]*)"', challenge))
        if "realm" not in params:
            raise ResolveError(f"{url}: 認証の手がかりが無い")
        query = {"service": params.get("service", host), "scope": params.get("scope", f"repository:{repo}:pull")}
        token_res = http_json(f"{params['realm']}?{urllib.parse.urlencode(query)}")
        token = token_res.get("token") or token_res.get("access_token")
        status, headers, _ = http(url, {"Accept": accept, "Authorization": f"Bearer {token}"}, method="HEAD")
    if status == 404:
        return None
    if status != 200:
        raise ResolveError(f"HEAD {url} -> HTTP {status}")
    digest = headers.get("docker-content-digest")
    if not digest:
        raise ResolveError(f"{url}: ダイジェストが返らない")
    return digest


def image_entry(image: str, tag: str) -> dict[str, str]:
    digest = registry_digest(image, tag)
    if digest is None:
        raise ResolveError(f"イメージが無い: {image}:{tag}")
    return {"name": image, "tag": tag, "digest": digest, "ref": f"{image}:{tag}@{digest}"}


def python_cycles() -> list[dict[str, Any]]:
    cycles = http_json("https://endoflife.date/api/python.json")
    return [c for c in cycles if parse_version(str(c["cycle"])) and parse_version(str(c.get("latest", "")))]


def python_slim_tag(version: str) -> str | None:
    """X.Y.Z-slim と同じダイジェストを持つ X.Y.Z-slim-<codename> を返す。"""
    hub = "https://hub.docker.com/v2/namespaces/library/repositories/python/tags"
    try:
        base = http_json(f"{hub}/{version}-slim")
    except ResolveError:
        return None
    listing = http_json(f"{hub}?{urllib.parse.urlencode({'name': f'{version}-slim-', 'page_size': 100})}")
    pattern = re.compile(rf"^{re.escape(version)}-slim-([a-z]+)$")
    for item in listing.get("results", []):
        if pattern.match(item["name"]) and item.get("digest") == base.get("digest"):
            return item["name"]
    return None


def resolve_python(request: str | None, below: str | None = None) -> dict[str, Any]:
    """系列(X.Y)か完全な版(X.Y.Z)を受け取り、Docker Hub にイメージがある版に決める。"""
    cycles = python_cycles()
    if below is not None:
        b = parse_version(below)
        assert b is not None
        if b[2] > 0:
            candidates = [f"{b[0]}.{b[1]}.{z}" for z in range(b[2] - 1, -1, -1)]
        else:
            older = [c for c in cycles if parse_version(str(c["cycle"])) < b[:2]]
            if not older:
                raise ResolveError(f"{below} より前の Python が無い")
            prev = max(older, key=lambda c: parse_version(str(c["cycle"])))
            latest = parse_version(str(prev["latest"]))
            candidates = [f"{latest[0]}.{latest[1]}.{z}" for z in range(latest[2], -1, -1)]
    elif request and len(parse_version(request) or ()) == 3:
        candidates = [request]
    else:
        if request:
            chosen = [c for c in cycles if str(c["cycle"]) == request]
            if not chosen:
                raise ResolveError(f"Python {request} の系列が endoflife.date に無い")
        else:
            today = dt.date.today().isoformat()
            released = [c for c in cycles if str(c.get("releaseDate", "")) <= today]
            chosen = [max(released, key=lambda c: parse_version(str(c["cycle"])))]
        latest = parse_version(str(chosen[0]["latest"]))
        candidates = [f"{latest[0]}.{latest[1]}.{z}" for z in range(latest[2], -1, -1)]
    for version in candidates:
        tag = python_slim_tag(version)
        if tag:
            minor = ".".join(version.split(".")[:2])
            return {
                "kind": "python",
                "version": version,
                "minor": minor,
                "nodot": minor.replace(".", ""),
                "image": image_entry("python", tag),
                "source": "endoflife.date + Docker Hub",
            }
        log(f"python:{version}-slim-<codename> が Docker Hub に無いので 1 つ前のパッチを見る")
    raise ResolveError("Docker Hub に使える Python のイメージが無い")


def resolve_pypi(name: str, below: str | None = None) -> dict[str, Any]:
    return {
        "kind": "pypi",
        "role": PYPI_PACKAGES[name],
        "version": pypi_latest(name, below),
        "source": f"https://pypi.org/project/{name}/",
    }


def resolve_github_tool(name: str, below: str | None = None) -> dict[str, Any]:
    spec = GITHUB_TOOLS[name]
    tags = github_release_tags(spec["repo"])
    current = pick(tags, below)
    version = current.removeprefix("v")
    entry: dict[str, Any] = {
        "kind": "github-release",
        "repo": spec["repo"],
        "tag": current,
        "version": version,
        "source": f"https://github.com/{spec['repo']}/releases",
    }
    if "image" in spec:
        entry["image"] = image_entry(spec["image"], version)
    return entry


def resolve_pinned_repo(repo: str, below: str | None = None) -> dict[str, Any]:
    tags = github_release_tags(repo)
    current = pick(tags, below)
    return {
        "kind": PINNED_REPOS[repo],
        "repo": repo,
        "tag": current,
        "version": current.removeprefix("v"),
        "sha": github_tag_sha(repo, current),
        "source": f"https://github.com/{repo}/releases",
    }


def resolve_runner(_: str | None = None) -> dict[str, Any]:
    readme = github("repos/actions/runner-images/readme")
    text = base64.b64decode(readme["content"]).decode()
    for line in text.splitlines():
        if "`ubuntu-latest`" in line:
            m = re.search(r"`(ubuntu-\d+\.\d+)`", line)
            if m:
                return {
                    "kind": "runner",
                    "version": m.group(1),
                    "source": "https://github.com/actions/runner-images",
                }
    raise ResolveError("runner-images の README から ubuntu-latest の版を読めない")


def resolve_openapi(below: str | None = None) -> dict[str, Any]:
    tags = github_release_tags("OAI/OpenAPI-Specification")
    return {
        "kind": "spec",
        "version": pick(tags, below).removeprefix("v"),
        "source": "https://github.com/OAI/OpenAPI-Specification/releases",
    }


def resolve_preset(dmcg_version: str, python_nodot: str) -> dict[str, Any]:
    """datamodel-codegen の --help に並ぶ preset から、Python の系列に合う最新のものを選ぶ。"""
    if shutil.which("uvx") is None:
        raise ResolveError("uvx が無いので datamodel-codegen の preset を調べられない")
    res = subprocess.run(
        ["uvx", "--from", f"datamodel-code-generator=={dmcg_version}", "datamodel-codegen", "--help"],
        capture_output=True,
        text=True,
    )
    if res.returncode != 0:
        raise ResolveError(f"datamodel-codegen --help が失敗した: {res.stderr.strip()[-500:]}")
    dates = re.findall(rf"\bstandard-py{python_nodot}-(\d{{8}})\b", res.stdout)
    if not dates:
        raise ResolveError(f"datamodel-codegen {dmcg_version} に py{python_nodot} 向けの standard preset が無い")
    return {
        "kind": "derived",
        "version": f"standard-py{python_nodot}-{max(dates)}",
        "source": f"datamodel-codegen=={dmcg_version} --help",
    }


# ---------------------------------------------------------------- 組み立て


def all_tool_names() -> list[str]:
    return ["python", *PYPI_PACKAGES, *GITHUB_TOOLS, *PINNED_REPOS, "runner", "openapi"]


def resolve_one(name: str, python_request: str | None, below: str | None = None) -> dict[str, Any]:
    if name == "python":
        return resolve_python(python_request, below)
    if name in PYPI_PACKAGES:
        return resolve_pypi(name, below)
    if name in GITHUB_TOOLS:
        return resolve_github_tool(name, below)
    if name in PINNED_REPOS:
        return resolve_pinned_repo(name, below)
    if name == "runner":
        if below is not None:
            raise ResolveError("runner は下げられない。CI の runs-on を手で直す")
        return resolve_runner()
    if name == "openapi":
        return resolve_openapi(below)
    raise ResolveError(f"知らないツール: {name}(--list-tools で一覧)")


def refresh_derived(doc: dict[str, Any]) -> None:
    tools = doc["tools"]
    tools["datamodel-codegen-preset"] = resolve_preset(
        tools["datamodel-code-generator"]["version"], tools["python"]["nodot"]
    )


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--output", help="書き出す JSON のパス(省略時は標準出力)")
    ap.add_argument("--input", help="--downgrade の対象にする既存の JSON")
    ap.add_argument("--python", help="Python の系列(X.Y)か完全な版(X.Y.Z)。既定は最新の安定版")
    ap.add_argument("--downgrade", metavar="TOOL", help="このツールだけを 1 つ前の安定版に下げる")
    ap.add_argument("--reason", help="--downgrade の理由。生成するリポジトリの README に残る")
    ap.add_argument("--list-tools", action="store_true", help="調べるツールの名前を並べて終わる")
    args = ap.parse_args()

    if args.list_tools:
        print("\n".join(all_tool_names()))
        return 0

    try:
        if args.downgrade:
            if not args.input or not args.reason:
                ap.error("--downgrade には --input と --reason が要る")
            with open(args.input, encoding="utf-8") as f:
                doc = json.load(f)
            name = args.downgrade
            if name not in doc["tools"] or name not in all_tool_names():
                raise ResolveError(f"下げられないツール: {name}(--list-tools で一覧)")
            old = doc["tools"][name]
            new = resolve_one(name, None, below=old["version"])
            new["downgraded"] = {"from": old["version"], "reason": args.reason}
            doc["tools"][name] = new
            log(f"{name}: {old['version']} -> {new['version']}")
        else:
            doc = {"resolved_at": dt.datetime.now(dt.timezone.utc).isoformat(timespec="seconds"), "tools": {}}
            for name in all_tool_names():
                doc["tools"][name] = resolve_one(name, args.python)
                log(f"{name}: {doc['tools'][name]['version']}")
        refresh_derived(doc)
    except ResolveError as e:
        print(f"error: {e}", file=sys.stderr)
        return 1

    text = json.dumps(doc, ensure_ascii=False, indent=2) + "\n"
    if args.output:
        with open(args.output, "w", encoding="utf-8") as f:
            f.write(text)
        log(f"wrote {args.output}")
    else:
        sys.stdout.write(text)
    return 0


if __name__ == "__main__":
    sys.exit(main())
