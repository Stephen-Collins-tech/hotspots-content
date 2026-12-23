#!/usr/bin/env python3
"""Pin the `hotspots analyze` commands in analysis posts to a CLI version that runs them.

hotspots v7 removed `analyze`, and the published commands also lacked `--explain`, which text
output needs. This rewrites them to `npx @stephencollinstech/hotspots@<version> analyze ...`,
using the version recorded in each post's front matter.

Usage: uv run scripts/pin_repro_commands.py [--apply] [blog/<post>.mdx ...]

Without --apply it only prints what would change. Release notes and guides are left alone.
Running it twice changes nothing.
"""
import re
import sys
from collections import Counter
from pathlib import Path

PACKAGE = "@stephencollinstech/hotspots"
OLDEST_ON_NPM = "1.25.3"  # earlier versions were never published to npm
ROUNDUP_VERSION = "5.3.3"  # language round-ups cover many repos and record no version

# `hotspots analyze .` plus any flags. Bare mentions of "hotspots analyze" in prose don't match,
# and neither do commands that are already pinned ("hotspots@5.3.3 analyze .").
COMMAND = re.compile(r"\bhotspots analyze \.(?![\w/])((?: --[a-z][a-z-]*(?: (?:\d+|snapshot|json)\b)?)*)")
FENCED = re.compile(r"^(?=npx " + re.escape(PACKAGE) + r"@)", re.M)


def field(front_matter: str, name: str) -> str | None:
    m = re.search(rf'^{name}:[ \t]*"?([^"\n]*?)"?[ \t]*$', front_matter, re.M)
    return m[1] if m and m[1] else None


def parse(version: str) -> tuple[int, ...]:
    return tuple(int(n) for n in version.split("."))


def pin(text: str, name: str) -> tuple[str, int]:
    """Return the updated post and the number of commands changed."""
    front_matter = text.split("\n---", 1)[0]
    recorded = field(front_matter, "hotspots_version")
    if recorded or field(front_matter, "repo"):
        if not recorded or not re.fullmatch(r"\d+\.\d+\.\d+", recorded):
            raise ValueError(f"{name}: no usable hotspots_version ({recorded!r})")
    elif name.endswith("-code-health-analysis.mdx"):
        recorded = ROUNDUP_VERSION
    else:
        return text, 0
    version = max(recorded, OLDEST_ON_NPM, key=parse)

    def replace(m: re.Match) -> str:
        flags = m[1]
        if "--per-function-touches" in flags and "--mode" not in flags:
            flags = " --mode snapshot" + flags
        if "--explain " not in flags + " " and "--format" not in flags:
            flags += " --explain"
        return f"npx {PACKAGE}@{version} analyze .{flags}"

    text, count = COMMAND.subn(replace, text)
    if count and version != recorded:
        note = f"# This post used {recorded}. {version} is the oldest version on npm, so scores may differ.\n"
        text = FENCED.sub(note, text)
    return text, count


def main() -> int:
    apply = "--apply" in sys.argv
    paths = [Path(a) for a in sys.argv[1:] if a != "--apply"] or sorted(Path("blog").glob("*.mdx"))
    changes, posts, errors = Counter(), 0, 0
    for path in paths:
        old = path.read_bytes().decode("utf-8")
        try:
            new, count = pin(old, path.name)
        except ValueError as e:
            if "hotspots analyze ." in old:
                print(f"SKIPPED {e}", file=sys.stderr)
                errors += 1
            continue
        if not count:
            continue
        posts += 1
        changes.update(re.sub(r"@\d+\.\d+\.\d+", "@<version>", m) for m in re.findall(re.escape(f"npx {PACKAGE}@") + r"[^`'\"\n]*", new))
        if apply:
            path.write_bytes(new.encode("utf-8"))
    for command, n in changes.most_common():
        print(f"{n:5}  {command}")
    print(f"{'Updated' if apply else 'Would update'} {posts} posts, {errors} skipped")
    return 1 if errors else 0


if __name__ == "__main__":
    sys.exit(main())
