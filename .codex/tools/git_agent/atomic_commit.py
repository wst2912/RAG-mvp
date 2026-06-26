"""Create an explicit-file atomic commit with compact diff inspection."""

from __future__ import annotations

import argparse
import subprocess
import sys
import tempfile
from pathlib import Path

try:
    import tomllib
except ModuleNotFoundError:
    import tomli as tomllib  # type: ignore

try:
    from git_agent.commit_message import CommitMessageError, build_commit_message
except ModuleNotFoundError:
    from commit_message import CommitMessageError, build_commit_message


PROJECT_ROOT_MARKERS = ("AGENTS.md", ".gitmessage", ".git")
IDENTITY_CONFIG_PATH = ".codex/agent.identity.toml"


class AtomicCommitError(RuntimeError):
    """Raised when the atomic commit workflow cannot continue."""


def find_project_root(start: str | Path | None = None) -> Path:
    current = Path(start or Path.cwd()).resolve()
    if current.is_file():
        current = current.parent

    for candidate in (current, *current.parents):
        if any((candidate / marker).exists() for marker in PROJECT_ROOT_MARKERS):
            return candidate

    return Path.cwd().resolve()


def load_identity_config(config_path: str | Path | None = None) -> dict[str, str]:
    if config_path:
        candidate = Path(config_path).expanduser()
        if not candidate.is_absolute():
            candidate = find_project_root() / candidate
        if candidate.is_dir():
            candidate = candidate / IDENTITY_CONFIG_PATH
        config_path = candidate
    else:
        config_path = find_project_root() / IDENTITY_CONFIG_PATH
    if not config_path.exists():
        return {}

    with config_path.open("rb") as file:
        data = tomllib.load(file)

    commit_config = data.get("commit", {})
    return {
        "agent": str(commit_config.get("agent", "")).strip(),
        "author_name": str(commit_config.get("author_name", "")).strip(),
        "author_email": str(commit_config.get("author_email", "")).strip(),
    }


def run_git(args: list[str], *, capture: bool = True) -> subprocess.CompletedProcess[str]:
    return subprocess.run(
        ["git", *args],
        check=True,
        text=True,
        stdout=subprocess.PIPE if capture else None,
        stderr=subprocess.PIPE if capture else None,
    )


def ensure_git_repo() -> None:
    try:
        run_git(["rev-parse", "--show-toplevel"])
    except subprocess.CalledProcessError as exc:
        raise AtomicCommitError("Not inside a git repository. Run git init first.") from exc


def ensure_files_exist(files: list[str]) -> None:
    missing = [file for file in files if not Path(file).exists()]
    if missing:
        raise AtomicCommitError(f"Cannot stage missing files: {', '.join(missing)}")


def print_git_output(label: str, git_args: list[str], empty: str = "<none>") -> str:
    output = run_git(git_args).stdout
    print(f"\n--- {label} ---")
    print(output if output.strip() else empty)
    return output


def print_commit_summary(output: str) -> None:
    lines = [line for line in output.splitlines() if line.strip()]
    if not lines:
        return
    print(lines[0])
    if len(lines) > 1:
        print(lines[1])


def create_atomic_commit(
    files: list[str],
    commit_type: str,
    summary: str,
    why: str,
    changes: str,
    notes: str = "None",
    agent: str | None = None,
    author_name: str | None = None,
    author_email: str | None = None,
    identity_config: str | Path | None = None,
    show_stat: bool = False,
    show_diff: bool = False,
    dry_run: bool = False,
) -> str | None:
    if not files:
        raise AtomicCommitError("At least one file must be specified. Refusing to use git add .")

    config = load_identity_config(identity_config)
    agent = agent or config.get("agent") or "codex"
    author_name = author_name or config.get("author_name") or None
    author_email = author_email or config.get("author_email") or None

    ensure_git_repo()
    ensure_files_exist(files)

    print("\n--- Requested files ---")
    print("\n".join(files))
    run_git(["add", "--", *files])
    staged_names = print_git_output("Staged files", ["diff", "--staged", "--name-only"])
    if not staged_names.strip():
        raise AtomicCommitError("No staged diff to commit.")
    if show_stat:
        print_git_output("Staged stat", ["diff", "--staged", "--stat"])
    if show_diff:
        print_git_output("Staged diff", ["diff", "--staged"], empty="<no diff>")

    try:
        message = build_commit_message(commit_type, summary, why, changes, notes, agent)
    except CommitMessageError as exc:
        raise AtomicCommitError(str(exc)) from exc

    print("\n--- Commit identity ---")
    print(f"Agent: {agent}")
    print(f"Author: {author_name or '<git default>'} <{author_email or 'git default'}>")
    print("\n--- Commit message ---")
    print(message, end="")

    if dry_run:
        return None

    with tempfile.NamedTemporaryFile("w", encoding="utf-8", delete=False) as message_file:
        message_file.write(message)
        message_path = message_file.name

    commit_cmd = []
    if author_name:
        commit_cmd.extend(["-c", f"user.name={author_name}"])
    if author_email:
        commit_cmd.extend(["-c", f"user.email={author_email}"])
    commit_cmd.extend(["commit", "-F", message_path])

    commit_output = run_git(commit_cmd).stdout
    print_commit_summary(commit_output)
    return run_git(["rev-parse", "--short", "HEAD"]).stdout.strip()


def main() -> int:
    parser = argparse.ArgumentParser(description="Create an atomic commit from explicit files.")
    parser.add_argument("--file", action="append", dest="files", required=True, help="File to stage. Repeat as needed.")
    parser.add_argument("--type", required=True, dest="commit_type")
    parser.add_argument("--summary", required=True)
    parser.add_argument("--why", required=True)
    parser.add_argument("--changes", required=True)
    parser.add_argument("--notes", default="None")
    parser.add_argument("--agent", help="Agent trailer value. Defaults to .codex/agent.identity.toml or codex.")
    parser.add_argument("--author-name", help="Git author name. Defaults to .codex/agent.identity.toml when present.")
    parser.add_argument("--author-email", help="Git author email. Defaults to .codex/agent.identity.toml when present.")
    parser.add_argument("--identity-config", help="Path to identity config, or a project root containing .codex/agent.identity.toml.")
    parser.add_argument("--show-stat", action="store_true", help="Print staged diff stat before committing.")
    parser.add_argument("--show-diff", action="store_true", help="Print full staged diff before committing.")
    parser.add_argument("--dry-run", action="store_true")
    args = parser.parse_args()

    try:
        commit_hash = create_atomic_commit(
            files=args.files,
            commit_type=args.commit_type,
            summary=args.summary,
            why=args.why,
            changes=args.changes,
            notes=args.notes,
            agent=args.agent,
            author_name=args.author_name,
            author_email=args.author_email,
            identity_config=args.identity_config,
            show_stat=args.show_stat,
            show_diff=args.show_diff,
            dry_run=args.dry_run,
        )
    except (AtomicCommitError, subprocess.CalledProcessError) as exc:
        print(f"Error: {exc}", file=sys.stderr)
        return 1

    if commit_hash:
        print(f"Committed {commit_hash}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
