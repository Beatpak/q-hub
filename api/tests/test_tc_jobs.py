import uuid
from types import SimpleNamespace
from unittest.mock import MagicMock

import pytest

from services import tc_jobs
from services.tc_jobs import JobConflictError


def _db_with_existing(existing=None):
    db = MagicMock()
    db.execute.return_value.scalar_one_or_none.return_value = existing
    return db


def test_same_requester_blocked_while_running():
    db = _db_with_existing(SimpleNamespace(feature_name="로그인"))
    with pytest.raises(JobConflictError, match="로그인"):
        tc_jobs.start_job(db, uuid.uuid4(), "회원가입")


def test_job_is_persisted_for_requester():
    requester = uuid.uuid4()
    db = _db_with_existing()
    job = tc_jobs.start_job(db, requester, "로그인")
    assert job.requester_user_id == requester
    assert job.feature_name == "로그인"
    db.add.assert_called_once_with(job)
    db.commit.assert_called_once()


def test_finish_job_persists_result(monkeypatch):
    db = MagicMock()
    job = SimpleNamespace(status="running", set_id=None, test_case_count=None, updated_at=None)
    monkeypatch.setattr(tc_jobs, "get_job", lambda _db, _job_id: job)
    set_id = uuid.uuid4()
    tc_jobs.finish_job(db, uuid.uuid4(), set_id=set_id, test_case_count=10)
    assert job.status == "done"
    assert job.set_id == set_id
    assert job.test_case_count == 10
    db.commit.assert_called_once()


def test_fail_job_persists_error(monkeypatch):
    db = MagicMock()
    job = SimpleNamespace(status="running", error=None, updated_at=None)
    monkeypatch.setattr(tc_jobs, "get_job", lambda _db, _job_id: job)
    tc_jobs.fail_job(db, uuid.uuid4(), "오류")
    assert job.status == "failed"
    assert job.error == "오류"
    db.commit.assert_called_once()
