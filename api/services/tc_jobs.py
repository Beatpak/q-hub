"""TC 생성 백그라운드 잡 관리 (인메모리).

요청자(requester)당 동시에 하나의 생성 잡만 허용한다.
API 재시작 시 잡 상태는 사라진다 (MVP 수준).
"""
import datetime
import threading
import uuid
from dataclasses import dataclass, field


class JobConflictError(RuntimeError):
    pass


@dataclass
class TcJob:
    id: str
    requester: str
    feature_name: str
    status: str = "running"  # running | done | failed
    error: str | None = None
    set_id: str | None = None
    test_case_count: int | None = None
    created_at: datetime.datetime = field(default_factory=datetime.datetime.utcnow)


_jobs: dict[str, TcJob] = {}
_lock = threading.Lock()


def start_job(requester: str, feature_name: str) -> TcJob:
    with _lock:
        for job in _jobs.values():
            if job.requester == requester and job.status == "running":
                raise JobConflictError(
                    f"이미 진행 중인 TC 생성 요청이 있습니다 ('{job.feature_name}'). 완료된 후 다시 시도해주세요."
                )
        job = TcJob(id=str(uuid.uuid4()), requester=requester, feature_name=feature_name)
        _jobs[job.id] = job
        return job


def get_job(job_id: str) -> TcJob | None:
    with _lock:
        return _jobs.get(job_id)


def finish_job(job_id: str, *, set_id: str, test_case_count: int) -> None:
    with _lock:
        job = _jobs[job_id]
        job.status = "done"
        job.set_id = set_id
        job.test_case_count = test_case_count


def fail_job(job_id: str, error: str) -> None:
    with _lock:
        job = _jobs[job_id]
        job.status = "failed"
        job.error = error
