from __future__ import annotations

import logging
from contextlib import asynccontextmanager

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware

from app import db
from app.config import get_settings
from app.routers import admin, auth, guides, users
from app.services import admin_service, storage_service

logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)s %(name)s: %(message)s")
logger = logging.getLogger("samajh")


@asynccontextmanager
async def lifespan(_: FastAPI):
    db.init_db()
    storage_service.init_storage()
    promoted = admin_service.sync_configured_admins()
    if promoted:
        logger.info("Promoted %s account(s) to admin from ADMIN_EMAILS.", promoted)
    yield


settings = get_settings()
app = FastAPI(title=settings.app_name, version="2.0.0", lifespan=lifespan)
app.add_middleware(
    CORSMiddleware,
    allow_origins=settings.cors_origin_list,
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

app.include_router(auth.router)
app.include_router(users.router)
app.include_router(guides.router)
app.include_router(admin.router)


@app.get("/api/health")
def health() -> dict:
    return {
        "status": "ok",
        "bhashini": settings.bhashini_enabled,
        "guide_ttl_hours": settings.guide_ttl_hours,
        "session_ttl_hours": settings.session_ttl_hours,
        "multi_user": True,
    }
