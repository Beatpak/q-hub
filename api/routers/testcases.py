import csv
import io
import urllib.parse
import uuid

from fastapi import APIRouter, BackgroundTasks, Depends, File, Form, HTTPException, Query, UploadFile
from fastapi.responses import Response
from sqlalchemy import func, select
from sqlalchemy.orm import Session

from auth import CurrentUser, get_current_user
from db import SessionLocal, get_db
from models import TcFolder, TcGenerationJob, TestCase, TestCaseSet
from schemas.testcase import (
    TcFolderIn,
    TcFolderOut,
    TcFolderUpdateIn,
    TcGenerateIn,
    TcGenerateJobOut,
    TestCaseOut,
    TestCaseSetDetailOut,
    TestCaseSetMoveIn,
    TestCaseSetOut,
    TestCaseUpdateIn,
)
from services import tc_jobs
from services.csv_parser import CsvParseError, parse_tc_csv
from services.tc_generator import TcGenerationError, generate_tc_csv
from services.tc_jobs import JobConflictError

router = APIRouter(prefix="/testcases", tags=["testcases"])


def _derive_set_name(filename: str) -> str:
    stem = filename.rsplit(".", 1)[0]
    return stem[:-3] if stem.endswith("_TC") else stem


@router.post("/upload", response_model=TestCaseSetOut)
async def upload_test_case_csv(
    file: UploadFile = File(...),
    name: str | None = Form(None),
    folder_id: uuid.UUID | None = Form(None),
    db: Session = Depends(get_db),
    current_user: CurrentUser = Depends(get_current_user),
):
    if not file.filename or not file.filename.lower().endswith(".csv"):
        raise HTTPException(status_code=400, detail="CSV 파일만 업로드할 수 있습니다.")
    if folder_id is not None and db.get(TcFolder, folder_id) is None:
        raise HTTPException(status_code=404, detail="선택한 폴더를 찾을 수 없습니다.")

    raw = await file.read()
    try:
        parsed = parse_tc_csv(raw)
    except CsvParseError as e:
        raise HTTPException(status_code=422, detail=str(e))

    return _save_parsed_set(
        db,
        name=name or _derive_set_name(file.filename),
        filename=file.filename,
        parsed=parsed,
        uploaded_by=current_user.email,
        created_by_id=current_user.id,
        folder_id=folder_id,
    )


def _save_parsed_set(
    db: Session,
    *,
    name,
    filename,
    parsed,
    uploaded_by,
    created_by_id=None,
    source_figma_url=None,
    folder_id=None,
) -> TestCaseSetOut:
    tc_set = TestCaseSet(
        name=name,
        folder_id=folder_id,
        source_figma_url=source_figma_url or parsed.source_figma_url,
        filename=filename,
        uploaded_by=uploaded_by,
        created_by_id=created_by_id,
    )
    db.add(tc_set)
    db.flush()

    for tc in parsed.test_cases:
        db.add(
            TestCase(
                set_id=tc_set.id,
                no=tc.no,
                title=tc.title,
                depth1=tc.depth1,
                depth2=tc.depth2,
                depth3=tc.depth3,
                precondition=tc.precondition,
                steps=tc.steps,
                expected=tc.expected,
                notes=tc.notes,
            )
        )
    db.commit()
    db.refresh(tc_set)

    return TestCaseSetOut(
        **TestCaseSetOut.model_validate(tc_set).model_dump(exclude={"test_case_count"}),
        test_case_count=len(parsed.test_cases),
    )


def _job_out(job: TcGenerationJob) -> TcGenerateJobOut:
    return TcGenerateJobOut(
        job_id=str(job.id),
        status=job.status,
        feature_name=job.feature_name,
        error=job.error,
        set_id=str(job.set_id) if job.set_id else None,
        test_case_count=job.test_case_count,
    )


def _run_tc_generation(
    job_id: str,
    feature_name: str,
    requirement_text: str,
    figma_url: str | None,
    created_by_id: uuid.UUID,
    created_by_email: str,
    folder_id: uuid.UUID | None,
):
    try:
        generated = generate_tc_csv(feature_name, requirement_text, figma_url)
        try:
            parsed = parse_tc_csv(generated.csv_text.encode("utf-8"))
        except CsvParseError as e:
            raise TcGenerationError(f"생성된 CSV 파싱에 실패했습니다: {e}")

        db = SessionLocal()
        try:
            tc_set = _save_parsed_set(
                db,
                name=feature_name,
                filename=f"{feature_name}_TC.csv",
                parsed=parsed,
                uploaded_by=created_by_email,
                created_by_id=created_by_id,
                source_figma_url=figma_url,
                folder_id=folder_id,
            )
            tc_jobs.finish_job(db, job_id, set_id=str(tc_set.id), test_case_count=tc_set.test_case_count)
        finally:
            db.close()
    except TcGenerationError as e:
        db = SessionLocal()
        try:
            tc_jobs.fail_job(db, job_id, str(e))
        finally:
            db.close()
    except Exception as e:  # noqa: BLE001 - 백그라운드 잡이 조용히 죽지 않도록
        db = SessionLocal()
        try:
            tc_jobs.fail_job(db, job_id, f"TC 생성 중 오류가 발생했습니다: {e}")
        finally:
            db.close()


@router.post("/generate", response_model=TcGenerateJobOut, status_code=202)
def generate_test_cases(
    payload: TcGenerateIn,
    background_tasks: BackgroundTasks,
    db: Session = Depends(get_db),
    current_user: CurrentUser = Depends(get_current_user),
):
    feature_name = payload.feature_name.strip()
    if not feature_name:
        raise HTTPException(status_code=400, detail="기능명을 입력해주세요.")
    if not payload.requirement_text.strip():
        raise HTTPException(status_code=400, detail="요구사항을 입력해주세요.")
    if payload.folder_id is not None and db.get(TcFolder, payload.folder_id) is None:
        raise HTTPException(status_code=404, detail="선택한 폴더를 찾을 수 없습니다.")

    try:
        job = tc_jobs.start_job(db, current_user.id, feature_name)
    except JobConflictError as e:
        raise HTTPException(status_code=409, detail=str(e))

    background_tasks.add_task(
        _run_tc_generation,
        job.id,
        feature_name,
        payload.requirement_text,
        payload.figma_url,
        current_user.id,
        current_user.email,
        payload.folder_id,
    )
    return _job_out(job)


@router.get("/generate/jobs/{job_id}", response_model=TcGenerateJobOut)
def get_generation_job(job_id: str, db: Session = Depends(get_db)):
    job = tc_jobs.get_job(db, job_id)
    if job is None:
        raise HTTPException(status_code=404, detail="생성 작업을 찾을 수 없습니다.")
    return _job_out(job)


def _folder_out(folder: TcFolder, set_count: int) -> TcFolderOut:
    return TcFolderOut(
        **TcFolderOut.model_validate(folder).model_dump(exclude={"set_count"}),
        set_count=set_count,
    )


def _check_duplicate_name(db: Session, name: str, parent_id: uuid.UUID | None, exclude_id: uuid.UUID | None = None):
    stmt = select(TcFolder).where(TcFolder.name == name, TcFolder.parent_id == parent_id)
    if exclude_id:
        stmt = stmt.where(TcFolder.id != exclude_id)
    if db.execute(stmt).scalar_one_or_none():
        raise HTTPException(status_code=409, detail=f"같은 위치에 '{name}' 폴더가 이미 있습니다.")


@router.get("/folders", response_model=list[TcFolderOut])
def list_folders(db: Session = Depends(get_db)):
    rows = db.execute(
        select(TcFolder, func.count(TestCaseSet.id))
        .join(TestCaseSet, TestCaseSet.folder_id == TcFolder.id, isouter=True)
        .group_by(TcFolder.id)
        .order_by(TcFolder.name)
    ).all()
    return [_folder_out(folder, count) for folder, count in rows]


@router.post("/folders", response_model=TcFolderOut, status_code=201)
def create_folder(
    payload: TcFolderIn,
    db: Session = Depends(get_db),
    current_user: CurrentUser = Depends(get_current_user),
):
    name = payload.name.strip()
    if not name:
        raise HTTPException(status_code=400, detail="폴더 이름을 입력해주세요.")
    if payload.parent_id is not None and db.get(TcFolder, payload.parent_id) is None:
        raise HTTPException(status_code=404, detail="상위 폴더를 찾을 수 없습니다.")
    _check_duplicate_name(db, name, payload.parent_id)

    folder = TcFolder(name=name, parent_id=payload.parent_id, created_by_id=current_user.id)
    db.add(folder)
    db.commit()
    db.refresh(folder)
    return TcFolderOut.model_validate(folder)


def _is_descendant(db: Session, candidate_id: uuid.UUID, ancestor_id: uuid.UUID) -> bool:
    """candidate가 ancestor 자신이거나 그 하위 폴더인지 (순환 이동 방지)"""
    current: uuid.UUID | None = candidate_id
    while current is not None:
        if current == ancestor_id:
            return True
        parent = db.execute(select(TcFolder.parent_id).where(TcFolder.id == current)).scalar_one_or_none()
        current = parent
    return False


@router.patch("/folders/{folder_id}", response_model=TcFolderOut)
def update_folder(folder_id: uuid.UUID, payload: TcFolderUpdateIn, db: Session = Depends(get_db)):
    folder = db.get(TcFolder, folder_id)
    if folder is None:
        raise HTTPException(status_code=404, detail="폴더를 찾을 수 없습니다.")

    updates = payload.model_dump(exclude_unset=True)

    new_parent = updates.get("parent_id", folder.parent_id)
    if "parent_id" in updates and new_parent is not None:
        if db.get(TcFolder, new_parent) is None:
            raise HTTPException(status_code=404, detail="이동할 폴더를 찾을 수 없습니다.")
        if _is_descendant(db, new_parent, folder_id):
            raise HTTPException(status_code=400, detail="폴더를 자기 자신이나 하위 폴더 안으로 이동할 수 없습니다.")

    new_name = folder.name
    if "name" in updates:
        new_name = (updates["name"] or "").strip()
        if not new_name:
            raise HTTPException(status_code=400, detail="폴더 이름을 입력해주세요.")

    _check_duplicate_name(db, new_name, new_parent, exclude_id=folder_id)

    folder.name = new_name
    folder.parent_id = new_parent
    db.commit()
    db.refresh(folder)
    set_count = db.execute(
        select(func.count(TestCaseSet.id)).where(TestCaseSet.folder_id == folder_id)
    ).scalar_one()
    return _folder_out(folder, set_count)


@router.delete("/folders/{folder_id}", status_code=204)
def delete_folder(folder_id: uuid.UUID, db: Session = Depends(get_db)):
    folder = db.get(TcFolder, folder_id)
    if folder is None:
        raise HTTPException(status_code=404, detail="폴더를 찾을 수 없습니다.")
    # 하위 폴더는 함께 삭제(FK CASCADE), 각 폴더 안 세트는 미분류로 이동(FK SET NULL)
    db.delete(folder)
    db.commit()


@router.patch("/sets/{set_id}/folder", response_model=TestCaseSetOut)
def move_set_to_folder(set_id: uuid.UUID, payload: TestCaseSetMoveIn, db: Session = Depends(get_db)):
    tc_set = db.get(TestCaseSet, set_id)
    if tc_set is None:
        raise HTTPException(status_code=404, detail="테스트케이스 세트를 찾을 수 없습니다.")
    if payload.folder_id is not None and db.get(TcFolder, payload.folder_id) is None:
        raise HTTPException(status_code=404, detail="폴더를 찾을 수 없습니다.")

    tc_set.folder_id = payload.folder_id
    db.commit()
    db.refresh(tc_set)
    set_count = db.execute(
        select(func.count(TestCase.id)).where(TestCase.set_id == set_id)
    ).scalar_one()
    return TestCaseSetOut(
        **TestCaseSetOut.model_validate(tc_set).model_dump(exclude={"test_case_count"}),
        test_case_count=set_count,
    )


@router.get("/sets", response_model=list[TestCaseSetOut])
def list_test_case_sets(db: Session = Depends(get_db)):
    rows = db.execute(
        select(TestCaseSet, func.count(TestCase.id))
        .join(TestCase, TestCase.set_id == TestCaseSet.id, isouter=True)
        .group_by(TestCaseSet.id)
        .order_by(TestCaseSet.created_at.desc())
    ).all()

    return [
        TestCaseSetOut(
            **TestCaseSetOut.model_validate(tc_set).model_dump(exclude={"test_case_count"}),
            test_case_count=count,
        )
        for tc_set, count in rows
    ]


@router.get("/sets/{set_id}/csv")
def download_test_case_set_csv(set_id: uuid.UUID, db: Session = Depends(get_db)):
    tc_set = db.get(TestCaseSet, set_id)
    if tc_set is None:
        raise HTTPException(status_code=404, detail="테스트케이스 세트를 찾을 수 없습니다.")

    test_cases = db.execute(
        select(TestCase).where(TestCase.set_id == set_id).order_by(TestCase.no)
    ).scalars().all()

    buf = io.StringIO()
    writer = csv.writer(buf, quoting=csv.QUOTE_ALL)
    writer.writerow(["No.", "제목", "1Depth", "2Depth", "3Depth", "사전조건", "절차", "예상결과", "비고"])
    for tc in test_cases:
        writer.writerow([
            tc.no,
            tc.title,
            tc.depth1 or "",
            tc.depth2 or "",
            tc.depth3 or "",
            tc.precondition or "",
            tc.steps or "",
            tc.expected or "",
            tc.notes or "",
        ])

    filename = tc_set.filename if tc_set.filename.lower().endswith(".csv") else f"{tc_set.name}_TC.csv"
    quoted = urllib.parse.quote(filename)
    # BOM 포함: 엑셀에서 UTF-8 한글이 깨지지 않도록
    return Response(
        content="\ufeff" + buf.getvalue(),
        media_type="text/csv; charset=utf-8",
        headers={"Content-Disposition": f"attachment; filename*=UTF-8''{quoted}"},
    )


@router.patch("/sets/{set_id}/cases/{case_id}", response_model=TestCaseOut)
def update_test_case(
    set_id: uuid.UUID,
    case_id: uuid.UUID,
    payload: TestCaseUpdateIn,
    db: Session = Depends(get_db),
):
    tc = db.get(TestCase, case_id)
    if tc is None or tc.set_id != set_id:
        raise HTTPException(status_code=404, detail="테스트케이스를 찾을 수 없습니다.")

    updates = payload.model_dump(exclude_unset=True)
    if "title" in updates and not (updates["title"] or "").strip():
        raise HTTPException(status_code=400, detail="제목은 비울 수 없습니다.")

    for field, value in updates.items():
        setattr(tc, field, value.strip() or None if isinstance(value, str) else value)
    db.commit()
    db.refresh(tc)
    return TestCaseOut.model_validate(tc)


@router.get("/sets/{set_id}", response_model=TestCaseSetDetailOut)
def get_test_case_set(
    set_id: uuid.UUID,
    depth1: str | None = Query(None),
    depth2: str | None = Query(None),
    depth3: str | None = Query(None),
    db: Session = Depends(get_db),
):
    tc_set = db.get(TestCaseSet, set_id)
    if tc_set is None:
        raise HTTPException(status_code=404, detail="테스트케이스 세트를 찾을 수 없습니다.")

    stmt = select(TestCase).where(TestCase.set_id == set_id)
    if depth1:
        stmt = stmt.where(TestCase.depth1 == depth1)
    if depth2:
        stmt = stmt.where(TestCase.depth2 == depth2)
    if depth3:
        stmt = stmt.where(TestCase.depth3 == depth3)
    stmt = stmt.order_by(TestCase.no)

    test_cases = db.execute(stmt).scalars().all()

    return TestCaseSetDetailOut(
        **TestCaseSetOut.model_validate(tc_set).model_dump(exclude={"test_case_count"}),
        test_case_count=len(test_cases),
        test_cases=[TestCaseOut.model_validate(tc) for tc in test_cases],
    )
