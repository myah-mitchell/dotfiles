"""Tests for the journal-entry skill's helper script.

Run from the repo root: python3 -m unittest discover tests
"""

import datetime
import importlib.util
import json
import os
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

SCRIPT_PATH = Path(__file__).resolve().parent.parent / "claude/.claude/skills/journal-entry/scripts/journal.py"
# Importing the script would otherwise leave a __pycache__ beside it, inside a
# directory that is deployed into ~/.claude.
sys.dont_write_bytecode = True
specification = importlib.util.spec_from_file_location("journal", SCRIPT_PATH)
journal = importlib.util.module_from_spec(specification)
specification.loader.exec_module(journal)

DAY = datetime.date(2026, 3, 10)


def local_noon_utc(day):
    """Noon local time on `day`, as the UTC `Z` timestamp transcripts use."""
    noon = datetime.datetime.combine(day, datetime.time(12)).astimezone()
    return noon.astimezone(datetime.timezone.utc).strftime("%Y-%m-%dT%H:%M:%S.000Z")


class JournalTestCase(unittest.TestCase):
    def setUp(self):
        temporary_directory = tempfile.TemporaryDirectory()
        self.addCleanup(temporary_directory.cleanup)
        self.home = Path(temporary_directory.name).resolve()
        original_home = os.environ.get("HOME")
        os.environ["HOME"] = str(self.home)
        self.addCleanup(os.environ.__setitem__, "HOME", original_home)

    def write_transcript(self, session_id, records):
        directory = self.home / ".claude/projects/-some-project"
        directory.mkdir(parents=True, exist_ok=True)
        path = directory / f"{session_id}.jsonl"
        path.write_text("".join(json.dumps(record) + "\n" for record in records))
        return path

    def user_record(self, day, cwd, text, **extra_fields):
        self.record_count = getattr(self, "record_count", 0) + 1
        return {
            **extra_fields,
            "uuid": extra_fields.get("uuid", f"record-{self.record_count}"),
            "type": "user",
            "timestamp": local_noon_utc(day),
            "cwd": str(cwd),
            "gitBranch": "main",
            "message": {"role": "user", "content": text},
        }

    def make_repository(self, name):
        repository = self.home / "code" / name
        repository.mkdir(parents=True)
        subprocess.run(["git", "init", "--quiet", str(repository)], check=True)
        return repository

    def write_entry(self, day, text):
        entry = journal.entry_path(day)
        entry.parent.mkdir(parents=True, exist_ok=True)
        entry.write_text(text)
        return entry

    def current_link(self, name):
        return os.readlink(self.home / ".local/.claude/journal/current" / name)


class GatherTest(JournalTestCase):
    def test_only_the_requested_day_is_included(self):
        repository = self.make_repository("alpha")
        self.write_transcript(
            "session-one",
            [
                self.user_record(DAY - datetime.timedelta(days=1), repository, "yesterday's prompt"),
                self.user_record(DAY, repository, "today's prompt <system-reminder>noise</system-reminder>"),
                {
                    "type": "assistant",
                    "timestamp": local_noon_utc(DAY),
                    "message": {"content": [{"type": "text", "text": "done"}]},
                },
                {"type": "ai-title", "aiTitle": "A title"},
                "not a record",
            ],
        )
        self.write_transcript("session-old", [self.user_record(DAY - datetime.timedelta(days=1), repository, "old")])

        digest = journal.gather(DAY)

        self.assertEqual([project["name"] for project in digest["projects"]], ["alpha"])
        (session,) = digest["projects"][0]["sessions"]
        self.assertEqual(session["prompts"], ["today's prompt"])
        self.assertEqual(session["last_reply"], "done")
        self.assertEqual(session["title"], "A title")
        self.assertFalse(digest["entry_exists"])

    def test_tool_results_and_sidechains_are_not_prompts(self):
        repository = self.make_repository("alpha")
        tool_result = self.user_record(DAY, repository, [{"type": "tool_result", "content": "output"}])
        sidechain = dict(self.user_record(DAY, repository, "sub-agent prompt"), isSidechain=True)
        self.write_transcript("session-one", [tool_result, sidechain])

        self.assertEqual(journal.gather(DAY)["projects"], [])

    def test_subdirectories_and_removed_worktrees_fold_into_the_repository(self):
        repository = self.make_repository("alpha")
        (repository / "nested").mkdir()
        removed_worktree = repository / ".claude/worktrees/gone"
        self.write_transcript("session-one", [self.user_record(DAY, repository / "nested", "one")])
        self.write_transcript("session-two", [self.user_record(DAY, removed_worktree, "two")])

        (project,) = journal.gather(DAY)["projects"]

        self.assertEqual(project["name"], "alpha")
        self.assertEqual(project["repo"], str(repository))
        self.assertEqual(len(project["sessions"]), 2)

    def test_harness_output_in_user_records_is_not_a_prompt(self):
        repository = self.make_repository("alpha")
        self.write_transcript(
            "session-one",
            [
                self.user_record(DAY, repository, "This session is being continued", isCompactSummary=True),
                self.user_record(DAY, repository, "<task-notification>\n<task-id>1</task-id>"),
                self.user_record(DAY, repository, "<local-command-stdout>ok</local-command-stdout>"),
                self.user_record(DAY, repository, "a real prompt"),
            ],
        )

        (project,) = journal.gather(DAY)["projects"]

        self.assertEqual(project["sessions"][0]["prompts"], ["a real prompt"])

    def test_a_prompt_queued_mid_turn_is_included_once(self):
        repository = self.make_repository("alpha")

        def queued(text, mode="prompt"):
            return {
                "type": "attachment",
                "timestamp": local_noon_utc(DAY),
                "cwd": str(repository),
                "attachment": {"type": "queued_command", "commandMode": mode, "prompt": text},
            }

        self.write_transcript(
            "session-one",
            [
                self.user_record(DAY, repository, "first"),
                queued("stop, keep the old flag name"),
                queued("delivered both ways"),
                self.user_record(DAY, repository, "delivered both ways"),
                queued("<task-notification>done", mode="task-notification"),
            ],
        )

        (project,) = journal.gather(DAY)["projects"]

        self.assertEqual(
            project["sessions"][0]["prompts"],
            ["first", "stop, keep the old flag name", "delivered both ways"],
        )

    def test_records_copied_into_a_continued_session_count_once(self):
        repository = self.make_repository("alpha")
        morning = self.user_record(DAY, repository, "morning prompt")
        original = self.write_transcript("session-one", [morning])
        os.utime(original, (original.stat().st_atime, original.stat().st_mtime - 60))
        self.write_transcript("session-two", [morning, self.user_record(DAY, repository, "afternoon prompt")])

        (project,) = journal.gather(DAY)["projects"]

        self.assertEqual(
            {session["id"]: session["prompts"] for session in project["sessions"]},
            {"session-one": ["morning prompt"], "session-two": ["afternoon prompt"]},
        )

    def test_a_session_that_changes_repository_is_split_between_projects(self):
        alpha = self.make_repository("alpha")
        beta = self.make_repository("beta")
        self.write_transcript(
            "session-one",
            [self.user_record(DAY, alpha, "alpha work"), self.user_record(DAY, beta, "beta question")],
        )

        projects = {project["name"]: project for project in journal.gather(DAY)["projects"]}

        self.assertEqual(projects["alpha"]["sessions"][0]["prompts"], ["alpha work"])
        self.assertEqual(projects["beta"]["sessions"][0]["prompts"], ["beta question"])

    def test_repositories_sharing_a_directory_name_stay_separate(self):
        fork = self.make_repository("fork/zellij")
        upstream = self.make_repository("upstream/zellij")
        self.write_transcript("session-one", [self.user_record(DAY, fork, "one")])
        self.write_transcript("session-two", [self.user_record(DAY, upstream, "two")])

        projects = journal.gather(DAY)["projects"]

        self.assertEqual([project["name"] for project in projects], ["fork-zellij", "upstream-zellij"])
        self.assertEqual([project["repo"] for project in projects], [str(fork), str(upstream)])

    def test_commits_carry_their_author_and_survive_an_empty_subject(self):
        repository = self.make_repository("alpha")
        environment = dict(os.environ, GIT_AUTHOR_DATE=local_noon_utc(DAY), GIT_COMMITTER_DATE=local_noon_utc(DAY))
        subprocess.run(
            ["git", "-C", str(repository), "-c", "user.name=Someone Else", "-c", "user.email=someone@example.com",
             "commit", "--quiet", "--allow-empty", "--allow-empty-message", "-m", ""],
            check=True,
            env=environment,
        )
        self.write_transcript("session-one", [self.user_record(DAY, repository, "hello")])

        (project,) = journal.gather(DAY)["projects"]

        (commit,) = project["commits"]
        self.assertEqual((commit["author"], commit["subject"]), ("Someone Else", ""))

    def test_session_docs_are_found_by_modified_day_and_by_branch(self):
        repository = self.make_repository("alpha")
        noon = datetime.datetime.combine(DAY, datetime.time(12)).timestamp()
        docs = self.home / ".local/.claude/alpha"
        for folder, modified in (("fix/nested", noon), ("main", noon + 3 * 86400), ("other", noon + 3 * 86400)):
            (docs / folder).mkdir(parents=True)
            (docs / folder / "task-plan.md").write_text("plan")
            os.utime(docs / folder / "task-plan.md", (modified, modified))
        self.write_transcript("session-one", [self.user_record(DAY, repository, "hello")])

        (project,) = journal.gather(DAY)["projects"]

        self.assertEqual(
            project["session_docs"],
            [
                {"path": str(docs / "fix/nested"), "modified_files": ["task-plan.md"]},
                {"path": str(docs / "main"), "modified_files": []},
            ],
        )

    def test_sessions_outside_a_repository_are_misc(self):
        plain_directory = self.home / "plain"
        plain_directory.mkdir()
        self.write_transcript("session-one", [self.user_record(DAY, plain_directory, "hello")])

        (project,) = journal.gather(DAY)["projects"]

        self.assertEqual(project["name"], "misc")
        self.assertIsNone(project["repo"])
        self.assertEqual(project["commits"], [])


class LinkTest(JournalTestCase):
    def test_links_are_relative_and_one_per_heading(self):
        self.write_entry(DAY, "# Journal\n\n## alpha\n\ntext\n\n```markdown\n## not-a-project\n```\n\n## misc\n")

        journal.link(DAY)

        current = self.home / ".local/.claude/journal/current"
        self.assertEqual(sorted(path.name for path in current.iterdir()), ["journal-entry", "project-alpha", "project-misc"])
        self.assertEqual(self.current_link("project-alpha"), "../2026/03/10.md")
        self.assertTrue((current / "journal-entry").resolve().samefile(journal.entry_path(DAY)))

    def test_an_older_entry_never_moves_a_link_backwards(self):
        earlier = DAY - datetime.timedelta(days=9)
        self.write_entry(DAY, "## alpha\n")
        self.write_entry(earlier, "## alpha\n\n## beta\n")

        journal.link(DAY)
        journal.link(earlier)

        self.assertEqual(self.current_link("journal-entry"), "../2026/03/10.md")
        self.assertEqual(self.current_link("project-alpha"), "../2026/03/10.md")
        self.assertEqual(self.current_link("project-beta"), "../2026/03/01.md")

    def test_a_newer_entry_moves_only_its_own_projects(self):
        later = DAY + datetime.timedelta(days=1)
        self.write_entry(DAY, "## alpha\n\n## beta\n")
        self.write_entry(later, "## beta\n")

        journal.link(DAY)
        journal.link(later)

        self.assertEqual(self.current_link("journal-entry"), "../2026/03/11.md")
        self.assertEqual(self.current_link("project-alpha"), "../2026/03/10.md")
        self.assertEqual(self.current_link("project-beta"), "../2026/03/11.md")

    def test_a_dangling_newer_link_is_replaced(self):
        current = self.home / ".local/.claude/journal/current"
        current.mkdir(parents=True)
        (current / "journal-entry").symlink_to("../2026/12/31.md")
        self.write_entry(DAY, "## alpha\n")

        journal.link(DAY)

        self.assertEqual(self.current_link("journal-entry"), "../2026/03/10.md")

    def test_a_heading_that_is_not_a_project_name_is_rejected(self):
        self.write_entry(DAY, "## alpha\n\n## Next steps\n")

        with self.assertRaises(SystemExit):
            journal.link(DAY)

        self.assertFalse((self.home / ".local/.claude/journal/current").exists())

    def test_a_real_file_in_current_is_not_replaced(self):
        current = self.home / ".local/.claude/journal/current"
        current.mkdir(parents=True)
        (current / "journal-entry").write_text("mine")
        self.write_entry(DAY, "## alpha\n")

        with self.assertRaises(SystemExit):
            journal.link(DAY)

        self.assertEqual((current / "journal-entry").read_text(), "mine")


if __name__ == "__main__":
    unittest.main()
