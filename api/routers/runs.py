import datetime
import json
import secrets
import uuid
from pathlib import PurePath

from fastapi import APIRouter, Depends, File, Form, Header, HTTPException, UploadFile
from sqlalchemy import select
from sqlalchemy.orm import Session

from auth import CurrentUser, get_current_user
from config import settings
from db import get_db
from models import Run, RunConfig, RunResult, TestCase
from schemas.run import CreateRunRequest, RunConfigIn, RunConfigOut, RunOut
from schemas.run_result import RunResultOut
from services.run_trigger import trigger_run
from services.artifact_store import ArtifactStore, ArtifactStoreError

router = APIRouter(prefix="/runs", tags=["runs"])
callback_router = APIRouter(prefix="/runs", tags=["runs"])
run_configs_router = APIRouter(prefix="/run-configs", tags=["run-configs"])


def _run_to_out(run: Run) -> RunOut:
    out = RunOut.model_validate(run)
    out.config_name = run.config.name if run.config else None
    return out


@run_configs_router.get("", response_model=list[RunConfigOut])
def list_run_configs(db: Session = Depends(get_db)):
    return db.execute(select(RunConfig)).scalars().all()


@run_configs_router.post("", response_model=RunConfigOut)
def create_run_config(
    req: RunConfigIn,
    db: Session = Depends(get_db),
    current_user: CurrentUser = Depends(get_current_user),
):
    config = RunConfig(**req.model_dump(), created_by_id=current_user.id)
    db.add(config)
    db.commit()
    db.refresh(config)
    return config


@run_configs_router.put("/{config_id}", response_model=RunConfigOut)
def update_run_config(config_id: uuid.UUID, req: RunConfigIn, db: Session = Depends(get_db)):
    config = db.get(RunConfig, config_id)
    if config is None:
        raise HTTPException(status_code=404, detail="실행 설정을 찾을 수 없습니다.")
    for k, v in req.model_dump().items():
        setattr(config, k, v)
    db.commit()
    db.refresh(config)
    return config


@router.post("", response_model=RunOut)
def create_run(
    req: CreateRunRequest,
    db: Session = Depends(get_db),
    current_user: CurrentUser = Depends(get_current_user),
):
    config = db.get(RunConfig, req.config_id)
    if config is None:
        raise HTTPException(status_code=404, detail="실행 설정을 찾을 수 없습니다.")

    scope_dict = {k: [str(v) for v in vs] for k, vs in req.scope.model_dump().items()}
    run = trigger_run(
        db,
        config,
        scope_dict,
        trigger_type="manual",
        triggered_by=current_user.email,
        created_by_id=current_user.id,
    )
    return _run_to_out(run)


@router.get("", response_model=list[RunOut])
def list_runs(db: Session = Depends(get_db)):
    runs = db.execute(select(Run).order_by(Run.created_at.desc())).scalars().all()
    return [_run_to_out(r) for r in runs]


@router.get("/{run_id}", response_model=RunOut)
def get_run(run_id: uuid.UUID, db: Session = Depends(get_db)):
    run = db.get(Run, run_id)
    if run is None:
        raise HTTPException(status_code=404, detail="실행을 찾을 수 없습니다.")
    return _run_to_out(run)


@callback_router.post("/{run_id}/callback")
async def run_callback(
    run_id: uuid.UUID,
    summary: str = Form(...),
    screenshots: list[UploadFile] = File(default=[]),
    callback_header: str | None = Header(None, alias="X-QHub-Callback-Token"),
    db: Session = Depends(get_db),
):
    """Jenkins Job 마지막 단계에서 결과를 보고하는 콜백. multipart/form-data:
    summary(JSON 문자열) + screenshots(실패 스크린샷 파일들, 파일명은 tc_XXX.png 규칙)."""
    if not settings.callback_token:
        raise HTTPException(status_code=503, detail="Jenkins 콜백 토큰이 설정되지 않았습니다.")
    if not callback_header or not secrets.compare_digest(callback_header, settings.callback_token):
        raise HTTPException(status_code=401, detail="Jenkins 콜백 인증에 실패했습니다.")

    run = db.get(Run, run_id)
    if run is None:
        raise HTTPException(status_code=404, detail="실행을 찾을 수 없습니다.")

    try:
        data = json.loads(summary)
    except json.JSONDecodeError:
        raise HTTPException(status_code=400, detail="summary가 올바른 JSON이 아닙니다.")

    saved_screenshots: dict[str, str] = {}
    store = ArtifactStore.from_settings() if screenshots else None
    for f in screenshots:
        if not f.filename:
            continue
        safe_name = PurePath(f.filename).name
        if safe_name != f.filename or f.content_type not in {"image/png", "image/jpeg"}:
            raise HTTPException(status_code=400, detail="PNG 또는 JPEG 스크린샷만 업로드할 수 있습니다.")
        content = await f.read(10 * 1024 * 1024 + 1)
        if len(content) > 10 * 1024 * 1024:
            raise HTTPException(status_code=413, detail="스크린샷은 파일당 10MB 이하여야 합니다.")
        object_path = f"runs/{run_id}/{safe_name}"
        try:
            assert store is not None
            store.upload(object_path, content, f.content_type)
        except ArtifactStoreError as exc:
            raise HTTPException(status_code=502, detail=str(exc)) from exc
        saved_screenshots[safe_name] = object_path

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
    db.commit()
    return {"ok": True}


@router.get("/{run_id}/results", response_model=list[RunResultOut])
def get_run_results(run_id: uuid.UUID, db: Session = Depends(get_db)):
    run = db.get(Run, run_id)
    if run is None:
        raise HTTPException(status_code=404, detail="실행을 찾을 수 없습니다.")

    rows = db.execute(
        select(RunResult, TestCase)
        .join(TestCase, RunResult.test_case_id == TestCase.id)
        .where(RunResult.run_id == run_id)
        .order_by(TestCase.no)
    ).all()

    out = []
    for result, tc in rows:
        item = RunResultOut.model_validate(result)
        item.test_case_no = tc.no
        item.test_case_title = tc.title
        if result.screenshot_path:
            try:
                item.screenshot_url = ArtifactStore.from_settings().create_signed_url(result.screenshot_path)
            except ArtifactStoreError:
                item.screenshot_url = None
        out.append(item)
    return out
