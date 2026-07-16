"""depth1(기능) 단위 자동화 커버리지를 계산하고 일 단위 스냅샷으로 저장한다.
커버리지 = automated_tc / total_tc. passed_tc/failed_tc는 TC별 가장 최근 실행 결과 기준.
"""
import datetime
from collections import defaultdict

from sqlalchemy import delete, select
from sqlalchemy.orm import Session

from models import CoverageSnapshot, Run, RunResult, TestCase


def _latest_status_by_test_case(db: Session) -> dict[str, str]:
    rows = db.execute(
        select(RunResult.test_case_id, RunResult.status)
        .join(Run, RunResult.run_id == Run.id)
        .order_by(Run.created_at.asc())
    ).all()
    latest: dict[str, str] = {}
    for tc_id, status in rows:
        latest[str(tc_id)] = status
    return latest


def aggregate_current(db: Session) -> list[dict]:
    tcs = db.execute(select(TestCase)).scalars().all()
    latest_status = _latest_status_by_test_case(db)

    by_depth1: dict[str, dict[str, int]] = defaultdict(lambda: {"total": 0, "automated": 0, "passed": 0, "failed": 0})
    for tc in tcs:
        if not tc.depth1:
            continue
        agg = by_depth1[tc.depth1]
        agg["total"] += 1
        if tc.is_automated:
            agg["automated"] += 1
        status = latest_status.get(str(tc.id))
        if status == "pass":
            agg["passed"] += 1
        elif status == "fail":
            agg["failed"] += 1

    return [{"depth1": depth1, **agg} for depth1, agg in sorted(by_depth1.items())]


def compute_and_save_snapshot(db: Session, snapshot_date: datetime.date | None = None) -> list[CoverageSnapshot]:
    snapshot_date = snapshot_date or datetime.date.today()
    aggregates = aggregate_current(db)

    db.execute(delete(CoverageSnapshot).where(CoverageSnapshot.snapshot_date == snapshot_date))

    snapshots = []
    for agg in aggregates:
        snap = CoverageSnapshot(
            snapshot_date=snapshot_date,
            depth1=agg["depth1"],
            total_tc=agg["total"],
            automated_tc=agg["automated"],
            passed_tc=agg["passed"],
            failed_tc=agg["failed"],
        )
        db.add(snap)
        snapshots.append(snap)
    db.commit()
    return snapshots
