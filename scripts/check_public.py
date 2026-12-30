"""Check Git blobs, not working copies. Never print matched text or private paths."""
from __future__ import annotations

import argparse
import json
import os
import re
import subprocess
import sys
from pathlib import Path, PurePosixPath

PRIVATE_FILES = {"state.json", "profile.md", "shared_memes.md", "index.md"}
PRIVATE_DIRS = {"diary", "summaries", "projects", "notes", "proposals", "hakimi-memory"}
SENSITIVE = re.compile(
    r"-----BEGIN (?:[A-Z0-9]+ )*PRIVATE KEY-----"
    r"|\b(?:gh[pousr]_[A-Za-z0-9]{32,}|github_pat_[A-Za-z0-9_]{40,}|sk-[A-Za-z0-9_-]{24,})\b"
    r"|(?:/Users/|/home/|[A-Za-z]:[\\/]Users[\\/])[\w.-]+[\\/]"
)


def git(*args: str) -> bytes:
    return subprocess.check_output(["git", *args], stderr=subprocess.DEVNULL)


def forbidden_path(path: str) -> bool:
    parts = PurePosixPath(path.casefold()).parts
    return parts[-1] in PRIVATE_FILES or not PRIVATE_DIRS.isdisjoint(parts)


def distinctive_lines(text: str) -> set[str]:
    # A local-only extra check for copied prose, even inside unrelated documents.
    return {line for raw in text.splitlines()
            if len(line := re.sub(r"[\W_]+", "", raw.casefold())) >= 24}


def private_lines(root: Path) -> set[str]:
    if not (root / "state.json").is_file():
        raise ValueError("Expected a memory directory")
    result = set()
    for path in [*root.glob("*.md"), *root.glob("*/*.md")]:
        if (path.name.lower() == "readme.md" or not path.resolve().is_relative_to(root)
                or not forbidden_path(path.relative_to(root).as_posix())):
            continue
        result.update(distinctive_lines(path.read_text(encoding="utf-8")))
    return result


def content_issue(data: bytes, comparison: set[str]) -> str | None:
    if b"\0" in data:
        return None  # No claims about images, encoded archives or binary formats.
    text = data.decode("utf-8", errors="replace")
    if SENSITIVE.search(text):
        return "possible credential or home path"
    if (re.search(r'(?m)^\s*##\s+\d{4}-\d\d-\d\d', text)
            and re.search(r'(?m)^\s*-\s*\*\*(?:关键事件|当日状态|猫猫碎碎念)\*\*', text)):
        return "dated diary content"
    if re.search(r'"initialized_at"\s*:\s*"\d{4}-\d\d-\d\d', text) and '"pending_followups"' in text:
        return "populated memory state"
    if comparison and not comparison.isdisjoint(distinctive_lines(text)):
        return "possible copy of private prose"
    return None


def check_snapshot(rev: str | None, comparison: set[str], seen: set[str]) -> bool:
    records = git("ls-tree", "-rz", rev) if rev else git("ls-files", "-sz")
    ok = True
    for entry in records.split(b"\0"):
        if not entry:
            continue
        info, raw_path = entry.split(b"\t", 1)
        mode, kind, value = info.decode("ascii").split()
        path = os.fsdecode(raw_path)
        oid = value if rev else kind
        if forbidden_path(path):
            issue = "reserved private path"
        elif mode not in ("100644", "100755") or (not rev and value != "0"):
            issue = "unreviewed link, submodule or unmerged file"
        elif oid in seen:
            continue
        else:
            issue = content_issue(git("cat-file", "blob", oid), comparison)
            seen.add(oid)
        if issue:
            # Only the public path and the rule, never a matching line.
            print(f"[{(rev or 'index')[:10]}] {json.dumps(path)}: {issue}", file=sys.stderr)
            ok = False
    return ok


def revisions(before: str, after: str, remote: str = "origin") -> list[str]:
    for sha in (before, after):
        if not re.fullmatch(r"[0-9a-f]{40}", sha):
            raise ValueError("Bad Git object name")
    if not after.strip("0"):
        return []  # Removing a non-main ref publishes no new blobs.
    args = [after]
    if before.strip("0"):
        args.append("^" + before)
    elif re.fullmatch(r"[a-zA-Z0-9_.-]+", remote):
        args.extend(["--not", f"--remotes={remote}"])
    commits = git("rev-list", *args).decode("ascii").splitlines()
    return commits or [after]


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    mode = parser.add_mutually_exclusive_group()
    mode.add_argument("--pre-push", metavar="REMOTE", help="Read the pre-push protocol on stdin.")
    mode.add_argument("--range", nargs=2, metavar=("BEFORE", "AFTER"), help="Check each incoming commit.")
    parser.add_argument("--compare-local", type=Path, help="Explicitly compare private lines locally only.")
    args = parser.parse_args()
    try:
        if args.compare_local and os.environ.get("CI"):
            raise ValueError("Never read the private repository in CI")
        comparison = private_lines(args.compare_local.resolve()) if args.compare_local else set()
        targets: list[str | None] = [None]
        if args.range:
            targets = revisions(*args.range)
        if args.pre_push:
            targets = []
            for line in sys.stdin:
                _, new, dest, old = line.split()
                if dest == "refs/heads/main":
                    print("Use a cat-pr/* pull request for main.", file=sys.stderr)
                    return 1
                targets.extend(revisions(old, new, args.pre_push))
        seen: set[str] = set()
        if not all(check_snapshot(rev, comparison, seen) for rev in targets):
            return 1
    except (OSError, ValueError, subprocess.SubprocessError):
        print("Public check incomplete. Check Git history, paths and local options.", file=sys.stderr)
        return 1
    print("Public memory checks passed.")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
