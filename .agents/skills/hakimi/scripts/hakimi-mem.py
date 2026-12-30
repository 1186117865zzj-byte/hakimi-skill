#!/usr/bin/env python3
"""Cross-platform CLI for the hakimi-skill + hakimi-memory dual-repo memory system.

Subcommands:
  load      Print compact L1 hot memory for session startup (or --full).
  search    Search L3 cold archives (diary, notes, proposals, memes, state).
  index     Generate or check L2 warm index (INDEX.md).
  validate  Validate state.json schema, anti-inflation bounds, and markdown links.
  save      Safely update state.json, append diary entry, refresh INDEX.md, and optionally commit/push.

Zero third-party dependencies (Python 3.9+ standard library only).
"""

from __future__ import annotations

import argparse
import datetime as dt
import json
import os
import re
import subprocess
import sys
import tempfile
from pathlib import Path
from typing import Any

# Ensure UTF-8 stdout/stderr on Windows terminals.
for _stream in (sys.stdout, sys.stderr):
    if hasattr(_stream, "reconfigure"):
        try:
            _stream.reconfigure(encoding="utf-8")
        except Exception:
            pass

DATE_RE = re.compile(r"^\d{4}-\d{2}-\d{2}$")
DIARY_FILENAME_RE = re.compile(r"^\d{4}-\d{2}\.md$")
MD_LINK_RE = re.compile(r"(?<!\!)\[[^\]]+\]\(([^)]+)\)")

REQUIRED_STATE_KEYS = (
    "schema_version",
    "cat_name",
    "initialized_at",
    "last_interaction_at",
    "session_count",
    "stats",
    "current_outfit",
    "active_flags",
    "milestones",
    "pending_followups",
)

REQUIRED_STATS_KEYS = (
    "affection",
    "affection_max",
    "mood",
    "mood_code",
    "plane_ears_risk",
    "dried_fish_stock",
    "headpats_received",
    "jiqi_streak_record",
)


def is_strict_int(value: Any) -> bool:
    return isinstance(value, int) and not isinstance(value, bool)


def find_memory_dir(explicit: str | None = None) -> Path | None:
    """Locate hakimi-memory via explicit flag, env var, or sibling directory."""
    candidates: list[Path] = []
    if explicit:
        candidates.append(Path(explicit).expanduser())
    env_dir = os.environ.get("HAKIMI_MEMORY_DIR", "").strip()
    if env_dir:
        candidates.append(Path(env_dir).expanduser())

    script_path = Path(__file__).resolve()
    # .agents/skills/hakimi/scripts/hakimi-mem.py -> repo root is parents[4]
    if len(script_path.parents) >= 5:
        repo_root = script_path.parents[4]
        candidates.append(repo_root.parent / "hakimi-memory")

    cwd = Path.cwd()
    candidates.append(cwd / "hakimi-memory")
    candidates.append(cwd.parent / "hakimi-memory")

    seen: set[Path] = set()
    for candidate in candidates:
        try:
            resolved = candidate.resolve()
        except OSError:
            continue
        if resolved in seen:
            continue
        seen.add(resolved)
        if resolved.is_dir():
            return resolved
    return None


def run_cmd(
    args: list[str],
    cwd: Path,
    timeout: int | None = None,
) -> subprocess.CompletedProcess[str]:
    return subprocess.run(
        args,
        cwd=str(cwd),
        text=True,
        encoding="utf-8",
        errors="replace",
        capture_output=True,
        timeout=timeout,
        check=False,
    )


def git_current_branch(repo_dir: Path) -> str:
    if not (repo_dir / ".git").exists():
        return "not-a-git-repo"
    try:
        res = run_cmd(["git", "rev-parse", "--abbrev-ref", "HEAD"], cwd=repo_dir, timeout=5)
        if res.returncode == 0 and res.stdout.strip():
            return res.stdout.strip()
    except (OSError, subprocess.TimeoutExpired):
        pass
    return "unknown"


def read_text_safe(path: Path) -> str | None:
    if not path.is_file():
        return None
    return path.read_text(encoding="utf-8")


def atomic_write_text(path: Path, content: str) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    fd, tmp_name = tempfile.mkstemp(prefix=".tmp-", dir=str(path.parent))
    try:
        with os.fdopen(fd, "w", encoding="utf-8", newline="\n") as f:
            f.write(content)
        os.replace(tmp_name, path)
    except Exception:
        try:
            os.unlink(tmp_name)
        except OSError:
            pass
        raise


def validate_date_str(value: Any, label: str, errors: list[str]) -> None:
    if not isinstance(value, str) or not DATE_RE.match(value):
        errors.append(f"{label} must be a YYYY-MM-DD string, got {value!r}")
        return
    try:
        dt.date.fromisoformat(value)
    except ValueError:
        errors.append(f"{label} is not a valid calendar date: {value!r}")


def validate_state_data(data: Any) -> tuple[list[str], list[str]]:
    """Validate parsed state.json dict. Returns (errors, warnings)."""
    errors: list[str] = []
    warnings: list[str] = []

    if not isinstance(data, dict):
        return (["state.json root must be a JSON object"], warnings)

    for key in REQUIRED_STATE_KEYS:
        if key not in data:
            errors.append(f"state.json missing required key: {key!r}")

    if "schema_version" in data and data["schema_version"] != 1:
        errors.append(f"schema_version must be 1, got {data['schema_version']!r}")

    if "cat_name" in data and (not isinstance(data["cat_name"], str) or not data["cat_name"].strip()):
        errors.append("cat_name must be a non-empty string")

    if "initialized_at" in data:
        validate_date_str(data["initialized_at"], "initialized_at", errors)
    if "last_interaction_at" in data:
        validate_date_str(data["last_interaction_at"], "last_interaction_at", errors)

    if "session_count" in data:
        if not is_strict_int(data["session_count"]) or data["session_count"] < 0:
            errors.append(f"session_count must be a non-negative integer, got {data['session_count']!r}")

    if "current_outfit" in data and (
        not isinstance(data["current_outfit"], str) or not data["current_outfit"].strip()
    ):
        errors.append("current_outfit must be a non-empty string")

    stats = data.get("stats")
    if not isinstance(stats, dict):
        errors.append("stats must be a JSON object")
    else:
        for key in REQUIRED_STATS_KEYS:
            if key not in stats:
                errors.append(f"stats missing required key: {key!r}")

        aff_max = stats.get("affection_max")
        aff = stats.get("affection")
        if "affection_max" in stats:
            if not is_strict_int(aff_max) or not (1 <= aff_max <= 100):
                errors.append(f"stats.affection_max must be an integer in [1, 100], got {aff_max!r}")
        if "affection" in stats:
            upper = aff_max if is_strict_int(aff_max) and 1 <= aff_max <= 100 else 100
            if not is_strict_int(aff) or not (0 <= aff <= upper):
                errors.append(
                    f"stats.affection must be an integer in [0, {upper}] (anti-inflation guard), got {aff!r}"
                )

        if "plane_ears_risk" in stats:
            risk = stats["plane_ears_risk"]
            if not is_strict_int(risk) or not (0 <= risk <= 100):
                errors.append(f"stats.plane_ears_risk must be an integer in [0, 100], got {risk!r}")

        for nonneg_key in ("dried_fish_stock", "headpats_received", "jiqi_streak_record"):
            if nonneg_key in stats:
                val = stats[nonneg_key]
                if not is_strict_int(val) or val < 0:
                    errors.append(f"stats.{nonneg_key} must be a non-negative integer, got {val!r}")

        for str_key in ("mood", "mood_code"):
            if str_key in stats and (not isinstance(stats[str_key], str) or not stats[str_key].strip()):
                errors.append(f"stats.{str_key} must be a non-empty string")

    flags = data.get("active_flags")
    if not isinstance(flags, list) or not all(isinstance(x, str) and x.strip() for x in flags):
        errors.append("active_flags must be a list of non-empty strings")
    elif len(flags) != len(set(flags)):
        warnings.append("active_flags contains duplicate entries")

    milestones = data.get("milestones")
    if not isinstance(milestones, list):
        errors.append("milestones must be a list")
    else:
        for idx, item in enumerate(milestones):
            if not isinstance(item, dict):
                errors.append(f"milestones[{idx}] must be an object")
                continue
            validate_date_str(item.get("date"), f"milestones[{idx}].date", errors)
            event = item.get("event")
            if not isinstance(event, str) or not event.strip():
                errors.append(f"milestones[{idx}].event must be a non-empty string")

    followups = data.get("pending_followups")
    if not isinstance(followups, list):
        errors.append("pending_followups must be a list")
    else:
        for idx, item in enumerate(followups):
            if isinstance(item, str):
                if not item.strip():
                    errors.append(f"pending_followups[{idx}] must not be blank")
            elif isinstance(item, dict):
                topic = item.get("topic")
                if not isinstance(topic, str) or not topic.strip():
                    errors.append(f"pending_followups[{idx}].topic must be a non-empty string")
            else:
                errors.append(f"pending_followups[{idx}] must be a string or object with 'topic'")

    return errors, warnings


def strip_fenced_code(text: str) -> str:
    """Remove fenced code blocks so markdown link scanning ignores code examples."""
    out_lines: list[str] = []
    in_fence = False
    for line in text.splitlines():
        if line.lstrip().startswith("```"):
            in_fence = not in_fence
            continue
        if not in_fence:
            out_lines.append(line)
    return "\n".join(out_lines)


def iter_indexed_files(mem_dir: Path) -> dict[str, list[Path]]:
    """Return categorized markdown archive files for L2 indexing."""
    categories: dict[str, list[Path]] = {
        "diary": [],
        "notes": [],
        "proposals": [],
    }
    diary_dir = mem_dir / "diary"
    if diary_dir.is_dir():
        categories["diary"] = sorted(diary_dir.glob("*.md"), reverse=True)

    notes_dir = mem_dir / "notes"
    if notes_dir.is_dir():
        categories["notes"] = sorted(notes_dir.glob("*.md"), reverse=True)

    proposals_dir = mem_dir / "proposals"
    if proposals_dir.is_dir():
        categories["proposals"] = sorted(
            [p for p in proposals_dir.glob("*.md") if p.name.lower() != "readme.md"],
            reverse=True,
        )
    return categories


def summarize_markdown_file(path: Path) -> tuple[str, int, str]:
    """Return (H1 title, H2 section count, latest H2 heading or empty)."""
    content = path.read_text(encoding="utf-8")
    title = path.stem
    h2_headings: list[str] = []
    for line in content.splitlines():
        if line.startswith("# ") and title == path.stem:
            title = line[2:].strip()
        elif line.startswith("## "):
            h2_headings.append(line[3:].strip())
    latest_h2 = h2_headings[-1] if h2_headings else ""
    return title, len(h2_headings), latest_h2


def generate_index_markdown(mem_dir: Path) -> str:
    """Build deterministic L2 INDEX.md content."""
    categories = iter_indexed_files(mem_dir)
    lines: list[str] = [
        "# 赛博海马体目录索引（L2 Warm Index）",
        "",
        "> 本索引由 `hakimi-mem.py index --write` 自动维护，供新会话快速掌握历史归档位置，按需用 `search` 精准检索冷记忆。",
        "",
        "## 观察日记（`diary/`）",
        "",
        "| 文件 | 标题 | 条目数 | 最新一条 |",
        "| :--- | :--- | :---: | :--- |",
    ]
    if categories["diary"]:
        for path in categories["diary"]:
            rel = path.relative_to(mem_dir).as_posix()
            title, count, latest = summarize_markdown_file(path)
            lines.append(f"| [`{rel}`]({rel}) | {title} | {count} | {latest or '—'} |")
    else:
        lines.append("| — | （暂无日记） | 0 | — |")

    lines.extend(
        [
            "",
            "## 专题笔记（`notes/`）",
            "",
            "| 文件 | 标题 | 小节数 |",
            "| :--- | :--- | :---: |",
        ]
    )
    if categories["notes"]:
        for path in categories["notes"]:
            rel = path.relative_to(mem_dir).as_posix()
            title, count, _ = summarize_markdown_file(path)
            lines.append(f"| [`{rel}`]({rel}) | {title} | {count} |")
    else:
        lines.append("| — | （暂无专题笔记） | 0 |")

    lines.extend(
        [
            "",
            "## PR 审猫提案（`proposals/`）",
            "",
            "| 文件 | 标题 |",
            "| :--- | :--- |",
        ]
    )
    if categories["proposals"]:
        for path in categories["proposals"]:
            rel = path.relative_to(mem_dir).as_posix()
            title, _, _ = summarize_markdown_file(path)
            lines.append(f"| [`{rel}`]({rel}) | {title} |")
    else:
        lines.append("| — | （暂无提案归档） |")

    lines.append("")
    return "\n".join(lines)


def validate_memory_repo(mem_dir: Path, check_index: bool = False) -> tuple[list[str], list[str]]:
    """Validate state.json, diary naming, relative markdown links, and INDEX.md coverage."""
    errors: list[str] = []
    warnings: list[str] = []

    state_file = mem_dir / "state.json"
    if not state_file.is_file():
        errors.append("Missing required file: state.json")
    else:
        try:
            data = json.loads(state_file.read_text(encoding="utf-8"))
        except json.JSONDecodeError as exc:
            errors.append(f"state.json is invalid JSON: {exc}")
        else:
            s_err, s_warn = validate_state_data(data)
            errors.extend(s_err)
            warnings.extend(s_warn)

    for required_md in ("profile.md", "shared_memes.md"):
        if not (mem_dir / required_md).is_file():
            warnings.append(f"Recommended file missing: {required_md}")

    diary_dir = mem_dir / "diary"
    if diary_dir.is_dir():
        for path in sorted(diary_dir.glob("*.md")):
            if not DIARY_FILENAME_RE.match(path.name):
                errors.append(
                    f"diary/{path.name} does not match required YYYY-MM.md naming convention"
                )

    # Check relative markdown links across top-level and archive markdown files.
    md_files: list[Path] = []
    for name in ("README.md", "INDEX.md", "profile.md", "shared_memes.md"):
        p = mem_dir / name
        if p.is_file():
            md_files.append(p)
    for sub in ("diary", "notes", "proposals"):
        sub_dir = mem_dir / sub
        if sub_dir.is_dir():
            md_files.extend(sorted(sub_dir.glob("*.md")))

    for md_path in md_files:
        rel_md = md_path.relative_to(mem_dir).as_posix()
        body = strip_fenced_code(md_path.read_text(encoding="utf-8"))
        for match in MD_LINK_RE.finditer(body):
            raw_target = match.group(1).strip()
            if not raw_target or raw_target.startswith(("#", "http://", "https://", "mailto:")):
                continue
            target_no_anchor = raw_target.split("#", 1)[0].strip()
            if not target_no_anchor:
                continue
            resolved = (md_path.parent / target_no_anchor).resolve()
            try:
                resolved.relative_to(mem_dir.resolve())
            except ValueError:
                errors.append(f"{rel_md}: relative link escapes repo root: {raw_target}")
                continue
            if not resolved.exists():
                errors.append(f"{rel_md}: broken relative link -> {raw_target}")

    # Check INDEX.md freshness / coverage when present or explicitly required.
    index_path = mem_dir / "INDEX.md"
    if index_path.is_file():
        index_text = index_path.read_text(encoding="utf-8")
        categories = iter_indexed_files(mem_dir)
        for group_files in categories.values():
            for path in group_files:
                rel = path.relative_to(mem_dir).as_posix()
                if rel not in index_text:
                    msg = f"INDEX.md is missing archive entry: {rel} (run `hakimi-mem.py index --write`)"
                    if check_index:
                        errors.append(msg)
                    else:
                        warnings.append(msg)
    elif check_index:
        errors.append("INDEX.md does not exist (run `hakimi-mem.py index --write`)")

    return errors, warnings


def split_diary_entries(content: str) -> list[str]:
    """Split a diary markdown file into its ## sections."""
    lines = content.splitlines()
    entries: list[list[str]] = []
    current: list[str] | None = None
    for line in lines:
        if line.startswith("## "):
            if current is not None:
                entries.append(current)
            current = [line]
        elif current is not None:
            current.append(line)
    if current is not None:
        entries.append(current)
    return ["\n".join(chunk).strip() for chunk in entries if chunk]


def format_compact_state(data: dict[str, Any], max_milestones: int) -> str:
    stats = data.get("stats", {})
    milestones = data.get("milestones", [])
    followups = data.get("pending_followups", [])
    flags = data.get("active_flags", [])

    lines = [
        f"cat_name: {data.get('cat_name', 'unknown')}",
        (
            f"sessions: {data.get('session_count', '?')} | "
            f"last_interaction: {data.get('last_interaction_at', '?')} | "
            f"initialized: {data.get('initialized_at', '?')}"
        ),
        (
            f"affection: {stats.get('affection', '?')}/{stats.get('affection_max', 100)} | "
            f"plane_ears_risk: {stats.get('plane_ears_risk', '?')} | "
            f"dried_fish: {stats.get('dried_fish_stock', '?')} | "
            f"headpats: {stats.get('headpats_received', '?')} | "
            f"jiqi_streak: {stats.get('jiqi_streak_record', '?')}"
        ),
        f"mood: {stats.get('mood', '?')} ({stats.get('mood_code', '?')})",
        f"outfit: {data.get('current_outfit', '?')}",
        f"active_flags: {', '.join(flags) if flags else '(none)'}",
    ]

    if followups:
        lines.append("pending_followups:")
        for item in followups:
            if isinstance(item, dict):
                topic = item.get("topic", "")
                hint = item.get("trigger_hint") or item.get("due") or ""
                lines.append(f"  - {topic}" + (f" [{hint}]" if hint else ""))
            else:
                lines.append(f"  - {item}")
    else:
        lines.append("pending_followups: (none)")

    total_m = len(milestones)
    shown = milestones[-max_milestones:] if max_milestones > 0 else []
    lines.append(f"milestones (latest {len(shown)} of {total_m}):")
    for item in shown:
        lines.append(f"  - [{item.get('date', '?')}] {item.get('event', '')}")
    return "\n".join(lines)


def format_compact_profile(text: str) -> str:
    """Drop blockquote hints and collapse extra blank lines."""
    out: list[str] = []
    for line in text.splitlines():
        s = line.strip()
        if s.startswith(">") or s.startswith("<!--"):
            continue
        if not s:
            continue
        if s.startswith("# "):
            continue
        out.append(line)
    return "\n".join(out).strip()


def format_compact_memes(text: str) -> str:
    """Keep concise trigger -> reaction rows without boilerplate headers."""
    out: list[str] = []
    for line in text.splitlines():
        s = line.strip()
        if not s or s.startswith("<!--") or s.startswith(">") or s.startswith("#"):
            continue
        if s.startswith("| :---") or s.startswith("| 触发词"):
            continue
        out.append(line)
    return "\n".join(out).strip()


def format_compact_index_summary(mem_dir: Path) -> str:
    """One-line-per-category summary of L2 archives so startup stays compact."""
    categories = iter_indexed_files(mem_dir)
    lines: list[str] = []
    for key in ("diary", "notes", "proposals"):
        paths = categories[key]
        if not paths:
            lines.append(f"{key}: (none)")
            continue
        items: list[str] = []
        for p in paths:
            rel = p.relative_to(mem_dir).as_posix()
            if key == "diary":
                _, count, _ = summarize_markdown_file(p)
                items.append(f"{rel} ({count} entries)")
            else:
                items.append(rel)
        lines.append(f"{key}: {', '.join(items)}")
    return "\n".join(lines)


def cmd_load(args: argparse.Namespace) -> int:
    mem_dir = find_memory_dir(args.memory_dir)
    if mem_dir is None:
        print("[hakimi-memory] not found; running in stateless mode.")
        return 0

    branch = git_current_branch(mem_dir)
    errors, warnings = validate_memory_repo(mem_dir, check_index=False)
    health = "OK" if not errors else f"ERRORS({len(errors)})"
    if warnings and not errors:
        health = f"OK (warnings: {len(warnings)})"

    print("=== hakimi-memory ===")
    print(f"path: {mem_dir} | branch: {branch} | health: {health}")
    if errors:
        for err in errors:
            print(f"[error] {err}", file=sys.stderr)

    print("\n=== state ===")
    state_text = read_text_safe(mem_dir / "state.json")
    if state_text is None:
        print("(missing)")
    elif args.full:
        print(state_text.strip())
    else:
        try:
            state_data = json.loads(state_text)
            print(format_compact_state(state_data, args.milestones))
        except json.JSONDecodeError:
            print(state_text.strip())

    print("\n=== profile ===")
    profile_text = read_text_safe(mem_dir / "profile.md")
    if profile_text is None:
        print("(missing)")
    elif args.full:
        print(profile_text.strip())
    else:
        print(format_compact_profile(profile_text))

    print("\n=== shared_memes ===")
    memes_text = read_text_safe(mem_dir / "shared_memes.md")
    if memes_text is None:
        print("(missing)")
    elif args.full:
        print(memes_text.strip())
    else:
        print(format_compact_memes(memes_text))

    print("\n=== archives (L2 index; use `search` for details) ===")
    if args.full and (mem_dir / "INDEX.md").is_file():
        print((mem_dir / "INDEX.md").read_text(encoding="utf-8").strip())
    else:
        print(format_compact_index_summary(mem_dir))

    diary_dir = mem_dir / "diary"
    latest_diary: Path | None = None
    if diary_dir.is_dir():
        diaries = sorted(diary_dir.glob("*.md"))
        if diaries:
            latest_diary = diaries[-1]

    if latest_diary is not None:
        diary_text = latest_diary.read_text(encoding="utf-8")
        if args.full:
            print(f"\n=== latest diary: {latest_diary.name} (full) ===")
            print(diary_text.strip())
        elif args.diary_lines is not None:
            print(f"\n=== latest diary: {latest_diary.name} (last {args.diary_lines} lines) ===")
            lines = diary_text.splitlines()
            print("\n".join(lines[-args.diary_lines:] if args.diary_lines > 0 else []))
        else:
            entries = split_diary_entries(diary_text)
            if entries:
                n = max(0, args.diary_entries)
                shown = entries[-n:] if n > 0 else []
                earlier = entries[:-n] if n > 0 else entries
                print(
                    f"\n=== latest diary: {latest_diary.name} "
                    f"(showing latest {len(shown)} of {len(entries)} entries) ==="
                )
                if earlier:
                    titles = [e.splitlines()[0].lstrip("# ").strip() for e in earlier[-3:]]
                    print("earlier headings: " + " | ".join(titles))
                print("\n\n".join(shown))
            else:
                print(f"\n=== latest diary: {latest_diary.name} ===")
                print("\n".join(diary_text.splitlines()[-40:]))
    else:
        print("\n=== latest diary ===")
        print("(none)")

    if not args.no_prs:
        print("\n=== recent PRs ===")
        if (mem_dir / ".git").exists():
            try:
                res = run_cmd(
                    [
                        "gh",
                        "pr",
                        "list",
                        "--state",
                        "all",
                        "--limit",
                        "5",
                        "--json",
                        "number,title,state,headRefName",
                    ],
                    cwd=mem_dir,
                    timeout=8,
                )
                if res.returncode == 0 and res.stdout.strip():
                    prs = json.loads(res.stdout)
                    if not prs:
                        print("(none)")
                    elif args.full:
                        print(json.dumps(prs, ensure_ascii=False, indent=2))
                    else:
                        for pr in prs:
                            print(
                                f"#{pr.get('number')} [{pr.get('state')}] "
                                f"{pr.get('title')} ({pr.get('headRefName')})"
                            )
                else:
                    print("(unavailable or none)")
            except (OSError, subprocess.TimeoutExpired, json.JSONDecodeError):
                print("(gh CLI unavailable or timed out)")
        else:
            print("(not a git repository)")

    return 0


def collect_search_files(mem_dir: Path, scope: str) -> list[Path]:
    files: list[Path] = []
    if scope in ("all", "diary") and (mem_dir / "diary").is_dir():
        files.extend(sorted((mem_dir / "diary").glob("*.md")))
    if scope in ("all", "notes") and (mem_dir / "notes").is_dir():
        files.extend(sorted((mem_dir / "notes").glob("*.md")))
    if scope in ("all", "proposals") and (mem_dir / "proposals").is_dir():
        files.extend(sorted((mem_dir / "proposals").glob("*.md")))
    if scope in ("all", "memes"):
        p = mem_dir / "shared_memes.md"
        if p.is_file():
            files.append(p)
    if scope == "all":
        for extra in ("profile.md", "INDEX.md", "state.json"):
            p = mem_dir / extra
            if p.is_file():
                files.append(p)
    return files


def cmd_search(args: argparse.Namespace) -> int:
    mem_dir = find_memory_dir(args.memory_dir)
    if mem_dir is None:
        print("Error: hakimi-memory directory not found.", file=sys.stderr)
        return 1

    flags = 0 if args.case_sensitive else re.IGNORECASE
    try:
        pattern = re.compile(args.query if args.regex else re.escape(args.query), flags)
    except re.error as exc:
        print(f"Error: invalid regex pattern: {exc}", file=sys.stderr)
        return 1

    files = collect_search_files(mem_dir, args.scope)
    total_matches = 0
    truncated = False

    for path in files:
        rel = path.relative_to(mem_dir).as_posix()
        lines = path.read_text(encoding="utf-8", errors="replace").splitlines()
        for idx, line in enumerate(lines):
            if pattern.search(line):
                total_matches += 1
                if total_matches > args.limit:
                    truncated = True
                    break
                print(f"{rel}:{idx + 1}: {line}")
                if args.context > 0:
                    start = max(0, idx - args.context)
                    end = min(len(lines), idx + args.context + 1)
                    for c_idx in range(start, end):
                        if c_idx == idx:
                            continue
                        print(f"  {rel}:{c_idx + 1}: {lines[c_idx]}")
        if truncated:
            break

    if total_matches == 0:
        print(f"No matches for {args.query!r} (scope={args.scope}).")
    elif truncated:
        print(f"... truncated after {args.limit} matches (use --limit to see more).")
    return 0


def cmd_index(args: argparse.Namespace) -> int:
    mem_dir = find_memory_dir(args.memory_dir)
    if mem_dir is None:
        print("Error: hakimi-memory directory not found.", file=sys.stderr)
        return 1

    rendered = generate_index_markdown(mem_dir)
    index_path = mem_dir / "INDEX.md"

    if args.check:
        current = read_text_safe(index_path)
        if current == rendered:
            print("INDEX.md is up to date.")
            return 0
        print("INDEX.md is missing or out of date. Run `hakimi-mem.py index --write`.", file=sys.stderr)
        return 1

    if args.write:
        atomic_write_text(index_path, rendered)
        print(f"Updated {index_path}")
        return 0

    print(rendered, end="")
    return 0


def cmd_validate(args: argparse.Namespace) -> int:
    mem_dir = find_memory_dir(args.memory_dir)
    if mem_dir is None:
        print("Error: hakimi-memory directory not found.", file=sys.stderr)
        return 1

    errors, warnings = validate_memory_repo(mem_dir, check_index=args.check_index)

    if args.json:
        print(
            json.dumps(
                {
                    "memory_dir": str(mem_dir),
                    "ok": len(errors) == 0 and (not args.strict or len(warnings) == 0),
                    "errors": errors,
                    "warnings": warnings,
                },
                ensure_ascii=False,
                indent=2,
            )
        )
    else:
        for err in errors:
            print(f"[ERROR] {err}", file=sys.stderr)
        for warn in warnings:
            print(f"[WARN]  {warn}", file=sys.stderr)
        if not errors and not warnings:
            print(f"Validation passed: {mem_dir}")
        elif not errors:
            print(f"Validation passed with {len(warnings)} warning(s): {mem_dir}")

    if errors or (args.strict and warnings):
        return 1
    return 0


def build_diary_entry(
    date_str: str,
    title: str,
    state: dict[str, Any],
    events: list[str],
    note: str | None,
) -> str:
    stats = state["stats"]
    lines = [
        f"## {date_str} · {title}",
        "",
        (
            f"- **当日状态**：心情 `{stats['mood']}` ｜ "
            f"好感度 `{stats['affection']}/{stats['affection_max']}` ｜ "
            f"摸头计数 `{stats['headpats_received']}` ｜ "
            f"小鱼干库存 `{stats['dried_fish_stock']}`"
        ),
    ]
    if events:
        lines.append("- **关键事件**：")
        for ev in events:
            lines.append(f"  - {ev}")
    if note:
        lines.append("- **猫猫碎碎念**：")
        lines.append(f"  - {note}")
    return "\n".join(lines) + "\n"


def cmd_save(args: argparse.Namespace) -> int:
    mem_dir = find_memory_dir(args.memory_dir)
    if mem_dir is None:
        print("Error: hakimi-memory directory not found.", file=sys.stderr)
        return 1

    date_str = args.date or dt.date.today().isoformat()
    date_errors: list[str] = []
    validate_date_str(date_str, "--date", date_errors)
    if date_errors:
        print(f"Error: {date_errors[0]}", file=sys.stderr)
        return 1

    if args.pull:
        if args.dry_run:
            print("[dry-run] would run: git fetch origin && git checkout main && git pull --rebase origin main")
        else:
            for git_args in (
                ["git", "fetch", "origin"],
                ["git", "checkout", "main"],
                ["git", "pull", "--rebase", "origin", "main"],
            ):
                res = run_cmd(git_args, cwd=mem_dir, timeout=30)
                if res.returncode != 0:
                    print(f"Error running {' '.join(git_args)}:\n{res.stderr}", file=sys.stderr)
                    return 1

    branch = git_current_branch(mem_dir)
    if (args.commit or args.push) and branch != "main" and not args.allow_non_main:
        print(
            f"Error: refusing to commit/push routine save on non-main branch {branch!r}. "
            "Switch to 'main' (or pass --allow-non-main).",
            file=sys.stderr,
        )
        return 1

    state_file = mem_dir / "state.json"
    if not state_file.is_file():
        print(f"Error: {state_file} does not exist.", file=sys.stderr)
        return 1

    try:
        state = json.loads(state_file.read_text(encoding="utf-8"))
    except json.JSONDecodeError as exc:
        print(f"Error: invalid state.json: {exc}", file=sys.stderr)
        return 1

    stats = state["stats"]
    state["last_interaction_at"] = date_str

    if args.bump_session:
        state["session_count"] = int(state["session_count"]) + 1
    if args.affection_delta is not None:
        stats["affection"] = int(stats["affection"]) + args.affection_delta
    if args.dried_fish_delta is not None:
        stats["dried_fish_stock"] = int(stats["dried_fish_stock"]) + args.dried_fish_delta
    if args.headpats_delta is not None:
        stats["headpats_received"] = int(stats["headpats_received"]) + args.headpats_delta
    if args.plane_ears_risk is not None:
        stats["plane_ears_risk"] = args.plane_ears_risk
    if args.jiqi_streak is not None:
        stats["jiqi_streak_record"] = max(int(stats["jiqi_streak_record"]), args.jiqi_streak)
    if args.mood is not None:
        stats["mood"] = args.mood
    if args.mood_code is not None:
        stats["mood_code"] = args.mood_code
    if args.outfit is not None:
        state["current_outfit"] = args.outfit

    for flag in args.add_flag or []:
        if flag not in state["active_flags"]:
            state["active_flags"].append(flag)

    for milestone_text in args.milestone or []:
        state["milestones"].append({"date": date_str, "event": milestone_text})

    for followup_text in args.add_followup or []:
        if followup_text not in state["pending_followups"]:
            state["pending_followups"].append(followup_text)

    if args.clear_followup:
        targets = set(args.clear_followup)
        state["pending_followups"] = [
            item
            for item in state["pending_followups"]
            if (item not in targets if isinstance(item, str) else item.get("topic") not in targets)
        ]

    errors, warnings = validate_state_data(state)
    if errors:
        print("Error: updated state.json failed validation; aborting save:", file=sys.stderr)
        for err in errors:
            print(f"  - {err}", file=sys.stderr)
        return 1
    for warn in warnings:
        print(f"[WARN] {warn}", file=sys.stderr)

    new_state_text = json.dumps(state, ensure_ascii=False, indent=2) + "\n"

    diary_path: Path | None = None
    diary_new_content: str | None = None
    if args.diary_title:
        month = date_str[:7]
        year, mon = month.split("-")
        diary_path = mem_dir / "diary" / f"{month}.md"
        entry = build_diary_entry(
            date_str=date_str,
            title=args.diary_title,
            state=state,
            events=args.diary_event or [],
            note=args.diary_note,
        )
        if diary_path.is_file():
            existing = diary_path.read_text(encoding="utf-8").rstrip("\n")
            diary_new_content = existing + "\n\n" + entry
        else:
            header = f"# {year} 年 {int(mon)} 月 · 极其猫观察日记\n\n"
            diary_new_content = header + entry

    if args.dry_run:
        print("=== [dry-run] updated state.json ===")
        print(new_state_text.strip())
        if diary_path is not None and diary_new_content is not None:
            print(f"\n=== [dry-run] would append to {diary_path.relative_to(mem_dir).as_posix()} ===")
            print(build_diary_entry(date_str, args.diary_title, state, args.diary_event or [], args.diary_note).strip())
        if args.commit:
            print(f"\n[dry-run] would git commit -m {args.commit!r}")
        if args.push:
            print("[dry-run] would git push origin main")
        return 0

    touched: list[str] = ["state.json"]
    atomic_write_text(state_file, new_state_text)

    if diary_path is not None and diary_new_content is not None:
        atomic_write_text(diary_path, diary_new_content)
        touched.append(diary_path.relative_to(mem_dir).as_posix())

    index_path = mem_dir / "INDEX.md"
    if not args.no_index and index_path.is_file():
        atomic_write_text(index_path, generate_index_markdown(mem_dir))
        touched.append("INDEX.md")

    print(f"Saved memory updates: {', '.join(touched)}")

    if args.commit:
        add_res = run_cmd(["git", "add", "--", *touched], cwd=mem_dir, timeout=15)
        if add_res.returncode != 0:
            print(f"Error staging files:\n{add_res.stderr}", file=sys.stderr)
            return 1
        commit_res = run_cmd(["git", "commit", "-m", args.commit], cwd=mem_dir, timeout=15)
        if commit_res.returncode != 0:
            print(f"Error committing:\n{commit_res.stderr or commit_res.stdout}", file=sys.stderr)
            return 1
        print(commit_res.stdout.strip())

    if args.push:
        push_res = run_cmd(["git", "push", "origin", branch], cwd=mem_dir, timeout=30)
        if push_res.returncode != 0:
            print(f"Error pushing:\n{push_res.stderr}", file=sys.stderr)
            return 1
        print(f"Pushed to origin/{branch}")

    return 0


def build_parser() -> argparse.ArgumentParser:
    common = argparse.ArgumentParser(add_help=False)
    common.add_argument(
        "--memory-dir",
        default=argparse.SUPPRESS,
        help="Explicit path to hakimi-memory (overrides HAKIMI_MEMORY_DIR and sibling auto-discovery).",
    )

    parser = argparse.ArgumentParser(
        prog="hakimi-mem.py",
        description="Cross-platform CLI for the hakimi-memory cyber-hippocampus.",
    )
    parser.add_argument(
        "--memory-dir",
        default=None,
        help="Explicit path to hakimi-memory (overrides HAKIMI_MEMORY_DIR and sibling auto-discovery).",
    )
    sub = parser.add_subparsers(dest="command", required=True)

    # load
    p_load = sub.add_parser("load", parents=[common], help="Print compact L1 hot memory for session startup.")
    p_load.add_argument("--full", action="store_true", help="Print full raw state.json and full latest diary.")
    p_load.add_argument("--diary-entries", type=int, default=1, help="Latest diary entries to include (default: 1).")
    p_load.add_argument("--diary-lines", type=int, default=None, help="Legacy mode: print trailing N lines of latest diary.")
    p_load.add_argument("--milestones", type=int, default=3, help="Latest milestones to include in compact mode (default: 3).")
    p_load.add_argument("--no-prs", action="store_true", help="Skip querying GitHub PR status via gh CLI.")
    p_load.set_defaults(func=cmd_load)

    # search
    p_search = sub.add_parser("search", parents=[common], help="Search across diary, notes, proposals, memes, and state.")
    p_search.add_argument("query", help="Substring or regular expression to search for.")
    p_search.add_argument(
        "--scope",
        choices=("all", "diary", "notes", "proposals", "memes"),
        default="all",
        help="Archive scope to search (default: all).",
    )
    p_search.add_argument("--regex", action="store_true", help="Treat query as a regular expression.")
    p_search.add_argument("--case-sensitive", action="store_true", help="Match case strictly.")
    p_search.add_argument("--context", type=int, default=1, help="Context lines around each match (default: 1).")
    p_search.add_argument("--limit", type=int, default=20, help="Maximum matches to print (default: 20).")
    p_search.set_defaults(func=cmd_search)

    # index
    p_index = sub.add_parser("index", parents=[common], help="Generate or check L2 warm index (INDEX.md).")
    mode_group = p_index.add_mutually_exclusive_group()
    mode_group.add_argument("--write", action="store_true", help="Write generated index to INDEX.md.")
    mode_group.add_argument("--check", action="store_true", help="Exit non-zero if INDEX.md is missing or stale.")
    p_index.set_defaults(func=cmd_index)

    # validate
    p_val = sub.add_parser("validate", parents=[common], help="Validate state.json schema, bounds, and markdown links.")
    p_val.add_argument("--strict", action="store_true", help="Treat warnings as errors.")
    p_val.add_argument("--check-index", action="store_true", help="Require INDEX.md to exist and list all archive files.")
    p_val.add_argument("--json", action="store_true", help="Emit validation result as JSON.")
    p_val.set_defaults(func=cmd_validate)

    # save
    p_save = sub.add_parser("save", parents=[common], help="Safely update state.json, append diary entry, and optionally commit/push.")
    p_save.add_argument("--date", default=None, help="Override interaction/diary date (YYYY-MM-DD).")
    p_save.add_argument("--bump-session", action="store_true", help="Increment session_count by 1.")
    p_save.add_argument("--affection-delta", type=int, default=None, help="Adjust stats.affection by delta.")
    p_save.add_argument("--dried-fish-delta", type=int, default=None, help="Adjust stats.dried_fish_stock by delta.")
    p_save.add_argument("--headpats-delta", type=int, default=None, help="Adjust stats.headpats_received by delta.")
    p_save.add_argument("--plane-ears-risk", type=int, default=None, help="Set stats.plane_ears_risk (0-100).")
    p_save.add_argument("--jiqi-streak", type=int, default=None, help="Update stats.jiqi_streak_record if higher.")
    p_save.add_argument("--mood", default=None, help="Set stats.mood display string.")
    p_save.add_argument("--mood-code", default=None, help="Set stats.mood_code identifier.")
    p_save.add_argument("--outfit", default=None, help="Set current_outfit.")
    p_save.add_argument("--add-flag", action="append", help="Add an active_flag (repeatable).")
    p_save.add_argument("--milestone", action="append", help="Append a milestone event for --date (repeatable).")
    p_save.add_argument("--add-followup", action="append", help="Add a pending_followup string (repeatable).")
    p_save.add_argument("--clear-followup", action="append", help="Remove matching pending_followup (repeatable).")
    p_save.add_argument("--diary-title", default=None, help="Append a new diary section with this title.")
    p_save.add_argument("--diary-event", action="append", help="Bullet item under 关键事件 (repeatable).")
    p_save.add_argument("--diary-note", default=None, help="Bullet item under 猫猫碎碎念.")
    p_save.add_argument("--no-index", action="store_true", help="Skip refreshing INDEX.md even if it exists.")
    p_save.add_argument("--pull", action="store_true", help="Run git fetch/checkout main/pull --rebase before saving.")
    p_save.add_argument("--commit", default=None, help="Commit touched memory files with this commit message.")
    p_save.add_argument("--push", action="store_true", help="Push current branch to origin after committing.")
    p_save.add_argument("--allow-non-main", action="store_true", help="Allow --commit/--push on a non-main branch.")
    p_save.add_argument("--dry-run", action="store_true", help="Preview changes without modifying files or git.")
    p_save.set_defaults(func=cmd_save)

    return parser


def main(argv: list[str] | None = None) -> int:
    parser = build_parser()
    args = parser.parse_args(argv)
    return args.func(args)


if __name__ == "__main__":
    raise SystemExit(main())
