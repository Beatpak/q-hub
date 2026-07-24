import asyncio

from fastapi import Depends, FastAPI
from fastapi.middleware.cors import CORSMiddleware

from auth import get_current_user
from config import settings
from db import SessionLocal
from routers import auth as auth_router
from routers import dashboard, reports, runs, schedules, scripts, testcases
from services import local_executor
from services.run_poller import poll_pending_runs
from services import scheduler as scheduler_service
from services.tc_jobs import fail_interrupted_jobs

app = FastAPI(title="Q-hub API")

app.add_middleware(
    CORSMiddleware,
    allow_origins=settings.cors_origins,
    allow_origin_regex=settings.cors_origin_regex,
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

authenticated = [Depends(get_current_user)]
app.include_router(auth_router.router)
app.include_router(testcases.router, dependencies=authenticated)
app.include_router(scripts.router, dependencies=authenticated)
app.include_router(runs.router, dependencies=authenticated)
app.include_router(runs.run_configs_router, dependencies=authenticated)
app.include_router(runs.callback_router)
app.include_router(schedules.router, dependencies=authenticated)
app.include_router(reports.router, dependencies=authenticated)
app.include_router(dashboard.router, dependencies=authenticated)


@app.get("/health")
def health():
    return {"status": "ok"}


@app.on_event("startup")
def _validate_and_recover():
    if settings.environment == "production":
        placeholder_markers = ("YOUR_PROJECT", "REPLACE_ME", "example.com", "replace-with")

        def has_placeholder(value):
            return not value or any(marker in str(value) for marker in placeholder_markers)

        if not settings.auth_required:
            raise RuntimeError("운영 환경에서는 AUTH_REQUIRED=true여야 합니다.")
        if any(
            has_placeholder(value)
            for value in (settings.supabase_url, settings.supabase_secret_key, settings.allowed_emails)
        ):
            raise RuntimeError("운영 환경에는 SUPABASE_URL, SUPABASE_SECRET_KEY, ALLOWED_EMAILS가 필요합니다.")
        if has_placeholder(settings.callback_token):
            raise RuntimeError("운영 환경에는 CALLBACK_TOKEN이 필요합니다.")
    db = SessionLocal()
    try:
        fail_interrupted_jobs(db)
    finally:
        db.close()
    local_executor.sweep_orphaned_runs()


async def _run_poll_loop():
    while True:
        await asyncio.sleep(30)
        db = SessionLocal()
        try:
            poll_pending_runs(db)
        except Exception:
            pass
        finally:
            db.close()


@app.on_event("startup")
async def _start_run_poller():
    asyncio.create_task(_run_poll_loop())


@app.on_event("startup")
def _start_scheduler():
    scheduler_service.start()
