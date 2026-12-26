---
name: create-commits
description: >-
  Turn pending working-tree changes into one or more local commits, drafting each commit message and getting the user's approval before committing. Trigger on "/create-commits", "commit my changes", "make a commit", "let's commit this", or similar explicit requests to commit pending changes. Never pushes; pushing happens separately via /push-changes. Never run it proactively; only on an explicit user request to commit.
---

# /create-commits: Reviewed Commit

## Purpose

Turn pending working-tree changes into local commits, but only after presenting each proposed commit (files, diff, and drafted message) to the user for approval first. Companion to `/push-changes`: this skill only ever creates commits, never pushes them; `/push-changes` is the separate, later step that reviews already-made commits and pushes.

Never run this proactively. Only run it when the user explicitly asks to commit.

## Step 1: See what's changed

```bash
git status
git diff
git diff --staged
git log --oneline -10
```

Also check whether the repo documents its own commit convention: a `CONTRIBUTING` file, a commitlint config (`commitlint.config.*`, `.commitlintrc*`), or a PR/MR template. If there's nothing staged or unstaged, tell the user there's nothing to commit and stop.

## Step 2: Group changes into logical commits

Read through the diff and decide commit boundaries:

- If every change belongs to one coherent piece of work, propose a single commit.
- If the diff spans unrelated concerns (e.g. an unrelated formatting fix alongside a feature change, or edits to two unrelated packages), propose splitting into multiple commits, one per logical concern. Never lump unrelated changes into one commit just because they happened to be edited in the same session.

For each proposed commit, list exactly which files (or hunks) belong to it.

## Step 3: Draft each commit message

For each proposed commit, draft a message that:

- Follows the repo's documented commit convention if Step 1 found one. Otherwise it follows the Conventional Commits format in global instructions in `~/.claude/rules/global.md` (*Git* section), even if the repo's existing history doesn't.
- Has a summary line of about 50 characters, never over 72. Add a body only when the summary can't carry the change, and then as a few short bullets, not paragraphs.
- States the change and its intent, not a narration of the diff.
- Never uses em-dashes, never adds a trailer or attribution line.

## Step 4: Review each proposed commit

Review the proposed commits in batches: one AskUserQuestion call with one question per commit, up to four (the tool's limit), so each commit gets its own tab and the user answers the whole batch at once. More than four commits take more than one batch, in order. Bash output (`git diff`, `git show`) is often collapsed or hidden in the user's terminal, so never rely on it to show the user anything. The question dialog can also cover the reply while it's open, so every commit's review block goes in both places.

A review block is the exact drafted message (summary line, blank line, body if there is one), then a blank line, then a `git diff --stat`-style list of the files in that commit. Never shorten it to the summary line alone.

- In the reply, before the call, print each commit's review block in a `text` fence under a `Commit 2 of 3` label. Add at most three lines per commit on anything surprising in the diff; never paste a long raw diff there.
- Make each question's text the position (`Commit 2 of 3`) followed by the same review block on the lines below it, so the dialog stands on its own. Its `header` is the position (`Commit 2/3`).
- If the tool's options accept a `preview` field, also put the review block there, identically in every option. If they don't, leave it out; the reply and the question text already carry it.

Options for each question:

- "Commit as written (Recommended)"
- "Show the full diff first": after the batch, print the diff for just this commit's files in the reply (in a `diff` fence, split into readable chunks if long), then ask about this commit again
- "Skip this one, leave it uncommitted"
- (Other: type a replacement subject/body for this commit)

Record the outcome for every commit in the batch, then re-ask any marked "Show the full diff first" (batched the same way) before moving to the next batch. Since commits are staged by file, a commit that's re-asked or skipped doesn't block committing the approved ones around it.

Remember which commits were approved here, as written or reworded. `/push-changes` treats them as already reviewed if it runs later in this conversation (its Step 2), so the user isn't asked about the same commit twice.

## Step 5: Stage and commit

For each commit the user approved (as-written or reworded), in order:

```bash
git add <specific files>
git commit -m "$(cat <<'EOF'
<subject>

<body, if any>
EOF
)"
```

Stage files by name, never `git add -A` or `git add .`: a broad add can sweep in files that belong to a different proposed commit, or untracked files the user hasn't reviewed. Skip commits the user chose to skip; leave that path's changes uncommitted.

If anything staged looks like it could hold a secret (`.env`, credentials, keys) even from an innocuous-looking filename, stop and check its contents with the user before committing it.

## Step 6: Confirm

Show the user the resulting `git log --oneline -n <count>` and a final `git status` so they can see exactly what got committed and what (if anything) is still uncommitted. Remind them nothing was pushed; they use `/push-changes` when ready to push.

## Safety rules

- Never push. This skill only ever creates local commits; pushing is `/push-changes`'s job alone.
- Never `git add -A` or `git add .`. Always stage specific files.
- Never skip Step 4's review, even for a single trivial-looking commit.
- Never amend an existing commit here. Always create a new one.
