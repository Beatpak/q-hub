import datetime
from collections import defaultdict

from fastapi import APIRouter, Depends
from sqlalchemy import func, select
from sqlalchemy.orm import Session

from db import get_db
from models import Run, RunResult, Schedule, TestCase, TestCaseSet
from services.coverage import aggregate_current
from services.scheduler import job_id_for, scheduler
from services.artifact_store import ArtifactStore, ArtifactStoreError

router = APIRouter(prefix="/dashboard", tags=["dashboard"])


@router.get("/summary")
def dashboard_summary(db: Session = Depends(get_db)):
    # 1) 세트/커버리지 요약
    set_count = db.execute(select(func.count(TestCaseSet.id))).scalar_one()
    coverage_items = aggregate_current(db)
    total_tc = sum(i["total"] for i in coverage_items)
    automated_tc = sum(i["automated"] for i in coverage_items)
    overall_pct = round(automated_tc / total_tc * 100, 1) if total_tc > 0 else None

    week_ago = datetime.date.today() - datetime.timedelta(days=7)
    from models import CoverageSnapshot

    week_snapshots = db.execute(
        select(CoverageSnapshot).where(CoverageSnapshot.snapshot_date == week_ago)
    ).scalars().all()
    week_total = sum(s.total_tc for s in week_snapshots)
    week_automated = sum(s.automated_tc for s in week_snapshots)
    week_pct = round(week_automated / week_total * 100, 1) if week_total > 0 else None
    delta_week_pct = round(overall_pct - week_pct, 1) if overall_pct is not None and week_pct is not None else None

    # 2) 오늘 실행 요약
    today_runs = db.execute(select(Run).where(func.date(Run.created_at) == datetime.date.today())).scalars().all()
    today_status_counts: dict[str, int] = defaultdict(int)
    for r in today_runs:
        today_status_counts[r.status] += 1

    # 3) 최근 실패 TC (스크린샷 포함)
    fail_rows = db.execute(
        select(RunResult, TestCase, Run)
        .join(TestCase, RunResult.test_case_id == TestCase.id)
        .join(Run, RunResult.run_id == Run.id)
        .where(RunResult.status == "fail")
        .order_by(Run.created_at.desc())
        .limit(5)
    ).all()
    recent_failures = []
    for result, tc, run in fail_rows:
        screenshot_url = None
        if result.screenshot_path:
            try:
                screenshot_url = ArtifactStore.from_settings().create_signed_url(result.screenshot_path)
            except ArtifactStoreError:
                pass
        recent_failures.append({
            "run_id": str(run.id),
            "test_case_id": str(tc.id),
            "test_case_title": tc.title,
            "screenshot_url": screenshot_url,
            "created_at": run.created_at.isoformat(),
        })

    # 4) 스케줄 상태
    schedules = db.execute(select(Schedule)).scalars().all()
    schedule_items = []
    for s in schedules:
        job = scheduler.get_job(job_id_for(s.id)) if s.enabled else None
        schedule_items.append(
            {
                "id": str(s.id),
                "name": s.name,
                "cron": s.cron,
                "enabled": s.enabled,
                "next_run_time": job.next_run_time.isoformat() if job and job.next_run_time else None,
            }
        )

    # 5) 최근 14일 추이(미니 차트용)
    from_date = datetime.date.today() - datetime.timedelta(days=14)
    trend_runs = db.execute(
        select(Run).where(Run.trigger_type == "scheduled", func.date(Run.created_at) >= from_date)
    ).scalars().all()
    daily: dict[str, dict[str, int]] = defaultdict(lambda: {"pass": 0, "fail": 0})
    for r in trend_runs:
        day = r.created_at.date().isoformat()
        if r.status == "passed":
            daily[day]["pass"] += 1
        elif r.status in ("failed", "error"):
            daily[day]["fail"] += 1
    trend_series = [{"date": d, **v} for d, v in sorted(daily.items())]

    return {
        "sets": {
            "count": set_count,
            "total_tc": total_tc,
            "automated_tc": automated_tc,
            "automation_rate_pct": overall_pct,
        },
        "coverage": {"overall_pct": overall_pct, "delta_week_pct": delta_week_pct},
        "today_runs": {
            "total": len(today_runs),
            "passed": today_status_counts.get("passed", 0),
            "failed": today_status_counts.get("failed", 0),
            "error": today_status_counts.get("error", 0),
            "queued": today_status_counts.get("queued", 0),
            "running": today_status_counts.get("running", 0),
        },
        "recent_failures": recent_failures,
        "schedules": schedule_items,
        "trend_series": trend_series,
    }
