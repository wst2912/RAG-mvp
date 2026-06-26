---
name: agent-atomic-commit
description: Use when Codex should create a compact atomic git commit for a coherent checkpoint, with explicit staging, template-shaped messages, and minimal diff/status output.
---

# Agent Atomic Commit

Use this skill when the user wants a completed, coherent checkpoint recorded in git history.

## Commit Timing

- Commit only at coherent checkpoints: a complete logical change that can be described and reverted independently.
- Do not commit after every small edit unless the user explicitly asks.
- Commit only when the user expects a commit or repo instructions clearly require one.
- During ongoing work, prefer reporting changed-path counts over dumping status or diffs.

## Core Rules

- Read current repo instructions before committing.
- Stage only explicit files. Never use `git add .`.
- Keep each commit atomic and scoped to the staged files.
- Build the message from the staged file list and relevant context, using the repo `.gitmessage` shape.
- Include the `Agent: codex` trailer unless the user requests a different agent marker.
- Do not commit incomplete work, invalid changes, or work the user asked to pause.

## Compact Workflow

1. Check workspace size with `git status --short | wc -l`.
2. Stage explicit files with `git add -- <files>`.
3. Inspect staged scope with `git diff --staged --name-only`.
4. Use `git diff --staged --stat` or full diff only when needed to verify risky content or write an accurate message.
5. Commit with `git commit -F <message-file>` or `.codex/tools/git_agent/atomic_commit.py`.
6. Report commit hash and subject; do not relay long create-mode lists unless requested.

## Preferred Helper

Use the project helper when available:

```bash
python3 .codex/tools/git_agent/atomic_commit.py \
  --file path/to/file \
  --type docs \
  --summary "update agent commit workflow" \
  --why "Keep agent changes traceable in git history." \
  --changes "- Add compact commit rules." \
  --notes "None"
```

Add `--show-stat` or `--show-diff` only when compact file lists are insufficient.

## Failure Handling

- If the repo has not been initialized, ask before running `git init` unless the user explicitly requested initialization.
- If unrelated changes are present, leave them unstaged and mention the changed-path count.
- If no staged diff exists, stop and report the reason.
- If commit fails, report the failing command context and do not push.
