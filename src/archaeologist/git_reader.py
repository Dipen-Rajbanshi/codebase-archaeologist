from pathlib import Path
from git import InvalidGitRepositoryError, NoSuchPathError, Repo


def get_recent_commits(repo_path: str, limit: int = 5) -> list[dict[str, str]]:
    """Return the most recent commits from a local Git repository."""
    path = Path(repo_path).expanduser().resolve()

    try:
        repo = Repo(path)
    except NoSuchPathError as exc:
        raise ValueError(f"Folder does not exist: {path}") from exc
    except InvalidGitRepositoryError as exc:
        raise ValueError(f"Not a Git repository (no .git folder): {path}") from exc

    commits: list[dict[str, str]] = []
    for commit in repo.iter_commits(max_count=limit):
        subject = commit.message.strip().splitlines()[0] if commit.message.strip() else ""
        commits.append(
            {
                "sha": commit.hexsha[:7],
                "author": commit.author.name or "Unknown",
                "date": commit.committed_datetime.strftime("%Y-%m-%d %H:%M"),
                "message": subject,
            }
        )

    return commits


if __name__ == "__main__":
    import sys

    target = sys.argv[1] if len(sys.argv) > 1 else "."
    for item in get_recent_commits(target, limit=5):
        print(f"{item['sha']} | {item['date']} | {item['author']} | {item['message']}")