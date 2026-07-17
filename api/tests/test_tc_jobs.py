import pytest

from services import tc_jobs
from services.tc_jobs import JobConflictError


@pytest.fixture(autouse=True)
def clear_jobs():
    tc_jobs._jobs.clear()
    yield
    tc_jobs._jobs.clear()


def test_same_requester_blocked_while_running():
    tc_jobs.start_job("user-a", "로그인")
    with pytest.raises(JobConflictError):
        tc_jobs.start_job("user-a", "회원가입")


def test_different_requester_allowed():
    tc_jobs.start_job("user-a", "로그인")
    job_b = tc_jobs.start_job("user-b", "회원가입")
    assert job_b.status == "running"


def test_same_requester_allowed_after_finish():
    job = tc_jobs.start_job("user-a", "로그인")
    tc_jobs.finish_job(job.id, set_id="set-1", test_case_count=10)
    next_job = tc_jobs.start_job("user-a", "회원가입")
    assert next_job.status == "running"

    done = tc_jobs.get_job(job.id)
    assert done.status == "done"
    assert done.set_id == "set-1"
    assert done.test_case_count == 10


def test_same_requester_allowed_after_failure():
    job = tc_jobs.start_job("user-a", "로그인")
    tc_jobs.fail_job(job.id, "오류")
    assert tc_jobs.start_job("user-a", "로그인").status == "running"
