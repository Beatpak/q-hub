"""PostgreSQL-backed TC generation job state.

One running job is allowed per authenticated requester. Finished state survives
API restarts; interrupted running jobs are marked failed during startup.
"""
import datetime
import uuid

from sqlalchemy import select, update
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from models import TcGenerationJob


class JobConflictError(RuntimeError):
    pass


def start_job(db: Session, requester_user_id: uuid.UUID, feature_name: str) -> TcGenerationJob:
    existing = db.execute(
        select(TcGenerationJob).where(
            TcGenerationJob.requester_user_id == requester_user_id,
            TcGenerationJob.status == "running",
        )
    ).scalar_one_or_none()
    if existing:
        raise JobConflictError(
            f"이미 진행 중인 TC 생성 요청이 있습니다 ('{existing.feature_name}'). 완료된 후 다시 시도해주세요."
        )
    job = TcGenerationJob(requester_user_id=requester_user_id, feature_name=feature_name)
    db.add(job)
    try:
        db.commit()
    except IntegrityError as exc:
        db.rollback()
        raise JobConflictError("이미 진행 중인 TC 생성 요청이 있습니다. 완료된 후 다시 시도해주세요.") from exc
    db.refresh(job)
    return job


def get_job(db: Session, job_id: str | uuid.UUID) -> TcGenerationJob | None:
    try:
        parsed_id = job_id if isinstance(job_id, uuid.UUID) else uuid.UUID(job_id)
    except ValueError:
        return None
    return db.get(TcGenerationJob, parsed_id)


def finish_job(db: Session, job_id: str | uuid.UUID, *, set_id: str | uuid.UUID, test_case_count: int) -> None:
    job = get_job(db, job_id)
    if job is None:
        return
    job.status = "done"
    job.set_id = set_id if isinstance(set_id, uuid.UUID) else uuid.UUID(set_id)
    job.test_case_count = test_case_count
    job.updated_at = datetime.datetime.now(datetime.UTC)
    db.commit()


def fail_job(db: Session, job_id: str | uuid.UUID, error: str) -> None:
    job = get_job(db, job_id)
    if job is None:
        return
    job.status = "failed"
    job.error = error
    job.updated_at = datetime.datetime.now(datetime.UTC)
    db.commit()


def fail_interrupted_jobs(db: Session) -> int:
    result = db.execute(
        update(TcGenerationJob)
        .where(TcGenerationJob.status == "running")
        .values(
            status="failed",
            error="API 서버 재시작으로 TC 생성 작업이 중단되었습니다. 다시 요청해주세요.",
            updated_at=datetime.datetime.now(datetime.UTC),
        )
    )
    db.commit()
    return result.rowcount or 0
