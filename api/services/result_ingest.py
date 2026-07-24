"""실행 결과 summary를 Run/RunResult에 반영하는 공용 로직.

Jenkins 콜백(runs.py)과 로컬 실행자(local_executor.py)가 공유한다.
커밋은 호출자가 수행한다.
"""
import datetime
from pathlib import PurePath

from sqlalchemy.orm import Session

from models import Run, RunResult


def ingest_summary(db: Session, run: Run, data: dict, saved_screenshots: dict[str, str]) -> None:
    """summary dict의 결과들을 RunResult로 저장하고 run 상태를 갱신한다.

    saved_screenshots: 스크린샷 파일명(basename) → 스토리지 object path 매핑.
    """
    for r in data.get("results", []):
        raw_path = r.get("screenshot_path")
        screenshot_rel = saved_screenshots.get(PurePath(raw_path).name) if raw_path else None
        db.add(
            RunResult(
                run_id=run.id,
                test_case_id=r["test_case_id"],
                status=r["status"],
                duration_ms=r.get("duration_ms"),
                error_log=r.get("error_log"),
                screenshot_path=screenshot_rel,
            )
        )

    run.status = "passed" if data.get("status") == "passed" else "failed"
    run.finished_at = datetime.datetime.now(datetime.UTC)
    if run.started_at is None:
        run.started_at = run.created_at
