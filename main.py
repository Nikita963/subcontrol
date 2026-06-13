"""SubControl — subscription tracker application entry point."""

from __future__ import annotations

import logging
import shutil
from contextlib import asynccontextmanager
from pathlib import Path

import uvicorn
from fastapi import FastAPI
from fastapi.staticfiles import StaticFiles
from starlette.middleware.sessions import SessionMiddleware

from config import BASE_DIR, DEBUG, HOST, PORT, SECRET_KEY
from database.session import init_db
from routes import auth, dashboard, subscriptions
from scheduler import start_scheduler, stop_scheduler

logging.basicConfig(level=logging.DEBUG if DEBUG else logging.INFO)
logger = logging.getLogger(__name__)


def _ensure_env_file() -> None:
    """Copy .env.example to .env on first run."""
    env_path = BASE_DIR / ".env"
    example_path = BASE_DIR / ".env.example"
    if not env_path.exists() and example_path.exists():
        shutil.copy(example_path, env_path)
        logger.info("Created .env from .env.example")


@asynccontextmanager
async def lifespan(app: FastAPI):
    """Initialize database and scheduler on startup."""
    _ensure_env_file()
    init_db()
    start_scheduler()
    logger.info("SubControl started")
    yield
    stop_scheduler()
    logger.info("SubControl stopped")


app = FastAPI(
    title="SubControl",
    description="Трекер подписок — учёт регулярных платежей и напоминания",
    version="1.0.0",
    lifespan=lifespan,
)

app.add_middleware(SessionMiddleware, secret_key=SECRET_KEY, max_age=60 * 60 * 24 * 7)
app.mount("/static", StaticFiles(directory=str(BASE_DIR / "static")), name="static")

app.include_router(auth.router)
app.include_router(dashboard.router)
app.include_router(subscriptions.router)


if __name__ == "__main__":
    uvicorn.run("main:app", host=HOST, port=PORT, reload=DEBUG)
