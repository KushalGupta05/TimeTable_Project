from __future__ import annotations

from datetime import timedelta
from pathlib import Path
from typing import Any

from fastapi import APIRouter, Depends, Header, HTTPException, Query, Request, status
from fastapi.responses import FileResponse
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer

from .config import Settings
from .jobs import JobRunner, validate_snapshot_for_generation
from .database import connect, row_to_dict, transaction
from .repositories import (
    ENTITY_SPECS,
    _row_to_entity,
    build_engine_snapshot,
    bulk_upsert_entities,
    create_academic_session,
    create_entity,
    create_job,
    delete_academic_session,
    delete_entity,
    get_academic_session,
    get_active_session,
    get_entity,
    get_job,
    get_refresh_token,
    get_user,
    get_user_by_email,
    group_names,
    insert_refresh_token,
    list_academic_sessions,
    list_entities,
    list_jobs,
    parse_iso_datetime,
    revoke_refresh_token,
    subject_names,
    update_academic_session,
    update_entity,
    upsert_user,
)
from .schemas import (
    AcademicSessionCreate,
    AcademicSessionOut,
    AcademicSessionUpdate,
    BacklogStudentCreate,
    BacklogStudentOut,
    BacklogStudentUpdate,
    BulkImportRequest,
    DeleteResponse,
    DepartmentCreate,
    DepartmentOut,
    DepartmentUpdate,
    FacultyCreate,
    FacultyOut,
    FacultyUpdate,
    ImportSummary,
    JobCreate,
    JobOut,
    LoginRequest,
    RefreshRequest,
    RoomCreate,
    RoomOut,
    RoomUpdate,
    StudentGroupCreate,
    StudentGroupOut,
    StudentGroupUpdate,
    SubjectCreate,
    SubjectOut,
    SubjectUpdate,
    TokenPair,
    UserOut,
)
from .security import (
    create_token,
    decode_token,
    hash_password,
    hash_token,
    utc_now_dt,
    verify_password,
)

api_router = APIRouter(prefix="/api/v1")
bearer = HTTPBearer(auto_error=False)
ADMIN_ROLES = {"SUPER_ADMIN", "COLLEGE_ADMIN"}
IMPORT_KINDS = {
    "subjects",
    "faculty",
    "rooms",
    "student_groups",
    "backlog_students",
}


def get_settings(request: Request) -> Settings:
    return request.app.state.settings


def get_runner(request: Request) -> JobRunner:
    return request.app.state.job_runner


def get_current_user(
    credentials: HTTPAuthorizationCredentials | None = Depends(bearer),
    settings: Settings = Depends(get_settings),
) -> dict[str, Any]:
    if credentials is None:
        raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail="Missing bearer token")
    try:
        payload = decode_token(settings, credentials.credentials, "access")
    except ValueError as exc:
        raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail=str(exc)) from exc
    user = get_user(settings, payload["tenant_id"], payload["sub"])
    if not user:
        raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail="User not found")
    return user


def require_admin(user: dict[str, Any] = Depends(get_current_user)) -> dict[str, Any]:
    if user["role"] not in ADMIN_ROLES:
        raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail="Admin role required")
    return user


def get_current_session(
    user: dict[str, Any] = Depends(get_current_user),
    settings: Settings = Depends(get_settings),
    session_header: str | None = Header(default=None, alias="X-Academic-Session"),
) -> dict[str, Any]:
    if session_header:
        session = get_academic_session(settings, user["tenant_id"], session_header)
        if session is None:
            raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Session not found")
        return session
    session = get_active_session(settings, user["tenant_id"])
    if session is None:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="No active academic session is configured.",
        )
    return session


@api_router.post("/auth/login", response_model=TokenPair)
def login(payload: LoginRequest, settings: Settings = Depends(get_settings)) -> TokenPair:
    user = get_user_by_email(settings, payload.email)
    if not user or not verify_password(payload.password, user["password_hash"]):
        raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail="Invalid credentials")
    return _issue_token_pair(settings, user)


@api_router.post("/auth/refresh", response_model=TokenPair)
def refresh(payload: RefreshRequest, settings: Settings = Depends(get_settings)) -> TokenPair:
    try:
        token_payload = decode_token(settings, payload.refresh_token, "refresh")
    except ValueError as exc:
        raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail=str(exc)) from exc

    token_digest = hash_token(payload.refresh_token)
    stored = get_refresh_token(settings, token_digest)
    if not stored or stored["revoked_at"]:
        raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail="Refresh token revoked")
    if parse_iso_datetime(stored["expires_at"]) <= utc_now_dt():
        raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail="Refresh token expired")
    if stored["user_id"] != token_payload["sub"] or stored["tenant_id"] != token_payload["tenant_id"]:
        raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail="Refresh token mismatch")

    user = get_user(settings, token_payload["tenant_id"], token_payload["sub"])
    if not user:
        raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail="User not found")
    # Rotate the stored refresh token record before issuing a new pair so stale tokens
    # cannot survive across browser sessions or academic-session switches.
    if not revoke_refresh_token(settings, token_digest):
        raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail="Refresh token revoked")
    return _issue_token_pair(settings, user)


@api_router.get("/auth/me", response_model=UserOut)
def me(user: dict[str, Any] = Depends(get_current_user)) -> dict[str, Any]:
    return user


@api_router.get("/sessions", response_model=list[AcademicSessionOut])
def list_sessions_route(
    user: dict[str, Any] = Depends(get_current_user),
    settings: Settings = Depends(get_settings),
) -> list[dict[str, Any]]:
    return list_academic_sessions(settings, user["tenant_id"])


@api_router.post("/sessions", response_model=AcademicSessionOut, status_code=status.HTTP_201_CREATED)
def create_session_route(
    payload: AcademicSessionCreate,
    user: dict[str, Any] = Depends(require_admin),
    settings: Settings = Depends(get_settings),
) -> dict[str, Any]:
    try:
        return create_academic_session(settings, user["tenant_id"], payload.model_dump())
    except ValueError as exc:
        raise HTTPException(status_code=status.HTTP_409_CONFLICT, detail=str(exc)) from exc


@api_router.put("/sessions/{session_id}", response_model=AcademicSessionOut)
def update_session_route(
    session_id: str,
    payload: AcademicSessionUpdate,
    user: dict[str, Any] = Depends(require_admin),
    settings: Settings = Depends(get_settings),
) -> dict[str, Any]:
    try:
        return update_academic_session(
            settings,
            user["tenant_id"],
            session_id,
            payload.model_dump(exclude_unset=True),
        )
    except LookupError as exc:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Session not found") from exc
    except ValueError as exc:
        raise HTTPException(status_code=status.HTTP_409_CONFLICT, detail=str(exc)) from exc


@api_router.delete("/sessions/{session_id}", response_model=DeleteResponse)
def delete_session_route(
    session_id: str,
    user: dict[str, Any] = Depends(require_admin),
    settings: Settings = Depends(get_settings),
) -> DeleteResponse:
    try:
        delete_academic_session(settings, user["tenant_id"], session_id)
        return DeleteResponse(deleted=session_id)
    except LookupError as exc:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Session not found") from exc


@api_router.get("/departments", response_model=list[DepartmentOut])
def list_departments_route(
    user: dict[str, Any] = Depends(get_current_user),
    settings: Settings = Depends(get_settings),
) -> list[dict[str, Any]]:
    spec = ENTITY_SPECS["departments"]
    with connect(settings) as conn:
        rows = conn.execute(
            f"SELECT * FROM {spec['table']} WHERE tenant_id = ? ORDER BY {spec['order']}",
            (user["tenant_id"],),
        ).fetchall()
    return [_row_to_entity("departments", row) for row in rows if row is not None]


@api_router.post("/departments", response_model=DepartmentOut, status_code=status.HTTP_201_CREATED)
def create_department_route(
    payload: DepartmentCreate,
    user: dict[str, Any] = Depends(require_admin),
    settings: Settings = Depends(get_settings),
) -> dict[str, Any]:
    return create_entity(settings, user["tenant_id"], "GLOBAL", "departments", payload.model_dump())


@api_router.put("/departments/{entity_id}", response_model=DepartmentOut)
def update_department_route(
    entity_id: str,
    payload: DepartmentUpdate,
    user: dict[str, Any] = Depends(require_admin),
    settings: Settings = Depends(get_settings),
) -> dict[str, Any]:
    return update_entity(
        settings,
        user["tenant_id"],
        "GLOBAL",
        "departments",
        entity_id,
        payload.model_dump(exclude_unset=True),
    )


@api_router.delete("/departments/{entity_id}", response_model=DeleteResponse)
def delete_department_route(
    entity_id: str,
    user: dict[str, Any] = Depends(require_admin),
    settings: Settings = Depends(get_settings),
) -> DeleteResponse:
    delete_entity(settings, user["tenant_id"], "GLOBAL", "departments", entity_id)
    return DeleteResponse(deleted=entity_id)


@api_router.get("/subjects", response_model=list[SubjectOut])
def list_subjects(
    session: dict[str, Any] = Depends(get_current_session),
    user: dict[str, Any] = Depends(get_current_user),
    settings: Settings = Depends(get_settings),
) -> list[dict[str, Any]]:
    return list_entities(settings, user["tenant_id"], "subjects", session["id"])


@api_router.post("/subjects", response_model=SubjectOut, status_code=status.HTTP_201_CREATED)
def create_subject(
    payload: SubjectCreate,
    session: dict[str, Any] = Depends(get_current_session),
    user: dict[str, Any] = Depends(require_admin),
    settings: Settings = Depends(get_settings),
) -> dict[str, Any]:
    return _create(settings, user["tenant_id"], session["id"], "subjects", payload.model_dump())


@api_router.put("/subjects/{entity_id}", response_model=SubjectOut)
def update_subject_route(
    entity_id: str,
    payload: SubjectUpdate,
    session: dict[str, Any] = Depends(get_current_session),
    user: dict[str, Any] = Depends(require_admin),
    settings: Settings = Depends(get_settings),
) -> dict[str, Any]:
    return _update(
        settings,
        user["tenant_id"],
        session["id"],
        "subjects",
        entity_id,
        payload.model_dump(exclude_unset=True),
    )


@api_router.delete("/subjects/{entity_id}", response_model=DeleteResponse)
def delete_subject_route(
    entity_id: str,
    session: dict[str, Any] = Depends(get_current_session),
    user: dict[str, Any] = Depends(require_admin),
    settings: Settings = Depends(get_settings),
) -> DeleteResponse:
    _delete(settings, user["tenant_id"], session["id"], "subjects", entity_id)
    return DeleteResponse(deleted=entity_id)


@api_router.get("/faculty", response_model=list[FacultyOut])
def list_faculty_route(
    session: dict[str, Any] = Depends(get_current_session),
    user: dict[str, Any] = Depends(get_current_user),
    settings: Settings = Depends(get_settings),
) -> list[dict[str, Any]]:
    return list_entities(settings, user["tenant_id"], "faculty", session["id"])


@api_router.post("/faculty", response_model=FacultyOut, status_code=status.HTTP_201_CREATED)
def create_faculty_route(
    payload: FacultyCreate,
    session: dict[str, Any] = Depends(get_current_session),
    user: dict[str, Any] = Depends(require_admin),
    settings: Settings = Depends(get_settings),
) -> dict[str, Any]:
    data = payload.model_dump()
    _validate_references(settings, user["tenant_id"], session["id"], "faculty", data)
    with transaction(settings):
        created = _create(settings, user["tenant_id"], session["id"], "faculty", data)
        _sync_faculty_user(settings, user["tenant_id"], created, payload.password)
    return created


@api_router.put("/faculty/{entity_id}", response_model=FacultyOut)
def update_faculty_route(
    entity_id: str,
    payload: FacultyUpdate,
    session: dict[str, Any] = Depends(get_current_session),
    user: dict[str, Any] = Depends(require_admin),
    settings: Settings = Depends(get_settings),
) -> dict[str, Any]:
    data = _merged_update(
        settings,
        user["tenant_id"],
        session["id"],
        "faculty",
        entity_id,
        payload.model_dump(exclude_unset=True),
    )
    _validate_references(settings, user["tenant_id"], session["id"], "faculty", data)
    with transaction(settings):
        updated = _update(
            settings,
            user["tenant_id"],
            session["id"],
            "faculty",
            entity_id,
            payload.model_dump(exclude_unset=True),
        )
        _sync_faculty_user(settings, user["tenant_id"], updated, payload.password)
    return updated


@api_router.delete("/faculty/{entity_id}", response_model=DeleteResponse)
def delete_faculty_route(
    entity_id: str,
    session: dict[str, Any] = Depends(get_current_session),
    user: dict[str, Any] = Depends(require_admin),
    settings: Settings = Depends(get_settings),
) -> DeleteResponse:
    _delete(settings, user["tenant_id"], session["id"], "faculty", entity_id)
    return DeleteResponse(deleted=entity_id)


@api_router.get("/rooms", response_model=list[RoomOut])
def list_rooms_route(
    session: dict[str, Any] = Depends(get_current_session),
    user: dict[str, Any] = Depends(get_current_user),
    settings: Settings = Depends(get_settings),
) -> list[dict[str, Any]]:
    return list_entities(settings, user["tenant_id"], "rooms", session["id"])


@api_router.post("/rooms", response_model=RoomOut, status_code=status.HTTP_201_CREATED)
def create_room_route(
    payload: RoomCreate,
    session: dict[str, Any] = Depends(get_current_session),
    user: dict[str, Any] = Depends(require_admin),
    settings: Settings = Depends(get_settings),
) -> dict[str, Any]:
    return _create(settings, user["tenant_id"], session["id"], "rooms", payload.model_dump())


@api_router.put("/rooms/{entity_id}", response_model=RoomOut)
def update_room_route(
    entity_id: str,
    payload: RoomUpdate,
    session: dict[str, Any] = Depends(get_current_session),
    user: dict[str, Any] = Depends(require_admin),
    settings: Settings = Depends(get_settings),
) -> dict[str, Any]:
    return _update(
        settings,
        user["tenant_id"],
        session["id"],
        "rooms",
        entity_id,
        payload.model_dump(exclude_unset=True),
    )


@api_router.delete("/rooms/{entity_id}", response_model=DeleteResponse)
def delete_room_route(
    entity_id: str,
    session: dict[str, Any] = Depends(get_current_session),
    user: dict[str, Any] = Depends(require_admin),
    settings: Settings = Depends(get_settings),
) -> DeleteResponse:
    _delete(settings, user["tenant_id"], session["id"], "rooms", entity_id)
    return DeleteResponse(deleted=entity_id)


@api_router.get("/student-groups", response_model=list[StudentGroupOut])
def list_student_groups_route(
    session: dict[str, Any] = Depends(get_current_session),
    user: dict[str, Any] = Depends(get_current_user),
    settings: Settings = Depends(get_settings),
) -> list[dict[str, Any]]:
    return list_entities(settings, user["tenant_id"], "student_groups", session["id"])


@api_router.post("/student-groups", response_model=StudentGroupOut, status_code=status.HTTP_201_CREATED)
def create_student_group_route(
    payload: StudentGroupCreate,
    session: dict[str, Any] = Depends(get_current_session),
    user: dict[str, Any] = Depends(require_admin),
    settings: Settings = Depends(get_settings),
) -> dict[str, Any]:
    data = payload.model_dump()
    _validate_references(settings, user["tenant_id"], session["id"], "student_groups", data)
    return _create(settings, user["tenant_id"], session["id"], "student_groups", data)


@api_router.put("/student-groups/{entity_id}", response_model=StudentGroupOut)
def update_student_group_route(
    entity_id: str,
    payload: StudentGroupUpdate,
    session: dict[str, Any] = Depends(get_current_session),
    user: dict[str, Any] = Depends(require_admin),
    settings: Settings = Depends(get_settings),
) -> dict[str, Any]:
    data = _merged_update(
        settings,
        user["tenant_id"],
        session["id"],
        "student_groups",
        entity_id,
        payload.model_dump(exclude_unset=True),
    )
    _validate_references(settings, user["tenant_id"], session["id"], "student_groups", data)
    return _update(
        settings,
        user["tenant_id"],
        session["id"],
        "student_groups",
        entity_id,
        payload.model_dump(exclude_unset=True),
    )


@api_router.delete("/student-groups/{entity_id}", response_model=DeleteResponse)
def delete_student_group_route(
    entity_id: str,
    session: dict[str, Any] = Depends(get_current_session),
    user: dict[str, Any] = Depends(require_admin),
    settings: Settings = Depends(get_settings),
) -> DeleteResponse:
    _delete(settings, user["tenant_id"], session["id"], "student_groups", entity_id)
    return DeleteResponse(deleted=entity_id)


@api_router.get("/backlog-students", response_model=list[BacklogStudentOut])
def list_backlog_students_route(
    session: dict[str, Any] = Depends(get_current_session),
    user: dict[str, Any] = Depends(get_current_user),
    settings: Settings = Depends(get_settings),
) -> list[dict[str, Any]]:
    return list_entities(settings, user["tenant_id"], "backlog_students", session["id"])


@api_router.post("/backlog-students", response_model=BacklogStudentOut, status_code=status.HTTP_201_CREATED)
def create_backlog_student_route(
    payload: BacklogStudentCreate,
    session: dict[str, Any] = Depends(get_current_session),
    user: dict[str, Any] = Depends(require_admin),
    settings: Settings = Depends(get_settings),
) -> dict[str, Any]:
    data = payload.model_dump()
    _validate_references(settings, user["tenant_id"], session["id"], "backlog_students", data)
    return _create(settings, user["tenant_id"], session["id"], "backlog_students", data)


@api_router.put("/backlog-students/{entity_id}", response_model=BacklogStudentOut)
def update_backlog_student_route(
    entity_id: str,
    payload: BacklogStudentUpdate,
    session: dict[str, Any] = Depends(get_current_session),
    user: dict[str, Any] = Depends(require_admin),
    settings: Settings = Depends(get_settings),
) -> dict[str, Any]:
    data = _merged_update(
        settings,
        user["tenant_id"],
        session["id"],
        "backlog_students",
        entity_id,
        payload.model_dump(exclude_unset=True),
    )
    _validate_references(settings, user["tenant_id"], session["id"], "backlog_students", data)
    return _update(
        settings,
        user["tenant_id"],
        session["id"],
        "backlog_students",
        entity_id,
        payload.model_dump(exclude_unset=True),
    )


@api_router.delete("/backlog-students/{entity_id}", response_model=DeleteResponse)
def delete_backlog_student_route(
    entity_id: str,
    session: dict[str, Any] = Depends(get_current_session),
    user: dict[str, Any] = Depends(require_admin),
    settings: Settings = Depends(get_settings),
) -> DeleteResponse:
    _delete(settings, user["tenant_id"], session["id"], "backlog_students", entity_id)
    return DeleteResponse(deleted=entity_id)


@api_router.post("/imports/{kind}", response_model=ImportSummary)
def import_entities_route(
    kind: str,
    payload: BulkImportRequest,
    session: dict[str, Any] = Depends(get_current_session),
    user: dict[str, Any] = Depends(require_admin),
    settings: Settings = Depends(get_settings),
) -> ImportSummary:
    if kind not in IMPORT_KINDS:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Import type not found")
    try:
        normalized_rows = _normalize_import_rows(kind, payload.rows)
    except ValueError:
        raise HTTPException(status_code=422, detail="Invalid workbook row. Check required fields and values.")
    known_subjects = (
        subject_names(settings, user["tenant_id"], session["id"])
        if kind in {"faculty", "student_groups", "backlog_students"}
        else set()
    )
    known_groups = (
        group_names(settings, user["tenant_id"], session["id"])
        if kind == "backlog_students"
        else set()
    )
    for row in normalized_rows:
        _validate_references(
            settings,
            user["tenant_id"],
            session["id"],
            kind,
            row,
            known_subjects=known_subjects,
            known_groups=known_groups,
        )
    try:
        with transaction(settings):
            imported = bulk_upsert_entities(
                settings,
                user["tenant_id"],
                session["id"],
                kind,
                normalized_rows,
                mode=payload.mode,
                unique_field=_import_unique_field(kind, normalized_rows),
            )
            if kind == "faculty":
                for row in normalized_rows:
                    _sync_faculty_user(settings, user["tenant_id"], row, row.get("password"))
    except ValueError as exc:
        raise HTTPException(status_code=status.HTTP_409_CONFLICT, detail=str(exc)) from exc
    return ImportSummary(imported=imported, mode=payload.mode, session_id=session["id"])


@api_router.post("/jobs", response_model=JobOut, status_code=status.HTTP_201_CREATED)
def create_job_route(
    payload: JobCreate,
    session: dict[str, Any] = Depends(get_current_session),
    user: dict[str, Any] = Depends(require_admin),
    settings: Settings = Depends(get_settings),
    runner: JobRunner = Depends(get_runner),
) -> JobOut:
    inputs = build_engine_snapshot(
        settings,
        user["tenant_id"],
        session["id"],
        target_department_id=payload.target_department_id,
    )
    calendar = payload.schedule_config.model_dump() if payload.schedule_config else None
    inputs["schedule_config"] = calendar
    validation_errors = validate_snapshot_for_generation(inputs)
    if validation_errors:
        raise HTTPException(status_code=422, detail=validation_errors)
    job = create_job(
        settings,
        user["tenant_id"],
        session["id"],
        {
            "inputs": inputs,
            "timeout_seconds": payload.timeout_seconds,
            "comfort_config": payload.comfort_config,
            "schedule_config": calendar,
        },
        target_department_id=payload.target_department_id,
    )
    runner.enqueue(job["id"])
    return _job_out(job)


@api_router.get("/jobs", response_model=list[JobOut])
def list_jobs_route(
    limit: int = Query(default=10, ge=1, le=100),
    department_id: str | None = Query(default=None),
    session: dict[str, Any] = Depends(get_current_session),
    user: dict[str, Any] = Depends(get_current_user),
    settings: Settings = Depends(get_settings),
) -> list[JobOut]:
    jobs = list_jobs(
        settings,
        user["tenant_id"],
        session["id"],
        limit=limit,
        department_id=department_id,
    )
    return [_job_out(job) for job in jobs]


@api_router.get("/jobs/{job_id}", response_model=JobOut)
def get_job_route(
    job_id: str,
    session: dict[str, Any] = Depends(get_current_session),
    user: dict[str, Any] = Depends(get_current_user),
    settings: Settings = Depends(get_settings),
) -> JobOut:
    return _job_out(_get_job_or_404(settings, user["tenant_id"], session["id"], job_id))


@api_router.get("/jobs/{job_id}/timetable")
def get_timetable_route(
    job_id: str,
    session: dict[str, Any] = Depends(get_current_session),
    user: dict[str, Any] = Depends(get_current_user),
    settings: Settings = Depends(get_settings),
) -> list[dict[str, Any]]:
    job = _get_job_or_404(settings, user["tenant_id"], session["id"], job_id)
    if job["solution"] is None:
        raise HTTPException(status_code=status.HTTP_409_CONFLICT, detail="Timetable is not ready")
    if user["role"] == "FACULTY":
        return [entry for entry in job["solution"] if entry.get("faculty") == user["full_name"]]
    return job["solution"]


@api_router.get("/jobs/{job_id}/analytics")
def get_analytics_route(
    job_id: str,
    session: dict[str, Any] = Depends(get_current_session),
    user: dict[str, Any] = Depends(require_admin),
    settings: Settings = Depends(get_settings),
) -> dict[str, Any]:
    job = _get_job_or_404(settings, user["tenant_id"], session["id"], job_id)
    if job["analytics"] is None:
        raise HTTPException(status_code=status.HTTP_409_CONFLICT, detail="Analytics are not ready")
    return job["analytics"]


@api_router.get("/jobs/{job_id}/logs")
def get_job_logs_route(
    job_id: str,
    user: dict[str, Any] = Depends(require_admin),
    session: dict[str, Any] = Depends(get_current_session),
    settings: Settings = Depends(get_settings),
) -> dict[str, str]:
    job = _get_job_or_404(settings, user["tenant_id"], session["id"], job_id)
    
    # Try reading from file first
    from .database import ensure_output_root
    log_path = ensure_output_root(settings) / job_id / "solver.log"
    if log_path.exists():
        try:
            with open(log_path, "r", encoding="utf-8") as f:
                # Read last ~10000 characters
                f.seek(0, 2) # go to end
                file_size = f.tell()
                f.seek(max(file_size - 10000, 0))
                logs = f.read()
                return {"logs": logs}
        except Exception:
            pass # fallback to db

    # Fallback to database logs_excerpt if file not found (e.g. older jobs)
    job_full = get_job(settings, user["tenant_id"], job_id, session_id=session["id"])
    if job_full and job_full.get("logs"):
        return {"logs": job_full["logs"][-10000:]}
    
    return {"logs": "Waiting for solver output..."}

@api_router.get("/jobs/{job_id}/export")
def export_job_route(
    job_id: str,
    session: dict[str, Any] = Depends(get_current_session),
    user: dict[str, Any] = Depends(require_admin),
    settings: Settings = Depends(get_settings),
) -> FileResponse:
    job = _get_job_or_404(settings, user["tenant_id"], session["id"], job_id)
    output_path = Path(job["output_xlsx_path"] or "")
    if not output_path.exists():
        raise HTTPException(status_code=status.HTTP_409_CONFLICT, detail="Excel export is not ready")
    return FileResponse(
        output_path,
        media_type="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
        filename="timetable.xlsx",
    )


def _issue_token_pair(settings: Settings, user: dict[str, Any]) -> TokenPair:
    access_token, _, _ = create_token(
        settings=settings,
        user_id=user["id"],
        tenant_id=user["tenant_id"],
        role=user["role"],
        token_type="access",
        expires_delta=timedelta(minutes=settings.access_token_minutes),
    )
    refresh_token, _, refresh_expires = create_token(
        settings=settings,
        user_id=user["id"],
        tenant_id=user["tenant_id"],
        role=user["role"],
        token_type="refresh",
        expires_delta=timedelta(days=settings.refresh_token_days),
    )
    insert_refresh_token(
        settings,
        tenant_id=user["tenant_id"],
        user_id=user["id"],
        token_hash=hash_token(refresh_token),
        expires_at=refresh_expires.isoformat(timespec="seconds"),
    )
    return TokenPair(
        access_token=access_token,
        refresh_token=refresh_token,
        role=user["role"],
        tenant_id=user["tenant_id"],
    )


def _create(
    settings: Settings,
    tenant_id: str,
    session_id: str,
    kind: str,
    payload: dict[str, Any],
) -> dict[str, Any]:
    try:
        return create_entity(settings, tenant_id, session_id, kind, payload)
    except ValueError as exc:
        raise HTTPException(status_code=status.HTTP_409_CONFLICT, detail=str(exc)) from exc


def _update(
    settings: Settings,
    tenant_id: str,
    session_id: str,
    kind: str,
    entity_id: str,
    payload: dict[str, Any],
) -> dict[str, Any]:
    try:
        return update_entity(settings, tenant_id, session_id, kind, entity_id, payload)
    except LookupError as exc:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail=f"{kind} not found") from exc
    except ValueError as exc:
        raise HTTPException(status_code=status.HTTP_409_CONFLICT, detail=str(exc)) from exc


def _delete(settings: Settings, tenant_id: str, session_id: str, kind: str, entity_id: str) -> None:
    try:
        delete_entity(settings, tenant_id, session_id, kind, entity_id)
    except LookupError as exc:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail=f"{kind} not found") from exc


def _merged_update(
    settings: Settings,
    tenant_id: str,
    session_id: str,
    kind: str,
    entity_id: str,
    payload: dict[str, Any],
) -> dict[str, Any]:
    current = get_entity(settings, tenant_id, kind, session_id, entity_id)
    if current is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail=f"{kind} not found")
    merged = {**current, **payload}
    merged.pop("id", None)
    merged.pop("tenant_id", None)
    merged.pop("session_id", None)
    return merged


def _validate_references(
    settings: Settings,
    tenant_id: str,
    session_id: str,
    kind: str,
    payload: dict[str, Any],
    *,
    known_subjects: set[str] | None = None,
    known_groups: set[str] | None = None,
) -> None:
    subjects = (
        known_subjects
        if known_subjects is not None
        else subject_names(settings, tenant_id, session_id)
    )
    groups = (
        known_groups
        if known_groups is not None
        else group_names(settings, tenant_id, session_id)
    )
    errors: list[str] = []
    if kind == "faculty":
        for subject in payload.get("qualified_subjects", []):
            if subject not in subjects:
                errors.append(f"Unknown qualified subject '{subject}'.")
    elif kind == "student_groups":
        for subject in payload.get("subjects", []):
            if subject not in subjects:
                errors.append(f"Unknown curriculum subject '{subject}'.")
    elif kind == "backlog_students":
        if payload.get("current_group") not in groups:
            errors.append(f"Unknown current group '{payload.get('current_group')}'.")
        for item in payload.get("backlogs", []):
            if item.get("subject") not in subjects:
                errors.append(f"Unknown backlog subject '{item.get('subject')}'.")
            target_group = item.get("target_group")
            if target_group and target_group not in groups:
                errors.append(f"Unknown target group '{target_group}'.")
    if errors:
        raise HTTPException(status_code=422, detail=errors)


def _get_job_or_404(
    settings: Settings,
    tenant_id: str,
    session_id: str,
    job_id: str,
) -> dict[str, Any]:
    job = get_job(settings, tenant_id, job_id, session_id=session_id)
    if job is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Job not found")
    return job


def _job_out(job: dict[str, Any]) -> JobOut:
    logs = job.get("logs")
    output_path = Path(job["output_xlsx_path"]) if job.get("output_xlsx_path") else None
    config = job.get("config_snapshot") or {}
    return JobOut(
        id=job["id"],
        tenant_id=job["tenant_id"],
        session_id=job["session_id"],
        status=job["status"],
        created_at=job["created_at"],
        started_at=job.get("started_at"),
        completed_at=job.get("completed_at"),
        solver_stats=job.get("solver_stats"),
        error_message=job.get("error_message"),
        warning_count=job.get("warning_count", len(job.get("warnings") or [])),
        export_available=bool(output_path and output_path.exists()),
        logs_excerpt=logs[-4000:] if logs else None,
        schedule_config=job.get("schedule_config") or config.get("schedule_config"),
        target_department_id=job.get("target_department_id"),
    )


def _normalize_import_rows(kind: str, rows: list[dict[str, Any]]) -> list[dict[str, Any]]:
    if kind == "subjects":
        return [SubjectCreate.model_validate(row).model_dump() for row in rows]
    if kind == "faculty":
        normalized: list[dict[str, Any]] = []
        for row in rows:
            item = dict(row)
            if isinstance(item.get("qualified_subjects"), str):
                item["qualified_subjects"] = _split_csv(item["qualified_subjects"])
            if isinstance(item.get("departments"), str):
                item["departments"] = _split_csv(item["departments"])
            normalized.append(FacultyCreate.model_validate(item).model_dump())
        return normalized
    if kind == "rooms":
        normalized = []
        for row in rows:
            item = dict(row)
            if isinstance(item.get("departments"), str):
                item["departments"] = _split_csv(item["departments"])
            normalized.append(RoomCreate.model_validate(item).model_dump())
        return normalized
    if kind == "student_groups":
        normalized = []
        for row in rows:
            item = dict(row)
            if isinstance(item.get("subjects"), str):
                item["subjects"] = _split_csv(item["subjects"])
            normalized.append(StudentGroupCreate.model_validate(item).model_dump())
        return normalized
    if kind == "backlog_students":
        return [BacklogStudentCreate.model_validate(row).model_dump() for row in rows]
    raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Import type not found")


def _import_unique_field(kind: str, rows: list[dict[str, Any]]) -> str | None:
    if kind != "backlog_students":
        return "name" if kind != "rooms" else "name"
    has_enrollment = all(row.get("enrollment_no") for row in rows)
    return "enrollment_no" if has_enrollment else "name"


def _split_csv(value: str) -> list[str]:
    return [part.strip() for part in value.split(",") if part.strip()]


def _sync_faculty_user(settings: Settings, tenant_id: str, faculty: dict[str, Any], password: str | None) -> None:
    email = (faculty.get("email") or "").strip().lower()
    if not email:
        return
    with connect(settings) as conn:
        user = conn.execute("SELECT id, role FROM users WHERE tenant_id = ? AND email = ?", (tenant_id, email)).fetchone()
        if user and user["role"] != "FACULTY":
            raise HTTPException(status_code=409, detail="This email belongs to another account type.")
        if password:
            upsert_user(settings, user_id=user["id"] if user else f"faculty-{tenant_id}-{email}",
                        tenant_id=tenant_id, email=email, password_hash=hash_password(password),
                        role="FACULTY", full_name=faculty["name"])
            if user:
                conn.execute("UPDATE refresh_tokens SET revoked_at = ? WHERE user_id = ?", (utc_now_dt().isoformat(), user["id"]))
        elif user:
            conn.execute("UPDATE users SET full_name = ? WHERE id = ?", (faculty["name"], user["id"]))
