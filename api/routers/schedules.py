import uuid

from apscheduler.triggers.cron import CronTrigger
from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy import select
from sqlalchemy.orm import Session

from auth import CurrentUser, get_current_user
from db import get_db
from models import RunConfig, Schedule
from schemas.schedule import ScheduleIn, ScheduleOut
from services.scheduler import sync_schedule, unregister_schedule

router = APIRouter(prefix="/schedules", tags=["schedules"])


def _validate_cron(cron: str) -> None:
    try:
        CronTrigger.from_crontab(cron)
    except ValueError:
        raise HTTPException(status_code=400, detail=f"잘못된 cron 표현식입니다: {cron}")


def _to_out(schedule: Schedule) -> ScheduleOut:
    out = ScheduleOut.model_validate(schedule)
    out.config_name = schedule.config.name if schedule.config else None
    return out


@router.get("", response_model=list[ScheduleOut])
def list_schedules(db: Session = Depends(get_db)):
    schedules = db.execute(select(Schedule)).scalars().all()
    return [_to_out(s) for s in schedules]


@router.post("", response_model=ScheduleOut)
def create_schedule(
    req: ScheduleIn,
    db: Session = Depends(get_db),
    current_user: CurrentUser = Depends(get_current_user),
):
    _validate_cron(req.cron)
    if db.get(RunConfig, req.config_id) is None:
        raise HTTPException(status_code=404, detail="실행 설정을 찾을 수 없습니다.")

    scope_dict = {k: [str(v) for v in vs] for k, vs in req.scope.model_dump().items()}
    schedule = Schedule(
        name=req.name,
        cron=req.cron,
        config_id=req.config_id,
        scope=scope_dict,
        enabled=req.enabled,
        created_by_id=current_user.id,
    )
    db.add(schedule)
    db.commit()
    db.refresh(schedule)
    sync_schedule(schedule)
    return _to_out(schedule)


@router.put("/{schedule_id}", response_model=ScheduleOut)
def update_schedule(schedule_id: uuid.UUID, req: ScheduleIn, db: Session = Depends(get_db)):
    schedule = db.get(Schedule, schedule_id)
    if schedule is None:
        raise HTTPException(status_code=404, detail="스케줄을 찾을 수 없습니다.")
    _validate_cron(req.cron)

    schedule.name = req.name
    schedule.cron = req.cron
    schedule.config_id = req.config_id
    schedule.scope = {k: [str(v) for v in vs] for k, vs in req.scope.model_dump().items()}
    schedule.enabled = req.enabled
    db.commit()
    db.refresh(schedule)
    sync_schedule(schedule)
    return _to_out(schedule)


@router.delete("/{schedule_id}")
def delete_schedule(schedule_id: uuid.UUID, db: Session = Depends(get_db)):
    schedule = db.get(Schedule, schedule_id)
    if schedule is None:
        raise HTTPException(status_code=404, detail="스케줄을 찾을 수 없습니다.")
    unregister_schedule(schedule.id)
    db.delete(schedule)
    db.commit()
    return {"ok": True}
