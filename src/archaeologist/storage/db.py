import sqlite3
from pathlib import Path


DEFAULT_DB_PATH = Path("data/archaeologist.db")


def init_db(db_path: Path = DEFAULT_DB_PATH) -> sqlite3.Connection:
    """Create the SQLite database file and tables if they do not exist."""
    db_path.parent.mkdir(parents=True, exist_ok=True)
    conn = sqlite3.connect(db_path)

    with conn:
        conn.execute(
            """
            CREATE TABLE IF NOT EXISTS commits (
                repo_path TEXT NOT NULL,
                sha TEXT NOT NULL,
                author TEXT NOT NULL,
                authored_at TEXT NOT NULL,
                message TEXT NOT NULL,
                PRIMARY KEY (repo_path, sha)
            )
            """
        )
        conn.execute(
            """
            CREATE TABLE IF NOT EXISTS file_edits (
                repo_path TEXT NOT NULL,
                file_path TEXT NOT NULL,
                edit_count INTEGER NOT NULL,
                PRIMARY KEY (repo_path, file_path)
            )
            """
        )

    return conn


def save_commits(
    conn: sqlite3.Connection,
    repo_path: str,
    commits: list[dict[str, str]],
) -> None:
    """Insert or update commit rows idempotently."""
    rows = [
        (
            repo_path,
            item["sha"],
            item["author"],
            item["date"],
            item["message"],
        )
        for item in commits
    ]

    with conn:
        conn.executemany(
            """
            INSERT INTO commits (repo_path, sha, author, authored_at, message)
            VALUES (?, ?, ?, ?, ?)
            ON CONFLICT(repo_path, sha) DO UPDATE SET
                author = excluded.author,
                authored_at = excluded.authored_at,
                message = excluded.message
            """,
            rows,
        )


def save_file_edits(
    conn: sqlite3.Connection,
    repo_path: str,
    file_edits: list[tuple[str, int]],
) -> None:
    """Insert or update file edit counts idempotently."""
    rows = [(repo_path, file_path, count) for file_path, count in file_edits]

    with conn:
        conn.executemany(
            """
            INSERT INTO file_edits (repo_path, file_path, edit_count)
            VALUES (?, ?, ?)
            ON CONFLICT(repo_path, file_path) DO UPDATE SET
                edit_count = excluded.edit_count
            """,
            rows,
        )


def get_top_file_edits(
    conn: sqlite3.Connection,
    repo_path: str,
    limit: int = 10,
) -> list[tuple[str, int]]:
    """Read back the most-edited files for a repo from SQLite."""
    cursor = conn.execute(
        """
        SELECT file_path, edit_count
        FROM file_edits
        WHERE repo_path = ?
        ORDER BY edit_count DESC, file_path ASC
        LIMIT ?
        """,
        (repo_path, limit),
    )
    return cursor.fetchall()