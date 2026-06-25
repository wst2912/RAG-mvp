---
name: agent-atomic-commit
description: Use when Codex has modified files and should create an atomic git commit based on the inspected diff, following the repo commit template, avoiding git add ., and preserving agent work history.
---

# Agent Atomic Commit

Use this skill after Codex completes one meaningful set of file changes and the user expects agent work to be recorded in git history.

## Core Rules

- Read the current repo instructions before committing.
- Inspect the actual diff before writing the commit message.
- Commit only explicit files. Never use `git add .`.
- Keep each commit atomic: one coherent change per commit.
- Build the message from the staged diff, using the repo `.gitmessage` shape.
- Include the `Agent: codex` trailer unless the user requests a different agent marker.
- Do not commit when the work is incomplete, tests or checks failed in a way that invalidates the change, or the user asks to pause.

## Workflow

1. Check repo state with `git status --short`.
2. Review unstaged changes for the intended files with `git diff -- <files>`.
3. Stage only explicit files with `git add -- <files>`.
4. Review the staged diff with `git diff --staged`.
5. Write a commit message that matches `.gitmessage` and describes only the staged diff.
6. Commit with `git commit -F <message-file>` or use `.codex/tools/git_agent/atomic_commit.py`.
7. Report the commit hash and a brief summary.

## Preferred Helper

Use the project helper when available:

```bash
python .codex/tools/git_agent/atomic_commit.py \
  --file path/to/file \
  --type docs \
  --summary "update agent commit workflow" \
  --why "Keep agent changes traceable in git history." \
  --changes "- Add atomic commit rules.\n- Add helper scripts." \
  --notes "None"
```

The helper reads `.codex/agent.identity.toml` for the agent trailer and git author identity, then prints the unstaged diff, staged diff, identity, and final commit message before committing.

## Failure Handling

- If the repo has not been initialized, tell the user to run `git init` before committing.
- If unrelated changes are present, leave them unstaged and mention them separately.
- If a file is missing or no staged diff exists, stop and report the reason.
- If the commit fails, report the failing command context and do not push.
