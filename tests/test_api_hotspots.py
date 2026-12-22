from pathlib import Path
from fastapi.testclient import TestClient

from archaeologist.api import server
from archaeologist.storage.db import init_db, save_file_edits


def test_hotspots_returns_seeded_rows_in_descending_order(tmp_path: Path, monkeypatch) -> None:
    # 1. Create an isolated SQLite database inside pytest's temporary folder
    db_path = tmp_path / "test_archaeologist.db"
    repo_path = str((tmp_path / "sample-repo").resolve())

    conn = init_db(db_path)
    save_file_edits(
        conn,
        repo_path,
        [
            ("src/low.py", 2),
            ("src/high.py", 12),
            ("src/mid.py", 6),
        ],
    )
    conn.close()

    # 2. Point the API module's DEFAULT_DB_PATH at the temporary database
    monkeypatch.setattr(server, "DEFAULT_DB_PATH", db_path)

    # 3. Call the FastAPI endpoint in-memory (no need to start uvicorn)
    client = TestClient(server.app)
    response = client.get("/api/hotspots", params={"repo_path": repo_path, "limit": 2})

    # 4. Assert status code, shape, ordering, and limit
    assert response.status_code == 200
    body = response.json()
    assert body["repo_path"] == repo_path
    assert body["hotspots"] == [
        {"file_path": "src/high.py", "edit_count": 12},
        {"file_path": "src/mid.py", "edit_count": 6},
    ]


def test_hotspots_rejects_invalid_limit(tmp_path: Path, monkeypatch) -> None:
    db_path = tmp_path / "test_archaeologist.db"
    monkeypatch.setattr(server, "DEFAULT_DB_PATH", db_path)

    client = TestClient(server.app)
    response = client.get("/api/hotspots", params={"limit": 0})

    assert response.status_code == 422