import json
import uuid

from sqlalchemy.orm import Session

from config import settings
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

    if config.executor == "local":
        if config.framework == "maestro":
            run.status = "error"
            run.error_message = "maestro는 로컬 실행을 지원하지 않습니다. Jenkins 실행자를 사용하세요."
            db.commit()
            db.refresh(run)
            return run

        db.commit()
        db.refresh(run)
        # 커밋 후 제출: 워커 스레드의 세션에서 run이 보여야 한다.
        from services import local_executor

        local_executor.submit_run(run.id)
        return run

    # executor == "jenkins"
    if not settings.jenkins_url or not config.jenkins_job_name:
        run.status = "error"
        run.error_message = (
            "Jenkins가 설정되지 않았습니다 (JENKINS_URL 또는 jenkins_job_name 없음). "
            "실행 설정의 실행자를 local로 변경하거나 Jenkins를 연결하세요."
        )
        db.commit()
        db.refresh(run)
        return run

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
    except JenkinsClientError as exc:
        run.status = "error"
        run.error_message = str(exc)[:2000]
    except Exception as exc:
        run.status = "error"
        run.error_message = f"Jenkins 실행 요청 실패: {exc}"[:2000]

    db.commit()
    db.refresh(run)
    return run
