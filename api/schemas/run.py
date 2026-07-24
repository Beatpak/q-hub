import datetime
import uuid
from typing import Literal

from pydantic import BaseModel, ConfigDict, model_validator


class RunConfigIn(BaseModel):
    name: str
    base_url: str
    env_vars: dict[str, str] = {}
    framework: str
    executor: Literal["local", "jenkins"] = "local"
    jenkins_job_name: str | None = None

    @model_validator(mode="after")
    def _require_job_name_for_jenkins(self):
        if self.executor == "jenkins" and not self.jenkins_job_name:
            raise ValueError("executor가 jenkins인 경우 jenkins_job_name이 필요합니다.")
        return self


class RunConfigOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    name: str
    base_url: str
    env_vars: dict[str, str]
    framework: str
    executor: str
    jenkins_job_name: str | None


class RunScope(BaseModel):
    set_ids: list[uuid.UUID] = []
    test_case_ids: list[uuid.UUID] = []
    tags: list[str] = []


class CreateRunRequest(BaseModel):
    config_id: uuid.UUID
    scope: RunScope


class RunOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    config_id: uuid.UUID
    config_name: str | None = None
    executor: str | None = None
    scope: dict
    trigger_type: str
    jenkins_build_number: int | None
    jenkins_queue_id: int | None
    status: str
    error_message: str | None = None
    started_at: datetime.datetime | None
    finished_at: datetime.datetime | None
    triggered_by: str | None
    created_at: datetime.datetime
