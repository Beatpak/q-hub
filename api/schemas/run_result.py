import uuid

from pydantic import BaseModel, ConfigDict


class RunResultOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    run_id: uuid.UUID
    test_case_id: uuid.UUID
    test_case_no: int | None = None
    test_case_title: str | None = None
    status: str
    duration_ms: int | None
    error_log: str | None
    screenshot_url: str | None = None
