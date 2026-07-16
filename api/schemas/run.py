import datetime
import uuid

from pydantic import BaseModel, ConfigDict


class RunConfigIn(BaseModel):
    name: str
    base_url: str
    env_vars: dict[str, str] = {}
    framework: str
    jenkins_job_name: str


class RunConfigOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    name: str
    base_url: str
    env_vars: dict[str, str]
    framework: str
    jenkins_job_name: str


class RunScope(BaseModel):
    set_ids: list[uuid.UUID] = []
    test_case_ids: list[uuid.UUID] = []
    tags: list[str] = []


class CreateRunRequest(BaseModel):
    config_id: uuid.UUID
    scope: RunScope
    triggered_by: str | None = None


class RunOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    config_id: uuid.UUID
    config_name: str | None = None
    scope: dict
    trigger_type: str
    jenkins_build_number: int | None
    jenkins_queue_id: int | None
    status: str
    started_at: datetime.datetime | None
    finished_at: datetime.datetime | None
    triggered_by: str | None
    created_at: datetime.datetime
