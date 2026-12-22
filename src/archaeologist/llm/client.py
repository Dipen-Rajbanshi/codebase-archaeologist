import json
import re
import sqlite3
from ollama import Client
from pydantic import BaseModel, Field, ValidationError


DEFAULT_OLLAMA_HOST = "http://localhost:11434"
DEFAULT_OLLAMA_MODEL = "llama3.2"


class FileSummary(BaseModel):
    """Strict shape we expect back from the local LLM."""

    file_path: str
    summary: str = Field(description="1-2 sentence explanation of why this file matters.")
    main_risk: str = Field(description="Short note on churn or maintenance risk.")


def load_file_context(
    conn: sqlite3.Connection,
    repo_path: str,
    file_path: str,
    commit_limit: int = 5,
) -> dict:
    """Read SQLite facts for one file so the prompt stays small and grounded."""
    edit_row = conn.execute(
        """
        SELECT edit_count
        FROM file_edits
        WHERE repo_path = ? AND file_path = ?
        """,
        (repo_path, file_path),
    ).fetchone()
    edit_count = edit_row[0] if edit_row else 0

    commit_rows = conn.execute(
        """
        SELECT sha, authored_at, message
        FROM commits
        WHERE repo_path = ?
        ORDER BY authored_at DESC
        LIMIT ?
        """,
        (repo_path, commit_limit),
    ).fetchall()

    recent_commits = [
        {"sha": sha, "date": authored_at, "message": message}
        for sha, authored_at, message in commit_rows
    ]

    return {
        "file_path": file_path,
        "edit_count": edit_count,
        "recent_commits": recent_commits,
    }


def _extract_json_object(raw_text: str) -> str:
    """Extract a JSON object if a local model adds markdown fences or commentary."""
    cleaned = raw_text.strip()
    fenced = re.search(r"```(?:json)?\s*(\{.*?\})\s*```", cleaned, flags=re.DOTALL)
    if fenced:
        return fenced.group(1)
    start = cleaned.find("{")
    end = cleaned.rfind("}")
    if start != -1 and end != -1 and end > start:
        return cleaned[start : end + 1]
    return cleaned


def summarize_file_history(
    conn: sqlite3.Connection,
    repo_path: str,
    file_path: str,
    model: str = DEFAULT_OLLAMA_MODEL,
    host: str = DEFAULT_OLLAMA_HOST,
) -> FileSummary:
    """Ask local Ollama for a schema-validated summary using SQLite facts."""
    context = load_file_context(conn, repo_path, file_path)
    client = Client(host=host)

    prompt = (
        f"File: {context['file_path']}\n"
        f"Recorded edit count: {context['edit_count']}\n"
        f"Recent repo commits: {context['recent_commits']}\n"
        "Return JSON matching the requested schema with factual notes only."
    )

    response = client.chat(
        model=model,
        messages=[
            {"role": "system", "content": "You are a concise code archaeologist. Output valid JSON only."},
            {"role": "user", "content": prompt},
        ],
        format=FileSummary.model_json_schema(),
        options={"temperature": 0},
    )

    raw_content = response.message.content or ""

    try:
        return FileSummary.model_validate_json(_extract_json_object(raw_content))
    except (ValidationError, json.JSONDecodeError):
        # Fallback keeps your pipeline usable even if a smaller model slips on schema keys
        return FileSummary(
            file_path=file_path,
            summary=raw_content.strip()[:240] or "No summary returned by local model.",
            main_risk=f"Edit count: {context['edit_count']} (unparsed model output).",
        )