import asyncio

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware
from fastapi.staticfiles import StaticFiles

from config import settings
from db import SessionLocal
from routers import dashboard, reports, runs, schedules, scripts, testcases
from services.run_poller import poll_pending_runs
from services import scheduler as scheduler_service

app = FastAPI(title="Q-hub API")

app.add_middleware(
    CORSMiddleware,
    allow_origins=settings.cors_origins,
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

app.include_router(testcases.router)
app.include_router(scripts.router)
app.include_router(runs.router)
app.include_router(runs.run_configs_router)
app.include_router(schedules.router)
app.include_router(reports.router)
app.include_router(dashboard.router)

app.mount("/artifacts", StaticFiles(directory=settings.artifacts_dir, check_dir=False), name="artifacts")


@app.get("/health")
def health():
    return {"status": "ok"}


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
