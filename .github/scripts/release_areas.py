#!/usr/bin/env python3
"""Which parts of the project changed since the previous release tag: android, ios, server.

Used by the three release workflows (release-android.yml, release-ios.yml, deploy.yml): each runs only when its part changed, so a
release that touches only ios/ does not upload to Google Play or redeploy the server, and the other way round.

    release_areas.py [REF]      REF is the release commit or tag (default HEAD); prints `android=true|false` lines

The tag itself is read from GITHUB_REF_NAME when set, else REF. The previous release tag is the highest other v* tag. With no
previous tag, or with GITHUB_EVENT_NAME=workflow_dispatch (a release started by hand), everything counts as changed.

A path that is not listed below counts for all three, so a new folder errs towards releasing. The version lines that every release
changes (package.json, package-lock.json, the OpenAPI schema, server/pyproject.toml, uv.lock, settings.py) do not count; any other
change in those files does. A MINOR or MAJOR step also redeploys the server, because the app warns when the server is a minor
version or more behind it.
"""
import os
import re
import subprocess
import sys

AREAS = ("android", "ios", "server")

# First match wins. Prefixes end in "/".
RULES: list[tuple[str, tuple[str, ...]]] = [
    ("specs/", ()),
    (".github/", ()),
    (".claude/", ()),
    ("android/", ("android",)),
    ("ios/", ("ios",)),
    ("server/", ("server",)),
    ("deploy/", ("server",)),
    ("site/", ("server",)),
    ("worker/", ("server",)),
    ("resources/", ("android", "ios")),
    ("capacitor.config.ts", ("android", "ios")),
]
IGNORED_SUFFIXES = (".md",)
IGNORED_FILES = {"LICENSE", ".gitignore"}
SERVER_ONLY_FILES = {".dockerignore"}

# Files with a version line that changes in every release: the changed lines that match do not count.
VERSION_LINE = re.compile(r'^[+-]\s*("version"|"VERSION"|version)\s*[:=]')
VERSION_FILES = {
    "package.json",
    "package-lock.json",
    "src/lib/openapi.yaml",
    "server/pyproject.toml",
    "server/uv.lock",
    "server/config/settings.py",
}


def git(*args: str) -> str:
    return subprocess.run(["git", *args], check=True, capture_output=True, text=True).stdout


def areas_of(path: str) -> tuple[str, ...]:
    if path in IGNORED_FILES or path.endswith(IGNORED_SUFFIXES):
        return ()
    if path in SERVER_ONLY_FILES:
        return ("server",)
    for prefix, areas in RULES:
        if path.startswith(prefix) if prefix.endswith("/") else path == prefix:
            return areas
    return AREAS


def only_version_lines(prev: str, ref: str, path: str) -> bool:
    diff = git("diff", "-U0", prev, ref, "--", path)
    changed = [line for line in diff.splitlines() if line[:1] in "+-" and not line.startswith(("+++", "---"))]
    return all(VERSION_LINE.match(line) for line in changed)


def minor(tag: str) -> tuple[int, int]:
    major, minor_, *_ = tag.lstrip("v").split(".")
    return int(major), int(minor_)


def main() -> None:
    ref = sys.argv[1] if len(sys.argv) > 1 else "HEAD"
    tag = os.environ.get("GITHUB_REF_NAME") or ref
    tags = [t for t in git("tag", "--list", "v*", "--sort=-v:refname").split() if t != tag]
    prev = tags[0] if tags else ""
    result = dict.fromkeys(AREAS, False)
    if os.environ.get("GITHUB_EVENT_NAME") == "workflow_dispatch" or not prev:
        result = dict.fromkeys(AREAS, True)
        print("everything counts (started by hand, or no earlier release)", file=sys.stderr)
    else:
        changed: list[str] = []
        for path in git("diff", "--name-only", prev, ref).splitlines():
            if path in VERSION_FILES and only_version_lines(prev, ref, path):
                continue
            hit = areas_of(path)
            if hit:
                changed.append(f"{path} ({', '.join(hit)})")
            for area in hit:
                result[area] = True
        if re.fullmatch(r"v\d+\.\d+\.\d+", tag) and minor(tag) != minor(prev):
            result["server"] = True
            changed.append(f"{prev} to {tag} is a MINOR or MAJOR step (server)")
        print(f"changed since {prev}: {', '.join(changed) or 'nothing'}", file=sys.stderr)
    for area, value in result.items():
        print(f"{area}={'true' if value else 'false'}")


if __name__ == "__main__":
    main()
