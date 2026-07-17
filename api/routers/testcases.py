import csv
import io
import urllib.parse
import uuid

from fastapi import APIRouter, Depends, File, Form, HTTPException, Query, UploadFile
from fastapi.responses import Response
from sqlalchemy import func, select
from sqlalchemy.orm import Session

from db import get_db
from models import TestCase, TestCaseSet
from schemas.testcase import (
    TcGenerateIn,
    TcGenerateOut,
    TestCaseOut,
    TestCaseSetDetailOut,
    TestCaseSetOut,
    TestCaseUpdateIn,
)
from services.csv_parser import CsvParseError, parse_tc_csv
from services.tc_generator import TcGenerationError, generate_tc_csv

router = APIRouter(prefix="/testcases", tags=["testcases"])


def _derive_set_name(filename: str) -> str:
    stem = filename.rsplit(".", 1)[0]
    return stem[:-3] if stem.endswith("_TC") else stem


@router.post("/upload", response_model=TestCaseSetOut)
async def upload_test_case_csv(
    file: UploadFile = File(...),
    name: str | None = Form(None),
    uploaded_by: str | None = Form(None),
    db: Session = Depends(get_db),
):
    if not file.filename or not file.filename.lower().endswith(".csv"):
        raise HTTPException(status_code=400, detail="CSV 파일만 업로드할 수 있습니다.")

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
        uploaded_by=uploaded_by,
    )


def _save_parsed_set(db: Session, *, name, filename, parsed, uploaded_by, source_figma_url=None) -> TestCaseSetOut:
    tc_set = TestCaseSet(
        name=name,
        source_figma_url=source_figma_url or parsed.source_figma_url,
        filename=filename,
        uploaded_by=uploaded_by,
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


@router.post("/generate", response_model=TcGenerateOut)
def generate_test_cases(payload: TcGenerateIn, db: Session = Depends(get_db)):
    feature_name = payload.feature_name.strip()
    if not feature_name:
        raise HTTPException(status_code=400, detail="기능명을 입력해주세요.")
    if not payload.requirement_text.strip():
        raise HTTPException(status_code=400, detail="요구사항을 입력해주세요.")

    try:
        generated = generate_tc_csv(feature_name, payload.requirement_text, payload.figma_url)
    except TcGenerationError as e:
        raise HTTPException(status_code=502, detail=str(e))

    try:
        parsed = parse_tc_csv(generated.csv_text.encode("utf-8"))
    except CsvParseError as e:
        raise HTTPException(status_code=502, detail=f"생성된 CSV 파싱에 실패했습니다: {e}")

    tc_set = _save_parsed_set(
        db,
        name=feature_name,
        filename=f"{feature_name}_TC.csv",
        parsed=parsed,
        uploaded_by=payload.created_by,
        source_figma_url=payload.figma_url,
    )
    return TcGenerateOut(set=tc_set, questions_md=generated.questions_md)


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
