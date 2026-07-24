"""로컬 실행자: Jenkins 없이 API 컨테이너 안에서 playwright-pytest를 직접 실행한다.

트리거 흐름: trigger_run(executor=local) → submit_run → 워커 스레드가
ready 스크립트를 임시 디렉터리에 소재화 → pytest subprocess 실행 →
JUnit 파싱 → 스크린샷 업로드 → result_ingest.ingest_summary로 결과 저장.
"""
import datetime
import logging
import os
import shutil
import subprocess
import sys
import tempfile
import uuid
from concurrent.futures import ThreadPoolExecutor

from sqlalchemy import select

from config import settings
from db import SessionLocal
from models import AutomationScript, Run, TestCase
from services.artifact_store import ArtifactStore, ArtifactStoreError
from services.junit_parser import parse_junit
from services.result_ingest import ingest_summary

logger = logging.getLogger(__name__)

_pool = ThreadPoolExecutor(max_workers=1, thread_name_prefix="local-run")

# 실패 스크린샷 훅 (automation/playwright/conftest.py 각색: workdir/screenshots에 저장)
_CONFTEST = '''\
import os
import re

import pytest

SCREENSHOT_DIR = os.path.join(os.path.dirname(__file__), "..", "screenshots")


@pytest.hookimpl(hookwrapper=True)
def pytest_runtest_makereport(item, call):
    outcome = yield
    report = outcome.get_result()
    if report.when == "call" and report.failed:
        page = item.funcargs.get("page")
        if page is not None:
            os.makedirs(SCREENSHOT_DIR, exist_ok=True)
            match = re.search(r"(tc_\\d+)", item.name)
            slug = match.group(1) if match else item.name
            path = os.path.join(SCREENSHOT_DIR, f"{slug}.png")
            try:
                page.screenshot(path=path)
            except Exception:
                pass
'''


def submit_run(run_id: uuid.UUID) -> None:
    """커밋된 run을 백그라운드 스레드에서 실행하도록 큐에 넣는다."""
    _pool.submit(_execute, run_id)


def shutdown() -> None:
    _pool.shutdown(wait=False, cancel_futures=True)


def sweep_orphaned_runs() -> None:
    """재시작으로 고아가 된 running/queued 로컬 실행을 error 처리한다."""
    db = SessionLocal()
    try:
        orphans = db.execute(
            select(Run).where(Run.status.in_(["running"]))
        ).scalars().all()
        for run in orphans:
            if run.config and run.config.executor == "local":
                run.status = "error"
                run.error_message = "API 재시작으로 실행이 중단되었습니다. 다시 실행해주세요."
                run.finished_at = datetime.datetime.now(datetime.UTC)
        db.commit()
    except Exception:
        logger.exception("고아 실행 정리 중 오류")
    finally:
        db.close()


def _fail(db, run: Run, message: str) -> None:
    run.status = "error"
    run.error_message = message[:2000]
    run.finished_at = datetime.datetime.now(datetime.UTC)
    db.commit()


def _materialize_scripts(db, run: Run, workdir: str) -> dict[int, dict]:
    """scope에 해당하는 ready 스크립트를 workdir/tests에 기록하고 no→test_case_id 매핑을 반환."""
    scope = run.scope or {}
    set_ids = [uuid.UUID(s) for s in scope.get("set_ids", [])]
    tc_ids = {uuid.UUID(s) for s in scope.get("test_case_ids", [])}

    query = (
        select(AutomationScript, TestCase)
        .join(TestCase, AutomationScript.test_case_id == TestCase.id)
        .where(
            AutomationScript.framework == run.config.framework,
            AutomationScript.status == "ready",
        )
    )
    if set_ids:
        query = query.where(TestCase.set_id.in_(set_ids))
    rows = db.execute(query).all()

    if tc_ids:
        rows = [(s, tc) for s, tc in rows if tc.id in tc_ids]

    tests_dir = os.path.join(workdir, "tests")
    os.makedirs(tests_dir, exist_ok=True)

    manifest_by_no: dict[int, dict] = {}
    for script, tc in rows:
        with open(os.path.join(tests_dir, f"test_tc_{tc.no:03d}.py"), "w") as f:
            f.write(script.code)
        manifest_by_no[tc.no] = {"test_case_id": str(tc.id)}

    return manifest_by_no


def _upload_screenshots(run_id: uuid.UUID, screenshots_dir: str) -> dict[str, str]:
    """실패 스크린샷을 Supabase Storage에 업로드. 실패해도 실행 자체는 계속한다."""
    saved: dict[str, str] = {}
    if not os.path.isdir(screenshots_dir):
        return saved
    try:
        store = ArtifactStore.from_settings()
    except ArtifactStoreError:
        logger.warning("스토리지 미설정으로 스크린샷 업로드를 건너뜁니다.")
        return saved
    for name in os.listdir(screenshots_dir):
        if not name.endswith(".png"):
            continue
        try:
            with open(os.path.join(screenshots_dir, name), "rb") as f:
                content = f.read()
            object_path = f"runs/{run_id}/{name}"
            store.upload(object_path, content, "image/png")
            saved[name] = object_path
        except (ArtifactStoreError, OSError):
            logger.warning("스크린샷 업로드 실패: %s", name)
    return saved


def _execute(run_id: uuid.UUID) -> None:
    db = SessionLocal()
    workdir: str | None = None
    try:
        run = db.get(Run, run_id)
        if run is None:
            return

        run.status = "running"
        run.started_at = datetime.datetime.now(datetime.UTC)
        db.commit()

        workdir = tempfile.mkdtemp(prefix="qhub-run-")
        manifest_by_no = _materialize_scripts(db, run, workdir)
        if not manifest_by_no:
            _fail(db, run, "실행할 ready 상태 스크립트가 없습니다. Scripts 페이지에서 스크립트를 ready로 전환해주세요.")
            return

        with open(os.path.join(workdir, "tests", "conftest.py"), "w") as f:
            f.write(_CONFTEST)

        junit_path = os.path.join(workdir, "report.xml")
        env = {**os.environ, **(run.config.env_vars or {})}
        try:
            proc = subprocess.run(
                [
                    sys.executable, "-m", "pytest", "tests",
                    "--base-url", run.config.base_url,
                    "--browser", "chromium",
                    "--junitxml", junit_path,
                    "-p", "no:cacheprovider",
                ],
                cwd=workdir,
                env=env,
                capture_output=True,
                text=True,
                timeout=settings.local_run_timeout_sec,
            )
        except subprocess.TimeoutExpired:
            _fail(db, run, f"실행이 제한 시간({settings.local_run_timeout_sec}초)을 초과했습니다.")
            return

        if not os.path.exists(junit_path):
            tail = (proc.stderr or proc.stdout or "")[-1500:]
            _fail(db, run, f"pytest 실행 실패 (exit {proc.returncode}):\n{tail}")
            return

        screenshots_dir = os.path.join(workdir, "screenshots")
        summary = parse_junit(junit_path, manifest_by_no, screenshots_dir)
        saved_screenshots = _upload_screenshots(run.id, screenshots_dir)
        ingest_summary(db, run, summary, saved_screenshots)
        db.commit()
    except Exception as exc:  # noqa: BLE001 — 워커 스레드에서 예외가 유실되지 않도록 전부 기록
        logger.exception("로컬 실행 중 오류 (run=%s)", run_id)
        try:
            run = db.get(Run, run_id)
            if run is not None and run.status in ("queued", "running"):
                _fail(db, run, f"로컬 실행 중 오류: {exc}")
        except Exception:
            logger.exception("실행 오류 상태 기록 실패 (run=%s)", run_id)
    finally:
        if workdir:
            shutil.rmtree(workdir, ignore_errors=True)
        db.close()
