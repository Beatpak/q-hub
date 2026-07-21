"""정기 실행(Schedule)을 cron에 맞춰 트리거하는 백그라운드 스케줄러.
Schedule 생성/수정/삭제 시 sync_schedule/unregister_schedule로 job을 갱신한다.
"""
from apscheduler.schedulers.background import BackgroundScheduler
from apscheduler.triggers.cron import CronTrigger

from config import settings
from db import SessionLocal
from services.run_trigger import trigger_run

scheduler = BackgroundScheduler(timezone=settings.app_timezone)

_COVERAGE_SNAPSHOT_JOB_ID = "daily-coverage-snapshot"


def _run_daily_coverage_snapshot() -> None:
    from services.coverage import compute_and_save_snapshot

    db = SessionLocal()
    try:
        compute_and_save_snapshot(db)
    finally:
        db.close()


def job_id_for(schedule_id) -> str:
    return f"schedule-{schedule_id}"


def _run_scheduled(schedule_id: str) -> None:
    from models import Schedule

    db = SessionLocal()
    try:
        schedule = db.get(Schedule, schedule_id)
        if schedule is None or not schedule.enabled:
            return
        trigger_run(
            db,
            schedule.config,
            schedule.scope,
            trigger_type="scheduled",
            triggered_by=f"schedule:{schedule.name}",
            created_by_id=schedule.created_by_id,
        )
    finally:
        db.close()


def register_schedule(schedule) -> None:
    scheduler.add_job(
        _run_scheduled,
        CronTrigger.from_crontab(schedule.cron, timezone=settings.app_timezone),
        args=[str(schedule.id)],
        id=job_id_for(schedule.id),
        replace_existing=True,
    )


def unregister_schedule(schedule_id) -> None:
    job_id = job_id_for(schedule_id)
    if scheduler.get_job(job_id):
        scheduler.remove_job(job_id)


def sync_schedule(schedule) -> None:
    if schedule.enabled:
        register_schedule(schedule)
    else:
        unregister_schedule(schedule.id)


def load_all_schedules() -> None:
    from models import Schedule

    db = SessionLocal()
    try:
        for s in db.query(Schedule).filter(Schedule.enabled.is_(True)).all():
            register_schedule(s)
    finally:
        db.close()


def start() -> None:
    if not scheduler.running:
        scheduler.start()
    load_all_schedules()
    scheduler.add_job(
        _run_daily_coverage_snapshot,
        CronTrigger.from_crontab("0 0 * * *", timezone=settings.app_timezone),
        id=_COVERAGE_SNAPSHOT_JOB_ID,
        replace_existing=True,
    )
