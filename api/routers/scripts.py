import uuid

from fastapi import APIRouter, Depends, HTTPException, Query
from sqlalchemy import select
from sqlalchemy.orm import Session

from auth import CurrentUser, get_current_user
from db import get_db
from models import AutomationScript, TestCase
from schemas.script import AutomationScriptOut, GenerateScriptsRequest, UpdateScriptRequest
from services.codegen import SUPPORTED_FRAMEWORKS, CodegenInput, generate_code

router = APIRouter(prefix="/scripts", tags=["scripts"])


def _framework_ext(framework: str) -> str:
    return "py" if framework == "playwright-pytest" else "yaml"


def _to_out(script: AutomationScript) -> AutomationScriptOut:
    out = AutomationScriptOut.model_validate(script)
    out.test_case_title = script.test_case.title if script.test_case else None
    out.test_case_no = script.test_case.no if script.test_case else None
    return out


@router.post("/generate", response_model=list[AutomationScriptOut])
def generate_scripts(
    req: GenerateScriptsRequest,
    db: Session = Depends(get_db),
    current_user: CurrentUser = Depends(get_current_user),
):
    if req.framework not in SUPPORTED_FRAMEWORKS:
        raise HTTPException(status_code=400, detail=f"지원하지 않는 프레임워크입니다: {req.framework}")
    if not req.test_case_ids:
        raise HTTPException(status_code=400, detail="test_case_ids가 비어 있습니다.")

    test_cases = db.execute(select(TestCase).where(TestCase.id.in_(req.test_case_ids))).scalars().all()
    if len(test_cases) != len(set(req.test_case_ids)):
        raise HTTPException(status_code=404, detail="일부 테스트케이스를 찾을 수 없습니다.")

    results: list[AutomationScript] = []
    for tc in test_cases:
        code = generate_code(
            CodegenInput(no=tc.no, title=tc.title, precondition=tc.precondition, steps=tc.steps, expected=tc.expected),
            req.framework,
        )
        script = AutomationScript(
            test_case_id=tc.id,
            framework=req.framework,
            file_path=f"{req.framework}/tc_{tc.no:03d}.{_framework_ext(req.framework)}",
            code=code,
            status="draft",
            created_by_id=current_user.id,
        )
        db.add(script)
        tc.is_automated = True
        tc.framework = req.framework
        results.append(script)

    db.commit()
    for s in results:
        db.refresh(s)
    return [_to_out(s) for s in results]


@router.get("", response_model=list[AutomationScriptOut])
def list_scripts(set_id: uuid.UUID | None = Query(None), db: Session = Depends(get_db)):
    stmt = select(AutomationScript).join(TestCase, AutomationScript.test_case_id == TestCase.id)
    if set_id:
        stmt = stmt.where(TestCase.set_id == set_id)
    stmt = stmt.order_by(TestCase.no)
    scripts = db.execute(stmt).scalars().all()
    return [_to_out(s) for s in scripts]


@router.get("/{script_id}", response_model=AutomationScriptOut)
def get_script(script_id: uuid.UUID, db: Session = Depends(get_db)):
    script = db.get(AutomationScript, script_id)
    if script is None:
        raise HTTPException(status_code=404, detail="스크립트를 찾을 수 없습니다.")
    return _to_out(script)


@router.put("/{script_id}", response_model=AutomationScriptOut)
def update_script(script_id: uuid.UUID, req: UpdateScriptRequest, db: Session = Depends(get_db)):
    script = db.get(AutomationScript, script_id)
    if script is None:
        raise HTTPException(status_code=404, detail="스크립트를 찾을 수 없습니다.")
    if req.status not in ("draft", "ready"):
        raise HTTPException(status_code=400, detail="status는 draft 또는 ready여야 합니다.")

    script.code = req.code
    script.status = req.status
    db.commit()
    db.refresh(script)
    return _to_out(script)
