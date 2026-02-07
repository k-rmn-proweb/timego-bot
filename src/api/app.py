from __future__ import annotations

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware

from src.api.config import settings
from src.api.routers import (
    auth,
    bookings,
    dashboard,
    masters,
    payments,
    services,
    subscriptions,
    users,
)


def create_app() -> FastAPI:
    app = FastAPI(
        title="TimeGo Admin API",
        version="0.1.0",
        root_path="/api",
    )

    app.add_middleware(
        CORSMiddleware,
        allow_origins=settings.admin_cors_origins,
        allow_credentials=True,
        allow_methods=["GET", "POST"],
        allow_headers=["*"],
    )

    app.include_router(auth.router)
    app.include_router(dashboard.router)
    app.include_router(users.router)
    app.include_router(masters.router)
    app.include_router(bookings.router)
    app.include_router(payments.router)
    app.include_router(services.router)
    app.include_router(subscriptions.router)

    return app
