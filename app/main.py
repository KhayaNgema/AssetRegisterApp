import os
import logging

from pathlib import Path
from contextlib import asynccontextmanager
from dotenv import load_dotenv

PROJECT_ROOT = Path(__file__).resolve().parents[1]

load_dotenv(PROJECT_ROOT / ".env")

logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s - %(levelname)s - %(name)s - %(message)s"
)

SECRET_KEY = os.getenv("SECRET_KEY")

if not SECRET_KEY:
    raise ValueError(
        "SECRET_KEY is missing from your .env file."
    )

# APPLICATION IMPORTS
from fastapi import FastAPI
from fastapi.staticfiles import StaticFiles
from fastapi.responses import RedirectResponse

from starlette.middleware.sessions import SessionMiddleware

from app.routers import (
    auth_router,
    dashboard_router,
    asset_router,
    asset_type_router
)

from app.services.reminder_scheduler import (
    start_reminder_scheduler,
    stop_reminder_scheduler
)


# APPLICATION LIFESPAN
@asynccontextmanager
async def lifespan(app: FastAPI):

    start_reminder_scheduler()

    try:
        yield

    finally:
        stop_reminder_scheduler()


# FASTAPI APPLICATION
app = FastAPI(
    title="IT Asset Register",
    description="IT Asset Register Management System",
    version="1.0.0",
    lifespan=lifespan
)


# SESSION CONFIGURATION
app.add_middleware(
    SessionMiddleware,
    secret_key=SECRET_KEY,
    session_cookie="asset_register_session",
    same_site="lax",
    https_only=False
)


# STATIC FILES
app.mount(
    "/static",
    StaticFiles(directory="app/static"),
    name="static"
)


# APPLICATION ROUTES
app.include_router(auth_router.router)
app.include_router(dashboard_router.router)
app.include_router(asset_router.router)
app.include_router(asset_type_router.router)


# HOME PAGE
@app.get("/")
def home():

    return RedirectResponse(
        url="/auth/login"
    )
