from collections import Counter
from pathlib import Path
from git import InvalidGitRepositoryError, NoSuchPathError, Repo


def _open_repo(repo_path: str) -> Repo:
    """Validate and open a local Git repository."""
    path = Path(repo_path).expanduser().resolve()

    try:
        return Repo(path)
    except NoSuchPathError as exc:
        raise ValueError(f"Folder does not exist: {path}") from exc
    except InvalidGitRepositoryError as exc:
        raise ValueError(f"Not a Git repository (no .git folder): {path}") from exc


def get_recent_commits(repo_path: str, limit: int = 5) -> list[dict[str, str]]:
    """Return the most recent commits from a local Git repository."""
    repo = _open_repo(repo_path)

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


def count_file_edits(
    repo_path: str,
    max_commits: int = 200,
    top_n: int = 10,
) -> list[tuple[str, int]]:
    """Count how many commits touch each file path (most-edited first)."""
    repo = _open_repo(repo_path)
    edits: Counter[str] = Counter()

    for commit in repo.iter_commits(max_count=max_commits):
        # Skip merge commits so one big branch merge doesn't double-count files
        if len(commit.parents) > 1:
            continue

        # commit.stats.files is a dict mapping file paths -> change stats for that commit
        for file_path in commit.stats.files:
            edits[file_path] += 1

    return edits.most_common(top_n)


if __name__ == "__main__":
    import sys

    target = sys.argv[1] if len(sys.argv) > 1 else "."

    print("Recent commits:")
    for item in get_recent_commits(target, limit=5):
        print(f"  {item['sha']} | {item['date']} | {item['author']} | {item['message']}")

    print("\nMost edited files:")
    for file_path, count in count_file_edits(target, max_commits=200, top_n=10):
        print(f"  {count:3d} | {file_path}")