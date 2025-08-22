from __future__ import annotations

from fastapi import Depends, FastAPI, Header
from fastapi.middleware.cors import CORSMiddleware

from .config import get_settings, require_auth
from .routes.config import router as config_router
from .routes.planning import router as planning_router
from .routes.runs import router as runs_router
from .routes.validate import router as validate_router


def _auth_dep(authorization: str | None = Header(default=None)) -> None:
    require_auth(authorization)


def create_app() -> FastAPI:
    app = FastAPI(title="Doer API")

    # CORS (dev-friendly defaults; harden in prod)
    app.add_middleware(
        CORSMiddleware,
        allow_origins=["*"],
        allow_credentials=True,
        allow_methods=["*"],
        allow_headers=["*"],
    )

    # Settings bootstrap (ensures dirs exist)
    get_settings()

    # Routers (apply auth dependency globally if token configured)
    app.include_router(planning_router, prefix="/api", dependencies=[Depends(_auth_dep)])
    app.include_router(validate_router, prefix="/api", dependencies=[Depends(_auth_dep)])
    app.include_router(runs_router, prefix="/api", dependencies=[Depends(_auth_dep)])
    app.include_router(config_router, prefix="/api", dependencies=[Depends(_auth_dep)])

    @app.get("/healthz")
    def healthz() -> dict:
        return {"ok": True}

    return app

