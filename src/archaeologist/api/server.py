from pathlib import Path
from fastapi import FastAPI, HTTPException, Query
from fastapi.responses import FileResponse

from archaeologist.llm.client import DEFAULT_OLLAMA_HOST, DEFAULT_OLLAMA_MODEL, FileSummary, summarize_file_history
from archaeologist.storage.db import DEFAULT_DB_PATH, get_top_file_edits, init_db

UI_INDEX_PATH = Path(__file__).resolve().parent.parent / "ui" / "index.html"

app = FastAPI(title="Codebase Archaeologist")


def _default_repo_path() -> str:
    """Resolve the current repo root so local testing works out of the box."""
    return str(Path(__file__).resolve().parents[3])


@app.get("/")
def serve_ui() -> FileResponse:
    """Return the single-file local HTML interface."""
    return FileResponse(UI_INDEX_PATH)


@app.get("/api/hotspots")
def list_hotspots(
    repo_path: str | None = None,
    limit: int = Query(default=10, ge=1, le=50),
) -> dict:
    """Return top-edited files from SQLite."""
    target_repo = str(Path(repo_path).resolve()) if repo_path else _default_repo_path()
    conn = init_db(DEFAULT_DB_PATH)
    try:
        rows = get_top_file_edits(conn, target_repo, limit=limit)
    finally:
        conn.close()

    return {
        "repo_path": target_repo,
        "hotspots": [{"file_path": path, "edit_count": count} for path, count in rows],
    }


@app.get("/api/explain")
def explain_file(
    file_path: str,
    repo_path: str | None = None,
    model: str = DEFAULT_OLLAMA_MODEL,
    host: str = DEFAULT_OLLAMA_HOST,
) -> FileSummary:
    """Generate a Pydantic-validated summary for one file using Ollama."""
    target_repo = str(Path(repo_path).resolve()) if repo_path else _default_repo_path()
    conn = init_db(DEFAULT_DB_PATH)
    try:
        return summarize_file_history(conn, target_repo, file_path, model=model, host=host)
    except Exception as exc:
        raise HTTPException(status_code=502, detail=f"Ollama summary failed: {exc}") from exc
    finally:
        conn.close()