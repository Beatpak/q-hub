import datetime
import uuid

from pydantic import BaseModel, ConfigDict


class TestCaseOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    no: int
    title: str
    depth1: str | None
    depth2: str | None
    depth3: str | None
    precondition: str | None
    steps: str | None
    expected: str | None
    notes: str | None
    is_automated: bool
    framework: str | None


class TcFolderOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    name: str
    parent_id: uuid.UUID | None = None
    created_at: datetime.datetime
    set_count: int = 0


class TcFolderIn(BaseModel):
    name: str
    parent_id: uuid.UUID | None = None


class TcFolderUpdateIn(BaseModel):
    name: str | None = None
    parent_id: uuid.UUID | None = None


class TestCaseSetMoveIn(BaseModel):
    folder_id: uuid.UUID | None = None


class TestCaseSetOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    name: str
    folder_id: uuid.UUID | None = None
    source_figma_url: str | None
    filename: str
    uploaded_by: str | None
    created_at: datetime.datetime
    test_case_count: int = 0


class TestCaseSetDetailOut(TestCaseSetOut):
    test_cases: list[TestCaseOut]


class TestCaseUpdateIn(BaseModel):
    title: str | None = None
    depth1: str | None = None
    depth2: str | None = None
    depth3: str | None = None
    precondition: str | None = None
    steps: str | None = None
    expected: str | None = None
    notes: str | None = None


class TcGenerateIn(BaseModel):
    feature_name: str
    requirement_text: str
    figma_url: str | None = None
    folder_id: uuid.UUID | None = None
    created_by: str | None = None
    requester_id: str | None = None


class TcGenerateJobOut(BaseModel):
    job_id: str
    status: str
    feature_name: str
    error: str | None = None
    set_id: str | None = None
    test_case_count: int | None = None
