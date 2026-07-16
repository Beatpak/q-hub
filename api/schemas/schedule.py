import uuid

from pydantic import BaseModel, ConfigDict

from schemas.run import RunScope


class ScheduleIn(BaseModel):
    name: str
    cron: str
    config_id: uuid.UUID
    scope: RunScope
    enabled: bool = True


class ScheduleOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    name: str
    cron: str
    config_id: uuid.UUID
    config_name: str | None = None
    scope: dict
    enabled: bool
