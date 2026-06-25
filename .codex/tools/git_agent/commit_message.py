"""Build commit messages that follow the repo .gitmessage shape."""

from __future__ import annotations

import argparse
import textwrap
from pathlib import Path


ALLOWED_TYPES = {"feat", "fix", "docs", "refactor", "test", "chore"}


class CommitMessageError(RuntimeError):
    """Raised when a commit message cannot be built."""


def normalize_block(value: str) -> str:
    value = textwrap.dedent(value).strip()
    return value or "None"


def build_commit_message(
    commit_type: str,
    summary: str,
    why: str,
    changes: str,
    notes: str = "None",
    agent: str = "codex",
) -> str:
    commit_type = commit_type.strip().lower()
    summary = summary.strip()

    if commit_type not in ALLOWED_TYPES:
        allowed = " | ".join(sorted(ALLOWED_TYPES))
        raise CommitMessageError(f"Invalid type '{commit_type}'. Expected one of: {allowed}")
    if not summary:
        raise CommitMessageError("Summary is required.")

    return "\n".join(
        [
            f"{commit_type}: {summary}",
            "",
            "## Why",
            "",
            normalize_block(why),
            "",
            "## Changes",
            "",
            normalize_block(changes),
            "",
            "## Notes",
            "",
            normalize_block(notes),
            "",
            f"Agent: {agent}",
            "",
        ]
    )


def main() -> int:
    parser = argparse.ArgumentParser(description="Create a template-compatible commit message.")
    parser.add_argument("--type", required=True, dest="commit_type", choices=sorted(ALLOWED_TYPES))
    parser.add_argument("--summary", required=True)
    parser.add_argument("--why", required=True)
    parser.add_argument("--changes", required=True)
    parser.add_argument("--notes", default="None")
    parser.add_argument("--agent", default="codex")
    parser.add_argument("--output", help="Write message to this file instead of stdout.")
    args = parser.parse_args()

    try:
        message = build_commit_message(
            commit_type=args.commit_type,
            summary=args.summary,
            why=args.why,
            changes=args.changes,
            notes=args.notes,
            agent=args.agent,
        )
    except CommitMessageError as exc:
        print(f"Error: {exc}")
        return 1

    if args.output:
        Path(args.output).write_text(message, encoding="utf-8")
    else:
        print(message, end="")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
