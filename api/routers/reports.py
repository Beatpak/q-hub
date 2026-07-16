import datetime
from collections import defaultdict

from fastapi import APIRouter, Depends, Query
from sqlalchemy import func, select
from sqlalchemy.orm import Session

from db import get_db
from models import CoverageSnapshot, Run, RunResult, TestCase
from services.coverage import aggregate_current, compute_and_save_snapshot

router = APIRouter(prefix="/reports", tags=["reports"])

_BASELINE_DAYS = {"day": 1, "week": 7, "month": 30, "year": 365}


@router.get("/run-trend")
def run_trend(
    from_: datetime.date | None = Query(None, alias="from"),
    to: datetime.date | None = Query(None),
    db: Session = Depends(get_db),
):
    to = to or datetime.date.today()
    from_ = from_ or (to - datetime.timedelta(days=30))

    runs = db.execute(
        select(Run).where(
            Run.trigger_type == "scheduled",
            func.date(Run.created_at) >= from_,
            func.date(Run.created_at) <= to,
        )
    ).scalars().all()

    daily: dict[str, dict[str, int]] = defaultdict(lambda: {"pass": 0, "fail": 0})
    for r in runs:
        day = r.created_at.date().isoformat()
        if r.status == "passed":
            daily[day]["pass"] += 1
        elif r.status in ("failed", "error"):
            daily[day]["fail"] += 1

    series = [{"date": d, "pass": v["pass"], "fail": v["fail"]} for d, v in sorted(daily.items())]

    top_failures = db.execute(
        select(TestCase.id, TestCase.title, func.count(RunResult.id).label("fail_count"))
        .join(RunResult, RunResult.test_case_id == TestCase.id)
        .join(Run, RunResult.run_id == Run.id)
        .where(Run.trigger_type == "scheduled", RunResult.status == "fail")
        .group_by(TestCase.id, TestCase.title)
        .order_by(func.count(RunResult.id).desc())
        .limit(5)
    ).all()

    return {
        "series": series,
        "top_failures": [{"test_case_id": str(i), "title": t, "fail_count": c} for i, t, c in top_failures],
    }


def _coverage_pct(automated: int, total: int) -> float | None:
    return round(automated / total * 100, 1) if total > 0 else None


@router.get("/coverage/current")
def coverage_current(db: Session = Depends(get_db)):
    aggregates = aggregate_current(db)
    return [
        {
            "depth1": a["depth1"],
            "total_tc": a["total"],
            "automated_tc": a["automated"],
            "passed_tc": a["passed"],
            "failed_tc": a["failed"],
            "coverage_pct": _coverage_pct(a["automated"], a["total"]),
        }
        for a in aggregates
    ]


@router.get("/coverage/compare")
def coverage_compare(baseline: str = Query("week"), db: Session = Depends(get_db)):
    if baseline not in _BASELINE_DAYS:
        baseline = "week"
    baseline_date = datetime.date.today() - datetime.timedelta(days=_BASELINE_DAYS[baseline])

    current = {a["depth1"]: a for a in aggregate_current(db)}
    baseline_rows = db.execute(
        select(CoverageSnapshot).where(CoverageSnapshot.snapshot_date == baseline_date)
    ).scalars().all()
    baseline_by_depth1 = {s.depth1: s for s in baseline_rows}

    depth1_names = sorted(set(current.keys()) | set(baseline_by_depth1.keys()))
    items = []
    for depth1 in depth1_names:
        cur = current.get(depth1, {"total": 0, "automated": 0})
        cur_pct = _coverage_pct(cur["automated"], cur["total"])
        base = baseline_by_depth1.get(depth1)
        base_pct = _coverage_pct(base.automated_tc, base.total_tc) if base else None
        delta = round(cur_pct - base_pct, 1) if cur_pct is not None and base_pct is not None else None

        items.append(
            {
                "depth1": depth1,
                "current_total": cur["total"],
                "current_automated": cur["automated"],
                "current_coverage_pct": cur_pct,
                "baseline_coverage_pct": base_pct,
                "delta_pct": delta,
            }
        )

    return {"baseline": baseline, "baseline_date": baseline_date.isoformat(), "items": items}


@router.post("/coverage/snapshot")
def create_coverage_snapshot(date: datetime.date | None = None, db: Session = Depends(get_db)):
    """운영/테스트용 수동 스냅샷 생성. 정기 배치는 스케줄러가 매일 자정 자동 호출한다."""
    snapshots = compute_and_save_snapshot(db, date)
    return {"snapshot_date": (date or datetime.date.today()).isoformat(), "count": len(snapshots)}
