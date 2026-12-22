import argparse
from pathlib import Path

from archaeologist.git_reader import count_file_edits, get_recent_commits
from archaeologist.storage.db import DEFAULT_DB_PATH, init_db, save_commits, save_file_edits


def build_parser() -> argparse.ArgumentParser:
    """Define CLI arguments for indexing a local Git repository into SQLite."""
    parser = argparse.ArgumentParser(
        prog="python -m archaeologist.scan",
        description="Scan a local Git repository and save commit history and file edit counts to SQLite.",
    )
    parser.add_argument(
        "repo_path",
        nargs="?",
        default=".",
        help="Path to the local Git repository (default: current directory).",
    )
    parser.add_argument(
        "--commits",
        type=int,
        default=20,
        help="Number of recent commits to store in SQLite (default: 20).",
    )
    parser.add_argument(
        "--max-commits",
        type=int,
        default=200,
        help="Maximum commits scanned when counting file edits (default: 200).",
    )
    parser.add_argument(
        "--top",
        type=int,
        default=25,
        help="Maximum number of top-edited files to store (default: 25).",
    )
    parser.add_argument(
        "--db-path",
        type=Path,
        default=DEFAULT_DB_PATH,
        help=f"SQLite database path (default: {DEFAULT_DB_PATH}).",
    )
    return parser


def main(argv: list[str] | None = None) -> int:
    """Run the Git ingestion pass and persist results idempotently."""
    args = build_parser().parse_args(argv)
    repo_root = Path(args.repo_path).resolve()

    commits = get_recent_commits(str(repo_root), args.commits)
    file_edits = count_file_edits(str(repo_root), args.max_commits, args.top)

    conn = init_db(args.db_path)
    try:
        save_commits(conn, str(repo_root), commits)
        save_file_edits(conn, str(repo_root), file_edits)
    finally:
        conn.close()

    print(
        f"Indexed {repo_root} -> {args.db_path} "
        f"({len(commits)} commits, {len(file_edits)} file edit rows)"
    )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())