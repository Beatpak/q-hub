"""Jenkins 콜백이 도착하지 않았을 때를 대비한 폴백 폴러.
큐 아이템 -> 빌드 번호 해석, 빌드 완료 여부, testReport를 주기적으로 확인해
콜백이 이미 채운 결과가 없는 경우에만 폴링 결과로 run_results를 채운다.
"""
import datetime
import re

from sqlalchemy import or_, select
from sqlalchemy.orm import Session

from models import Run, RunResult, TestCase
from services.jenkins_client import JenkinsClient, JenkinsClientError

_NO_RE = re.compile(r"tc_(\d+)")


def _resolve_no_to_test_case_id(db: Session, run: Run) -> dict[int, str]:
    set_ids = run.scope.get("set_ids", [])
    tc_ids = run.scope.get("test_case_ids", [])
    conditions = []
    if set_ids:
        conditions.append(TestCase.set_id.in_(set_ids))
    if tc_ids:
        conditions.append(TestCase.id.in_(tc_ids))
    if not conditions:
        return {}
    rows = db.execute(select(TestCase).where(or_(*conditions))).scalars().all()
    return {tc.no: str(tc.id) for tc in rows}


def poll_pending_runs(db: Session) -> None:
    runs = db.execute(select(Run).where(Run.status.in_(["queued", "running"]))).scalars().all()
    for run in runs:
        _poll_one(db, run)


def _poll_one(db: Session, run: Run) -> None:
    try:
        client = JenkinsClient()
    except JenkinsClientError:
        return

    config = run.config
    try:
        if run.jenkins_build_number is None:
            if run.jenkins_queue_id is None:
                return
            item = client.get_queue_item(run.jenkins_queue_id)
            executable = item.get("executable")
            if not executable:
                return
            run.jenkins_build_number = executable.get("number")
            run.status = "running"
            run.started_at = run.started_at or datetime.datetime.utcnow()
            db.commit()

        status = client.get_build_status(config.jenkins_job_name, run.jenkins_build_number)
        if status.get("building"):
            return

        already_has_results = db.execute(select(RunResult.id).where(RunResult.run_id == run.id)).first() is not None
        if not already_has_results:
            report = client.get_test_report(config.jenkins_job_name, run.jenkins_build_number)
            if report:
                no_to_id = _resolve_no_to_test_case_id(db, run)
                for suite in report.get("suites", []):
                    for case in suite.get("cases", []):
                        m = _NO_RE.search(case.get("name", ""))
                        if not m:
                            continue
                        tc_id = no_to_id.get(int(m.group(1)))
                        if not tc_id:
                            continue
                        case_status = (case.get("status") or "").upper()
                        if case_status in ("PASSED", "FIXED"):
                            result_status = "pass"
                        elif case_status == "SKIPPED":
                            result_status = "skip"
                        else:
                            result_status = "fail"
                        db.add(
                            RunResult(
                                run_id=run.id,
                                test_case_id=tc_id,
                                status=result_status,
                                duration_ms=int(float(case.get("duration", 0)) * 1000),
                                error_log=case.get("errorDetails"),
                                screenshot_path=None,
                            )
                        )

        run.status = "passed" if status.get("result") == "SUCCESS" else "failed"
        run.finished_at = datetime.datetime.utcnow()
        db.commit()
    except JenkinsClientError:
        return
    except Exception:
        db.rollback()
