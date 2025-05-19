"""FastAPI application entrypoint."""
from __future__ import annotations

from fastapi import FastAPI

from app import __version__
from app.api import admin, health, status, webhooks
from app.logging import configure_logging

configure_logging()

app = FastAPI(
    title="Doorline",
    description="Conversational SMS for residential property management",
    version=__version__,
)

app.include_router(health.router)
app.include_router(webhooks.router)
app.include_router(status.router)
app.include_router(admin.router)


@app.get("/")
def root() -> dict[str, str]:
    return {"service": "doorline", "version": __version__}
