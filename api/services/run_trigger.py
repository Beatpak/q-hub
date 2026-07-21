import json
import uuid

from sqlalchemy.orm import Session

from models import Run, RunConfig
from services.jenkins_client import JenkinsClient, JenkinsClientError


def trigger_run(
    db: Session,
    config: RunConfig,
    scope: dict,
    trigger_type: str,
    triggered_by: str | None,
    created_by_id: uuid.UUID | None = None,
) -> Run:
    run = Run(
        config_id=config.id,
        scope=scope,
        trigger_type=trigger_type,
        triggered_by=triggered_by,
        created_by_id=created_by_id,
        status="queued",
    )
    db.add(run)
    db.flush()

    params = {
        "RUN_ID": str(run.id),
        "FRAMEWORK": config.framework,
        "SCOPE": json.dumps(scope),
        "BASE_URL": config.base_url,
        "ENV": json.dumps(config.env_vars or {}),
    }

    try:
        client = JenkinsClient()
        run.jenkins_queue_id = client.trigger_build(config.jenkins_job_name, params)
    except JenkinsClientError:
        run.status = "error"
    except Exception:
        run.status = "error"

    db.commit()
    db.refresh(run)
    return run
