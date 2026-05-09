from __future__ import annotations

from contextlib import asynccontextmanager
from pathlib import Path

from fastapi import FastAPI
from fastapi.responses import FileResponse

from .config import Settings
from .database import init_db, mark_running_jobs_failed
from .jobs import JobRunner
from .routes import api_router
from .seed import seed_demo_data
from fastapi.middleware.cors import CORSMiddleware

def create_app(settings: Settings | None = None) -> FastAPI:
    app_settings = settings or Settings.from_env()

    @asynccontextmanager
    async def lifespan(app: FastAPI):
        init_db(app_settings)
        if app_settings.seed_demo_on_startup:
            seed_demo_data(app_settings)
        if app_settings.uses_default_secret:
            print("WARNING: NEP_JWT_SECRET is using the local development default.")
        if app_settings.uses_default_demo_password:
            print(
                "Local demo admin credentials: "
                f"{app_settings.demo_admin_email} / {app_settings.demo_admin_password}"
            )
        if app_settings.uses_default_teacher_password:
            print(
                "Local demo teacher credentials: "
                f"{app_settings.demo_teacher_email} / {app_settings.demo_teacher_password}"
            )
        mark_running_jobs_failed(app_settings)
        runner = JobRunner(app_settings)
        app.state.settings = app_settings
        app.state.job_runner = runner
        runner.resume_pending()
        try:
            yield
        finally:
            runner.shutdown()

    app = FastAPI(
        title="NEP 2020 Smart Timetable Alpha API",
        version="0.1.0",
        lifespan=lifespan,
    )
    app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
    )
    app.include_router(api_router)
    dist_dir = Path(__file__).resolve().parent.parent / "frontend" / "dist"

    @app.get("/health")
    def health() -> dict[str, str]:
        return {"status": "ok"}

    if dist_dir.exists():
        @app.get("/")
        def frontend_index() -> FileResponse:
            return FileResponse(dist_dir / "index.html")

        @app.get("/{full_path:path}")
        def frontend_assets(full_path: str) -> FileResponse:
            requested = (dist_dir / full_path).resolve()
            try:
                requested.relative_to(dist_dir.resolve())
            except ValueError:
                return FileResponse(dist_dir / "index.html")
            if requested.exists() and requested.is_file():
                return FileResponse(requested)
            return FileResponse(dist_dir / "index.html")

    return app


app = create_app()
