import datetime
import uuid

from pydantic import BaseModel, ConfigDict


class GenerateScriptsRequest(BaseModel):
    test_case_ids: list[uuid.UUID]
    framework: str


class UpdateScriptRequest(BaseModel):
    code: str
    status: str


class AutomationScriptOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    test_case_id: uuid.UUID
    test_case_title: str | None = None
    test_case_no: int | None = None
    framework: str
    file_path: str | None
    code: str
    status: str
    generated_at: datetime.datetime
