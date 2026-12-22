from pathlib import Path
import pytest

from archaeologist.llm import client as llm_client
from archaeologist.storage.db import init_db, save_file_edits


def test_summarize_file_history_uses_sqlite_cache_on_second_call(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    db_path = tmp_path / "cache_test.db"
    repo_path = str((tmp_path / "repo").resolve())
    file_path = "src/archaeologist/git_reader.py"

    conn = init_db(db_path)
    save_file_edits(conn, repo_path, [(file_path, 4)])

    call_count = 0

    class FakeOllamaClient:
        def __init__(self, host: str) -> None:
            self.host = host

        def chat(self, **kwargs):
            nonlocal call_count
            call_count += 1

            class FakeMessage:
                content = (
                    '{"file_path": "src/archaeologist/git_reader.py", '
                    '"summary": "Reads Git commit history and churn counts.", '
                    '"main_risk": "Moderate churn during early refactoring."}'
                )

            class FakeResponse:
                message = FakeMessage()

            return FakeResponse()

    # Patch the Client symbol imported inside archaeologist.llm.client
    monkeypatch.setattr(llm_client, "Client", FakeOllamaClient)

    first = llm_client.summarize_file_history(conn, repo_path, file_path, model="llama3.2")
    second = llm_client.summarize_file_history(conn, repo_path, file_path, model="llama3.2")

    assert first == second
    assert call_count == 1

    # Changing edit_count should force a cache miss and a second Ollama call
    save_file_edits(conn, repo_path, [(file_path, 5)])
    third = llm_client.summarize_file_history(conn, repo_path, file_path, model="llama3.2")

    assert third.file_path == file_path
    assert call_count == 2
    conn.close()