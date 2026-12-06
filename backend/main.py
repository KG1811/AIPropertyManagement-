"""FastAPI application entrypoint for AI PropertyOps Automation Platform."""

from __future__ import annotations

import logging
from contextlib import asynccontextmanager

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware

from backend.api.v1 import api_v1_router
from backend.config import settings
from backend.database.session import check_db_connection, init_db

logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s | %(levelname)s | %(name)s | %(message)s",
)
logger = logging.getLogger(__name__)


@asynccontextmanager
async def lifespan(_app: FastAPI):
    init_db()
    logger.info("AI PropertyOps Automation Platform backend started.")
    yield
    logger.info("AI PropertyOps Automation Platform backend shutting down.")


app = FastAPI(
    title=settings.app_name,
    version="1.0.0",
    description=(
        "End-to-end AI Property Management & Workflow Automation Platform "
        "(Freelancer Project ID 40845917)."
    ),
    lifespan=lifespan,
)

app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

app.include_router(api_v1_router)


@app.get("/health", tags=["Health"])
def health_check():
    db_status = check_db_connection()
    return {
        "status": "ok" if db_status["connected"] else "degraded",
        "service": settings.app_name,
        "database": db_status,
    }
