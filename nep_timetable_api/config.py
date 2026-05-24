from __future__ import annotations

import os
from dataclasses import dataclass
from pathlib import Path


@dataclass(frozen=True)
class Settings:
    database_path: Path
    output_root: Path
    jwt_secret: str
    jwt_algorithm: str = "HS256"
    access_token_minutes: int = 15
    refresh_token_days: int = 7
    demo_admin_email: str = "admin@demo.local"
    demo_admin_password: str = "demo-admin"
    demo_teacher_email: str = "teacher@demo.local"
    demo_teacher_password: str = "demo-teacher"
    demo_tenant_id: str = "demo-tenant"
    demo_tenant_name: str = "GHRCE Demo College"
    demo_session_name: str = "Odd Semester 2025-26"
    seed_demo_on_startup: bool = False
    ollama_url: str = "http://localhost:11434"
    ollama_model: str = "phi3.5:latest"

    @classmethod
    def from_env(cls) -> "Settings":
        cwd = Path.cwd()
        secret = os.getenv("NEP_JWT_SECRET", "dev-nep-timetable-secret-change-me")
        return cls(
            database_path=Path(os.getenv("NEP_API_DB", cwd / "nep_timetable_alpha.db")),
            output_root=Path(os.getenv("NEP_OUTPUT_ROOT", cwd / "outputs" / "jobs")),
            jwt_secret=secret,
            access_token_minutes=int(os.getenv("NEP_ACCESS_TOKEN_MINUTES", "15")),
            refresh_token_days=int(os.getenv("NEP_REFRESH_TOKEN_DAYS", "7")),
            demo_admin_email=os.getenv("NEP_DEMO_ADMIN_EMAIL", "admin@demo.local"),
            demo_admin_password=os.getenv("NEP_DEMO_ADMIN_PASSWORD", "demo-admin"),
            demo_teacher_email=os.getenv("NEP_DEMO_TEACHER_EMAIL", "teacher@demo.local"),
            demo_teacher_password=os.getenv("NEP_DEMO_TEACHER_PASSWORD", "demo-teacher"),
            demo_tenant_id=os.getenv("NEP_DEMO_TENANT_ID", "demo-tenant"),
            demo_tenant_name=os.getenv("NEP_DEMO_TENANT_NAME", "GHRCE Demo College"),
            demo_session_name=os.getenv("NEP_DEMO_SESSION_NAME", "Odd Semester 2025-26"),
            seed_demo_on_startup=os.getenv("NEP_SEED_DEMO", "0").lower()
            not in {"0", "false", "no"},
            ollama_url=os.getenv("OLLAMA_URL", "http://localhost:11434"),
            ollama_model=os.getenv("OLLAMA_MODEL", "phi3.5:latest"),
        )

    @property
    def uses_default_secret(self) -> bool:
        return self.jwt_secret == "dev-nep-timetable-secret-change-me"

    @property
    def uses_default_demo_password(self) -> bool:
        return self.demo_admin_password == "demo-admin"

    @property
    def uses_default_teacher_password(self) -> bool:
        return self.demo_teacher_password == "demo-teacher"
