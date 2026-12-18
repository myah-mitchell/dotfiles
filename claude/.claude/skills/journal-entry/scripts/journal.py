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
      and the /start-task session docs folders that belong to the day.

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
import collections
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
# User records that open with one of these are harness output, not something the user typed.
NON_PROMPT_PREFIXES = (
    "<task-notification>",
    "<agent-message",
    "<local-command-stdout>",
    "<local-command-stderr>",
    "<local-command-caveat>",
    "<bash-input>",
    "<bash-stdout>",
    "<bash-stderr>",
)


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


def record_text(record):
    """Classify a transcript record as ("prompt" | "reply", text), or (None, "") to skip it.

    A prompt typed while Claude is working is stored as a `queued_command`
    attachment instead of a user record. User records also carry things the
    user never typed: compaction summaries, task notifications, and local
    command output.
    """
    record_type = record.get("type")
    if record.get("isSidechain") or record.get("isMeta"):
        return None, ""
    if record_type == "assistant":
        message = record.get("message")
        return "reply", message_text(message.get("content") if isinstance(message, dict) else None).strip()
    if record_type == "user":
        if record.get("isCompactSummary") or record.get("isVisibleInTranscriptOnly"):
            return None, ""
        message = record.get("message")
        text = message_text(message.get("content") if isinstance(message, dict) else None)
    elif record_type == "attachment":
        attachment = record.get("attachment")
        if not isinstance(attachment, dict) or attachment.get("type") != "queued_command":
            return None, ""
        if attachment.get("commandMode") != "prompt":
            return None, ""
        text = message_text(attachment.get("prompt"))
    else:
        return None, ""
    text = SYSTEM_REMINDER_PATTERN.sub("", text).strip()
    if text.startswith(NON_PROMPT_PREFIXES):
        return None, ""
    return "prompt", text


def read_session(transcript_path, start, end, seen_record_ids, repository_for):
    """Summarize one transcript's activity inside [start, end).

    Returns one segment per repository the session worked in (keyed by the
    repository path, or None outside a repo), because a session can change
    directory partway through. `seen_record_ids` is shared across transcripts:
    a forked or continued session copies its earlier records into the new
    file, and each record should count once.
    """
    segments = {}
    title = None
    last_cwd = None
    prompt_sources = {}
    with open(transcript_path, encoding="utf-8", errors="replace") as transcript:
        for line in transcript:
            try:
                record = json.loads(line)
            except ValueError:
                continue
            if not isinstance(record, dict):
                continue
            if record.get("type") == "ai-title":
                title = record.get("aiTitle") or title
                continue
            kind, text = record_text(record)
            if not text:
                continue
            try:
                timestamp = datetime.datetime.fromisoformat(str(record.get("timestamp")).replace("Z", "+00:00"))
            except ValueError:
                continue
            if timestamp.tzinfo is None or not start <= timestamp < end:
                continue
            record_id = record.get("uuid")
            if record_id is not None:
                if record_id in seen_record_ids:
                    continue
                seen_record_ids.add(record_id)
            if kind == "prompt":
                # A queued prompt can also arrive as a user record; keep one.
                source = record["type"]
                if prompt_sources.setdefault(text, source) != source:
                    continue
            local_time = timestamp.astimezone().strftime("%H:%M")
            # A record without a working directory belongs where the session last was.
            last_cwd = record.get("cwd") or last_cwd
            segment = segments.setdefault(
                repository_for(last_cwd),
                {
                    "id": transcript_path.stem,
                    "title": None,
                    "cwd": None,
                    "branch": None,
                    "first": local_time,
                    "last": None,
                    "prompts": [],
                    "last_reply": None,
                },
            )
            segment["last"] = local_time
            segment["cwd"] = last_cwd
            segment["branch"] = record.get("gitBranch") or segment["branch"]
            if kind == "prompt":
                segment["prompts"].append(truncate(text, PROMPT_CHARACTER_LIMIT))
            else:
                segment["last_reply"] = truncate(text, REPLY_CHARACTER_LIMIT)
    for segment in segments.values():
        segment["title"] = title
    return segments


def run_git(directory, *arguments):
    result = subprocess.run(
        ["git", "-C", str(directory), *arguments],
        capture_output=True,
        text=True,
        check=False,
    )
    return result.stdout.rstrip("\n") if result.returncode == 0 else None


def resolve_repository(cwd):
    """Map a session's working directory to its main repository path, or None outside a repo.

    A worktree that has since been removed still resolves, because the walk
    climbs to the nearest directory that exists, and task worktrees live
    inside the main checkout.
    """
    if not cwd:
        return None
    directory = Path(cwd)
    while not directory.is_dir() and directory != directory.parent:
        directory = directory.parent
    output = run_git(directory, "rev-parse", "--path-format=absolute", "--git-common-dir")
    if not output:
        return None
    common_directory = Path(output)
    if common_directory.name == ".git":
        return common_directory.parent
    if ".git" in common_directory.parts and "modules" in common_directory.parts:
        # A submodule keeps its git directory inside the superproject's .git.
        top_level = run_git(directory, "rev-parse", "--show-toplevel")
        return Path(top_level) if top_level else common_directory
    # A bare repository with worktrees beside it: `proj/.bare` is project
    # `proj`, and `proj.git` is its own project.
    return common_directory.parent if common_directory.name.startswith(".") else common_directory


def sanitize_name(name):
    return re.sub(r"[^A-Za-z0-9._-]+", "-", name.removesuffix(".git")).strip("-") or "unnamed"


def project_names(repositories):
    """A heading-safe project name per repository, with None as `misc`.

    Two repositories with the same directory name, or one named `misc`, get
    their parent directory prefixed so they stay separate projects.
    """
    names = {repository: sanitize_name(repository.name) for repository in repositories if repository is not None}
    counts = collections.Counter(names.values())
    for repository, name in names.items():
        if counts[name] > 1 or name == MISC_PROJECT:
            names[repository] = sanitize_name(f"{repository.parent.name}-{repository.name}")
    names[None] = MISC_PROJECT
    return names


def commits_on_day(repository, start, end):
    log = run_git(
        repository,
        "log",
        "--branches",
        "HEAD",
        f"--since={start.isoformat()}",
        f"--until={end.isoformat()}",
        "--date=format-local:%H:%M",
        # Committer date, to match what --since and --until select on.
        "--format=%h%x09%cd%x09%an%x09%S%x09%s",
    )
    commits = []
    for line in (log or "").splitlines():
        fields = (line.split("\t", 4) + [""] * 5)[:5]
        commits.append(dict(zip(("hash", "time", "author", "ref", "subject"), fields)))
    return commits


def session_docs_on_day(repository, branches, start, end):
    """The /start-task session docs folders that belong to a day's work.

    /start-task keeps them at ~/.local/.claude/<repo directory name>/<branch>/,
    so a branch like `fix/foo` nests a level deeper. A folder counts when it
    holds files modified that day, or when it is named after a branch one of
    the day's sessions was on. The second rule matters for a past day, whose
    files have usually been modified again since.
    """
    project_directory = session_docs_directory() / repository.name
    if repository.name == "journal" or not project_directory.is_dir():
        return []
    folders = {}
    for directory, _, file_names in os.walk(project_directory):
        modified = sorted(
            file_name
            for file_name in file_names
            if start.timestamp() <= (Path(directory) / file_name).stat().st_mtime < end.timestamp()
        )
        if modified and Path(directory) != project_directory:
            folders[directory] = modified
    for branch in branches:
        branch_directory = project_directory / branch
        if branch and branch_directory.is_dir() and project_directory in branch_directory.resolve().parents:
            folders.setdefault(str(branch_directory), [])
    return [{"path": path, "modified_files": folders[path]} for path in sorted(folders)]


def gather(day, only_project=None):
    start, end = day_bounds(day)
    resolved = {}

    def repository_for(cwd):
        if cwd not in resolved:
            resolved[cwd] = resolve_repository(cwd)
        return resolved[cwd]

    # Oldest transcript first, so a record copied into a continued session's
    # file is counted in the file it was first written to.
    transcripts = sorted(
        (path.stat().st_mtime, path) for path in transcripts_directory().glob("*/*.jsonl")
    )
    sessions_by_repository = {}
    seen_record_ids = set()
    for modified_time, transcript_path in transcripts:
        if modified_time < start.timestamp():
            continue
        for repository, segment in read_session(transcript_path, start, end, seen_record_ids, repository_for).items():
            sessions_by_repository.setdefault(repository, []).append(segment)
    names = project_names(sessions_by_repository)
    projects = []
    for repository, sessions in sessions_by_repository.items():
        sessions.sort(key=lambda session: session["first"])
        branches = {session["branch"] for session in sessions}
        projects.append(
            {
                "name": names[repository],
                "repo": str(repository) if repository else None,
                "sessions": sessions,
                "commits": commits_on_day(repository, start, end) if repository else [],
                "session_docs": session_docs_on_day(repository, branches, start, end) if repository else [],
            }
        )
    projects.sort(key=lambda project: project["name"])
    entry = entry_path(day)
    return {
        "date": day.isoformat(),
        "entry_path": str(entry),
        "entry_exists": entry.exists(),
        "projects": [project for project in projects if only_project in (None, project["name"])],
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
