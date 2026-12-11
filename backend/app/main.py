"""FastAPI app. Serves the API and the built React app from one port (offline)."""

import logging
from collections.abc import AsyncIterator
from contextlib import asynccontextmanager
from pathlib import Path

from fastapi import FastAPI, HTTPException
from fastapi.responses import FileResponse
from fastapi.staticfiles import StaticFiles
from sqlalchemy import select, text

from app.config import settings
from app.database import SessionLocal, engine
from app.routers import admin, auth, kiosk, members, plans, users, visits
from app.services.seed import DEMO_ADMIN, DEMO_STAFF, ensure_demo_kiosk

log = logging.getLogger("leo")


@asynccontextmanager
async def lifespan(_app: FastAPI) -> AsyncIterator[None]:
    logging.basicConfig(
        level=logging.INFO, format="%(asctime)s %(levelname)s %(name)s: %(message)s"
    )
    scheduler = None
    if settings.DEMO_MODE:
        from app.models import User
        from app.services.seed import create_all, seed_demo

        create_all()
        with SessionLocal() as db:
            if db.scalar(select(User).limit(1)) is None:
                seed_demo(db)
            ensure_demo_kiosk(db)
    if settings.ENABLE_SCHEDULER:
        from app.jobs import run_startup_catchup, start_scheduler

        run_startup_catchup()
        scheduler = start_scheduler()
    log.info("Leo check-in ready (demo=%s)", settings.DEMO_MODE)
    yield
    if scheduler is not None:
        scheduler.shutdown(wait=False)


app = FastAPI(title=f"{settings.APP_NAME} API", version=settings.VERSION, lifespan=lifespan)

for r in (auth, users, members, plans, kiosk, visits, admin):
    app.include_router(r.router)


@app.get("/health")
def health() -> dict[str, str]:
    db_ok = "ok"
    try:
        with engine.connect() as conn:
            conn.execute(text("SELECT 1"))
    except Exception:
        db_ok = "error"
    return {
        "status": "healthy" if db_ok == "ok" else "degraded",
        "db": db_ok,
        "version": settings.VERSION,
    }


@app.get("/api/demo/info")
def demo_info() -> dict[str, object]:
    """Only in the online demo: logins and IDs to try, shown in the demo banner."""
    if not settings.DEMO_MODE:
        raise HTTPException(404, "Not found")
    return {
        "kiosk_token": "demo-kiosk-token",
        "logins": [
            {
                "role": "Owner (admin)",
                "email": DEMO_ADMIN[0],
                "password": DEMO_ADMIN[1],
                "pin": DEMO_ADMIN[3],
            },
            {
                "role": "Front desk",
                "email": DEMO_STAFF[0],
                "password": DEMO_STAFF[1],
                "pin": DEMO_STAFF[3],
            },
        ],
        "try_ids": [
            {"code": "LEO0001", "label": "Active member"},
            {"code": "LEO0002", "label": "12 days left (light orange)"},
            {"code": "LEO0003", "label": "5 days left (bright orange)"},
            {"code": "LEO0004", "label": "Ends today"},
            {"code": "LEO0005", "label": "Expired (denied)"},
            {"code": "LEO0006", "label": "On hold (denied)"},
            {"code": "LEO9999", "label": "Unknown ID"},
        ],
        "resets": "Every night at 3 AM IST",
    }


# ---- built React app (single-page app) ----
DIST: Path = settings.FRONTEND_DIST
if (DIST / "assets").is_dir():
    app.mount("/assets", StaticFiles(directory=DIST / "assets"), name="assets")


@app.get("/{full_path:path}", include_in_schema=False)
def spa(full_path: str) -> FileResponse:
    if full_path.startswith(("api/", "auth/")):
        raise HTTPException(404, "Not found")
    candidate = (DIST / full_path).resolve()
    if full_path and candidate.is_file() and DIST.resolve() in candidate.parents:
        return FileResponse(candidate)
    index = DIST / "index.html"
    if not index.is_file():
        raise HTTPException(503, "Frontend not built yet. Run scripts/build.ps1")
    return FileResponse(index)
