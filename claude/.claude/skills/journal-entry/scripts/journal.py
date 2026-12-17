#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""Deterministic half of the journal-entry skill.

The skill (../SKILL.md) writes a daily work journal under
~/.local/.claude/journal/. The model does the summarizing; this script does
the two parts that have to be exact:

  journal.py gather [DATE] [--project NAME]
      Print a JSON digest of one local calendar day's Claude Code work, read
      from the transcripts in ~/.claude/projects/. Sessions are grouped by
      project (the main repo's directory name, so worktrees and
      subdirectories fold together; sessions outside a git repo become
      "misc"). Each project also carries that day's commits on local branches
      and the /start-task session docs folders touched that day.

  journal.py link DATE
      Read the `## <project>` headings of that day's entry and point the
      symlinks in ~/.local/.claude/journal/current/ at it: `journal-entry`,
      plus `project-<name>` for each heading. A link that already points at a
      newer entry is left alone, so backfilling an old day never moves a link
      backwards.

DATE is YYYY-MM-DD, "today", or "yesterday"; gather defaults to today.
Standard library only.
"""

import argparse
import datetime
import json
import os
import re
import subprocess
import sys
from pathlib import Path

MISC_PROJECT = "misc"
PROMPT_CHARACTER_LIMIT = 600
REPLY_CHARACTER_LIMIT = 2000
PROJECT_NAME_PATTERN = re.compile(r"^[A-Za-z0-9._-]+$")
HEADING_PATTERN = re.compile(r"^## +(.+?)\s*$")
SYSTEM_REMINDER_PATTERN = re.compile(r"<system-reminder>.*?</system-reminder>", re.DOTALL)


def transcripts_directory():
    return Path.home() / ".claude" / "projects"


def session_docs_directory():
    return Path.home() / ".local" / ".claude"


def journal_directory():
    return session_docs_directory() / "journal"


def entry_path(day):
    return journal_directory() / f"{day:%Y}" / f"{day:%m}" / f"{day:%d}.md"


def parse_day(text):
    if text in (None, "", "today"):
        return datetime.date.today()
    if text == "yesterday":
        return datetime.date.today() - datetime.timedelta(days=1)
    try:
        return datetime.date.fromisoformat(text)
    except ValueError:
        raise SystemExit(f"journal.py: not a date (want YYYY-MM-DD, today, or yesterday): {text!r}")


def day_bounds(day):
    """The local calendar day as an aware [start, end) pair."""
    start = datetime.datetime.combine(day, datetime.time.min).astimezone()
    end = datetime.datetime.combine(day + datetime.timedelta(days=1), datetime.time.min).astimezone()
    return start, end


def truncate(text, limit):
    text = text.strip()
    return text if len(text) <= limit else text[:limit].rstrip() + " [...]"


def message_text(content):
    """The plain text of a transcript message, or "" for tool traffic."""
    if isinstance(content, str):
        return content
    if not isinstance(content, list):
        return ""
    if any(isinstance(block, dict) and block.get("type") == "tool_result" for block in content):
        return ""
    return "\n".join(
        block.get("text", "")
        for block in content
        if isinstance(block, dict) and block.get("type") == "text"
    )


def read_session(transcript_path, start, end):
    """Summarize one transcript's activity inside [start, end), or None if it has none."""
    session = {
        "id": transcript_path.stem,
        "title": None,
        "cwd": None,
        "branch": None,
        "first": None,
        "last": None,
        "prompts": [],
        "last_reply": None,
    }
    with open(transcript_path, encoding="utf-8", errors="replace") as transcript:
        for line in transcript:
            try:
                record = json.loads(line)
            except ValueError:
                continue
            if not isinstance(record, dict):
                continue
            record_type = record.get("type")
            if record_type == "ai-title":
                session["title"] = record.get("aiTitle") or session["title"]
                continue
            if record_type not in ("user", "assistant") or record.get("isSidechain") or record.get("isMeta"):
                continue
            try:
                timestamp = datetime.datetime.fromisoformat(str(record.get("timestamp")).replace("Z", "+00:00"))
            except ValueError:
                continue
            if timestamp.tzinfo is None or not start <= timestamp < end:
                continue
            message = record.get("message")
            text = message_text(message.get("content") if isinstance(message, dict) else None)
            if record_type == "user":
                text = SYSTEM_REMINDER_PATTERN.sub("", text)
            if not text.strip():
                continue
            local_time = timestamp.astimezone().strftime("%H:%M")
            session["first"] = session["first"] or local_time
            session["last"] = local_time
            session["cwd"] = record.get("cwd") or session["cwd"]
            session["branch"] = record.get("gitBranch") or session["branch"]
            if record_type == "user":
                session["prompts"].append(truncate(text, PROMPT_CHARACTER_LIMIT))
            else:
                session["last_reply"] = truncate(text, REPLY_CHARACTER_LIMIT)
    return session if session["first"] else None


def run_git(directory, *arguments):
    result = subprocess.run(
        ["git", "-C", str(directory), *arguments],
        capture_output=True,
        text=True,
        check=False,
    )
    return result.stdout.strip() if result.returncode == 0 else None


def resolve_project(cwd):
    """Map a session's working directory to (project name, main repo path or None).

    A worktree that has since been removed still resolves, because the walk
    climbs to the nearest directory that exists, and task worktrees live
    inside the main checkout.
    """
    if not cwd:
        return MISC_PROJECT, None
    directory = Path(cwd)
    while not directory.is_dir() and directory != directory.parent:
        directory = directory.parent
    common_directory = run_git(directory, "rev-parse", "--path-format=absolute", "--git-common-dir")
    if common_directory is None:
        return MISC_PROJECT, None
    repository = Path(common_directory).parent
    if Path(common_directory).name != ".git":
        # A submodule or bare repo: the common dir isn't <repo>/.git.
        top_level = run_git(directory, "rev-parse", "--show-toplevel")
        repository = Path(top_level) if top_level else Path(common_directory)
    name = re.sub(r"[^A-Za-z0-9._-]+", "-", repository.name).strip("-") or MISC_PROJECT
    return name, repository


def commits_on_day(repository, start, end):
    log = run_git(
        repository,
        "log",
        "--branches",
        "HEAD",
        f"--since={start.isoformat()}",
        f"--until={end.isoformat()}",
        "--date=format-local:%H:%M",
        "--format=%h%x09%ad%x09%S%x09%s",
    )
    commits = []
    for line in (log or "").splitlines():
        commit_hash, time, reference, subject = line.split("\t", 3)
        commits.append({"hash": commit_hash, "time": time, "ref": reference, "subject": subject})
    return commits


def session_docs_on_day(project_name, start, end):
    """The /start-task session docs folders for a project with files modified that day."""
    project_directory = session_docs_directory() / project_name
    if project_name in (MISC_PROJECT, "journal") or not project_directory.is_dir():
        return []
    folders = []
    for task_directory in sorted(path for path in project_directory.iterdir() if path.is_dir()):
        files = sorted(
            path.name
            for path in task_directory.iterdir()
            if path.is_file() and start.timestamp() <= path.stat().st_mtime < end.timestamp()
        )
        if files:
            folders.append({"path": str(task_directory), "files": files})
    return folders


def gather(day, only_project=None):
    start, end = day_bounds(day)
    projects = {}
    resolved = {}
    for transcript_path in sorted(transcripts_directory().glob("*/*.jsonl")):
        if transcript_path.stat().st_mtime < start.timestamp():
            continue
        session = read_session(transcript_path, start, end)
        if session is None:
            continue
        cwd = session["cwd"]
        if cwd not in resolved:
            resolved[cwd] = resolve_project(cwd)
        name, repository = resolved[cwd]
        project = projects.setdefault(name, {"name": name, "repo": None, "sessions": []})
        if repository is not None:
            project["repo"] = str(repository)
        project["sessions"].append(session)
    for project in projects.values():
        project["sessions"].sort(key=lambda session: session["first"])
        project["commits"] = commits_on_day(project["repo"], start, end) if project["repo"] else []
        project["session_docs"] = session_docs_on_day(project["name"], start, end)
    entry = entry_path(day)
    return {
        "date": day.isoformat(),
        "entry_path": str(entry),
        "entry_exists": entry.exists(),
        "projects": [
            projects[name] for name in sorted(projects) if only_project in (None, name)
        ],
    }


def entry_projects(entry):
    """The `## ` headings of an entry, skipping fenced code blocks."""
    names = []
    inside_fence = False
    for line in entry.read_text(encoding="utf-8").splitlines():
        if line.lstrip().startswith(("```", "~~~")):
            inside_fence = not inside_fence
            continue
        match = None if inside_fence else HEADING_PATTERN.match(line)
        if match and match.group(1) not in names:
            names.append(match.group(1))
    return names


def linked_day(link):
    """The day of the entry a current/ symlink points at, or None if it can't be told."""
    try:
        year, month, file_name = Path(os.readlink(link)).parts[-3:]
        return datetime.date(int(year), int(month), int(Path(file_name).stem))
    except (OSError, ValueError):
        return None


def link(day):
    entry = entry_path(day)
    if not entry.is_file():
        raise SystemExit(f"journal.py: no entry at {entry}")
    names = entry_projects(entry)
    invalid = [name for name in names if not PROJECT_NAME_PATTERN.match(name)]
    if invalid:
        raise SystemExit(
            "journal.py: every `## ` heading must be a bare project name "
            f"(letters, digits, '.', '_', '-'); fix: {invalid}"
        )
    current_directory = journal_directory() / "current"
    current_directory.mkdir(parents=True, exist_ok=True)
    target = os.path.relpath(entry, current_directory)
    for link_name in ["journal-entry"] + [f"project-{name}" for name in names]:
        link_path = current_directory / link_name
        if link_path.exists() and not link_path.is_symlink():
            raise SystemExit(f"journal.py: {link_path} exists and is not a symlink; not replacing it")
        existing_day = linked_day(link_path) if link_path.is_symlink() else None
        if existing_day is not None and existing_day > day and link_path.exists():
            print(f"kept     {link_name} -> {os.readlink(link_path)} (newer than {day})")
            continue
        # Build the link beside its final name and rename it into place, so a
        # reader never sees the link missing.
        temporary_path = current_directory / f".{link_name}.tmp"
        temporary_path.unlink(missing_ok=True)
        temporary_path.symlink_to(target)
        os.replace(temporary_path, link_path)
        print(f"linked   {link_name} -> {target}")


def main():
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    subcommands = parser.add_subparsers(dest="command", required=True)
    gather_parser = subcommands.add_parser("gather", help="print a JSON digest of one day's work")
    gather_parser.add_argument("date", nargs="?")
    gather_parser.add_argument("--project", help="limit the digest to one project")
    link_parser = subcommands.add_parser("link", help="update the current/ symlinks for one day's entry")
    link_parser.add_argument("date")
    arguments = parser.parse_args()
    day = parse_day(arguments.date)
    if arguments.command == "gather":
        json.dump(gather(day, arguments.project), sys.stdout, indent=1, ensure_ascii=False)
        print()
    else:
        link(day)


if __name__ == "__main__":
    main()
