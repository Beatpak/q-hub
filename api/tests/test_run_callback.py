import asyncio
import uuid
from types import SimpleNamespace
from unittest.mock import MagicMock

import pytest
from fastapi import HTTPException

from routers import runs


def test_callback_rejects_wrong_secret(monkeypatch):
    monkeypatch.setattr(runs.settings, "callback_token", "correct-secret")
    with pytest.raises(HTTPException) as exc:
        asyncio.run(
            runs.run_callback(
                run_id=uuid.uuid4(),
                summary="{}",
                screenshots=[],
                callback_header="wrong-secret",
                db=MagicMock(),
            )
        )
    assert exc.value.status_code == 401


def test_callback_accepts_secret_without_screenshots(monkeypatch):
    monkeypatch.setattr(runs.settings, "callback_token", "correct-secret")
    run = SimpleNamespace(
        status="running",
        finished_at=None,
        started_at=None,
        created_at=None,
    )
    db = MagicMock()
    db.get.return_value = run
    result = asyncio.run(
        runs.run_callback(
            run_id=uuid.uuid4(),
            summary='{"status":"passed","results":[]}',
            screenshots=[],
            callback_header="correct-secret",
            db=db,
        )
    )
    assert result == {"ok": True}
    assert run.status == "passed"
    db.commit.assert_called_once()
