from __future__ import annotations

import sqlite3
import uuid
from contextlib import contextmanager
from datetime import datetime, timezone
from pathlib import Path
from typing import Iterator

from .config import Settings

SQLITE_TIMEOUT_SECONDS = 10.0

ENTITY_TABLE_DEFINITIONS = {
    "subjects": """
        CREATE TABLE subjects (
            id TEXT PRIMARY KEY,
            tenant_id TEXT NOT NULL REFERENCES tenants(id) ON DELETE CASCADE,
            session_id TEXT REFERENCES academic_sessions(id) ON DELETE CASCADE,
            name TEXT NOT NULL,
            credits INTEGER NOT NULL,
            lab_credits INTEGER NOT NULL,
            course_type TEXT NOT NULL,
            semester TEXT,
            created_at TEXT NOT NULL,
            updated_at TEXT NOT NULL
        );
    """,
    "faculty": """
        CREATE TABLE faculty (
            id TEXT PRIMARY KEY,
            tenant_id TEXT NOT NULL REFERENCES tenants(id) ON DELETE CASCADE,
            session_id TEXT REFERENCES academic_sessions(id) ON DELETE CASCADE,
            name TEXT NOT NULL,
            designation TEXT NOT NULL,
            email TEXT,
            qualified_subjects_json TEXT NOT NULL,
            reserved_internship_hours INTEGER NOT NULL DEFAULT 1,
            reserved_project_hours INTEGER NOT NULL DEFAULT 1,
            max_hours INTEGER,
            created_at TEXT NOT NULL,
            updated_at TEXT NOT NULL
        );
    """,
    "rooms": """
        CREATE TABLE rooms (
            id TEXT PRIMARY KEY,
            tenant_id TEXT NOT NULL REFERENCES tenants(id) ON DELETE CASCADE,
            session_id TEXT REFERENCES academic_sessions(id) ON DELETE CASCADE,
            name TEXT NOT NULL,
            room_type TEXT NOT NULL,
            capacity INTEGER NOT NULL,
            building TEXT,
            floor TEXT,
            created_at TEXT NOT NULL,
            updated_at TEXT NOT NULL
        );
    """,
    "student_groups": """
        CREATE TABLE student_groups (
            id TEXT PRIMARY KEY,
            tenant_id TEXT NOT NULL REFERENCES tenants(id) ON DELETE CASCADE,
            session_id TEXT REFERENCES academic_sessions(id) ON DELETE CASCADE,
            name TEXT NOT NULL,
            program TEXT NOT NULL,
            year INTEGER,
            size INTEGER NOT NULL,
            num_batches INTEGER NOT NULL,
            subjects_json TEXT NOT NULL,
            created_at TEXT NOT NULL,
            updated_at TEXT NOT NULL
        );
    """,
    "backlog_students": """
        CREATE TABLE backlog_students (
            id TEXT PRIMARY KEY,
            tenant_id TEXT NOT NULL REFERENCES tenants(id) ON DELETE CASCADE,
            session_id TEXT REFERENCES academic_sessions(id) ON DELETE CASCADE,
            enrollment_no TEXT,
            name TEXT NOT NULL,
            current_group TEXT NOT NULL,
            current_batch TEXT,
            backlogs_json TEXT NOT NULL,
            created_at TEXT NOT NULL,
            updated_at TEXT NOT NULL
        );
    """,
}

ENTITY_COPY_COLUMNS = {
    "subjects": [
        "id",
        "tenant_id",
        "session_id",
        "name",
        "credits",
        "lab_credits",
        "course_type",
        "semester",
        "created_at",
        "updated_at",
    ],
    "faculty": [
        "id",
        "tenant_id",
        "session_id",
        "name",
        "designation",
        "email",
        "qualified_subjects_json",
        "reserved_internship_hours",
        "reserved_project_hours",
        "max_hours",
        "created_at",
        "updated_at",
    ],
    "rooms": [
        "id",
        "tenant_id",
        "session_id",
        "name",
        "room_type",
        "capacity",
        "building",
        "floor",
        "created_at",
        "updated_at",
    ],
    "student_groups": [
        "id",
        "tenant_id",
        "session_id",
        "name",
        "program",
        "year",
        "size",
        "num_batches",
        "subjects_json",
        "created_at",
        "updated_at",
    ],
    "backlog_students": [
        "id",
        "tenant_id",
        "session_id",
        "enrollment_no",
        "name",
        "current_group",
        "current_batch",
        "backlogs_json",
        "created_at",
        "updated_at",
    ],
}

LEGACY_ENTITY_UNIQUE_MARKERS = {
    "subjects": "unique(tenant_id,name)",
    "faculty": "unique(tenant_id,name)",
    "rooms": "unique(tenant_id,name)",
    "student_groups": "unique(tenant_id,name)",
    "backlog_students": "unique(tenant_id,enrollment_no)",
}


def utc_now() -> str:
    return datetime.now(timezone.utc).isoformat(timespec="seconds")


def row_to_dict(row: sqlite3.Row | None) -> dict | None:
    return dict(row) if row is not None else None


@contextmanager
def connect(settings: Settings) -> Iterator[sqlite3.Connection]:
    settings.database_path.parent.mkdir(parents=True, exist_ok=True)
    conn = sqlite3.connect(settings.database_path, timeout=SQLITE_TIMEOUT_SECONDS)
    conn.row_factory = sqlite3.Row
    _configure_connection(conn)
    try:
        yield conn
        if conn.in_transaction:
            conn.commit()
    except Exception:
        if conn.in_transaction:
            conn.rollback()
        raise
    finally:
        conn.close()


def init_db(settings: Settings) -> None:
    with connect(settings) as conn:
        conn.executescript(
            """
            CREATE TABLE IF NOT EXISTS tenants (
                id TEXT PRIMARY KEY,
                college_name TEXT NOT NULL,
                domain TEXT UNIQUE,
                plan TEXT NOT NULL DEFAULT 'starter',
                is_active INTEGER NOT NULL DEFAULT 1,
                created_at TEXT NOT NULL
            );

            CREATE TABLE IF NOT EXISTS academic_sessions (
                id TEXT PRIMARY KEY,
                tenant_id TEXT NOT NULL REFERENCES tenants(id) ON DELETE CASCADE,
                name TEXT NOT NULL,
                term TEXT NOT NULL,
                academic_year TEXT NOT NULL,
                is_active INTEGER NOT NULL DEFAULT 0,
                created_at TEXT NOT NULL,
                updated_at TEXT NOT NULL,
                UNIQUE(tenant_id, name)
            );

            CREATE TABLE IF NOT EXISTS users (
                id TEXT PRIMARY KEY,
                tenant_id TEXT NOT NULL REFERENCES tenants(id) ON DELETE CASCADE,
                email TEXT NOT NULL,
                password_hash TEXT NOT NULL,
                role TEXT NOT NULL,
                full_name TEXT NOT NULL,
                is_active INTEGER NOT NULL DEFAULT 1,
                created_at TEXT NOT NULL,
                UNIQUE(tenant_id, email)
            );

            CREATE TABLE IF NOT EXISTS refresh_tokens (
                id TEXT PRIMARY KEY,
                tenant_id TEXT NOT NULL REFERENCES tenants(id) ON DELETE CASCADE,
                user_id TEXT NOT NULL REFERENCES users(id) ON DELETE CASCADE,
                token_hash TEXT NOT NULL UNIQUE,
                expires_at TEXT NOT NULL,
                revoked_at TEXT,
                created_at TEXT NOT NULL
            );

            CREATE TABLE IF NOT EXISTS programs (
                id TEXT PRIMARY KEY,
                tenant_id TEXT NOT NULL REFERENCES tenants(id) ON DELETE CASCADE,
                name TEXT NOT NULL,
                program_type TEXT NOT NULL,
                duration INTEGER NOT NULL,
                created_at TEXT NOT NULL,
                updated_at TEXT NOT NULL,
                UNIQUE(tenant_id, name)
            );

            CREATE TABLE IF NOT EXISTS subjects (
                id TEXT PRIMARY KEY,
                tenant_id TEXT NOT NULL REFERENCES tenants(id) ON DELETE CASCADE,
                session_id TEXT REFERENCES academic_sessions(id) ON DELETE CASCADE,
                name TEXT NOT NULL,
                credits INTEGER NOT NULL,
                lab_credits INTEGER NOT NULL,
                course_type TEXT NOT NULL,
                semester TEXT,
                created_at TEXT NOT NULL,
                updated_at TEXT NOT NULL
            );

            CREATE TABLE IF NOT EXISTS faculty (
                id TEXT PRIMARY KEY,
                tenant_id TEXT NOT NULL REFERENCES tenants(id) ON DELETE CASCADE,
                session_id TEXT REFERENCES academic_sessions(id) ON DELETE CASCADE,
                name TEXT NOT NULL,
                designation TEXT NOT NULL,
                email TEXT,
                qualified_subjects_json TEXT NOT NULL,
                reserved_internship_hours INTEGER NOT NULL DEFAULT 1,
                reserved_project_hours INTEGER NOT NULL DEFAULT 1,
                max_hours INTEGER,
                created_at TEXT NOT NULL,
                updated_at TEXT NOT NULL
            );

            CREATE TABLE IF NOT EXISTS rooms (
                id TEXT PRIMARY KEY,
                tenant_id TEXT NOT NULL REFERENCES tenants(id) ON DELETE CASCADE,
                session_id TEXT REFERENCES academic_sessions(id) ON DELETE CASCADE,
                name TEXT NOT NULL,
                room_type TEXT NOT NULL,
                capacity INTEGER NOT NULL,
                building TEXT,
                floor TEXT,
                created_at TEXT NOT NULL,
                updated_at TEXT NOT NULL
            );

            CREATE TABLE IF NOT EXISTS student_groups (
                id TEXT PRIMARY KEY,
                tenant_id TEXT NOT NULL REFERENCES tenants(id) ON DELETE CASCADE,
                session_id TEXT REFERENCES academic_sessions(id) ON DELETE CASCADE,
                name TEXT NOT NULL,
                program TEXT NOT NULL,
                year INTEGER,
                size INTEGER NOT NULL,
                num_batches INTEGER NOT NULL,
                subjects_json TEXT NOT NULL,
                created_at TEXT NOT NULL,
                updated_at TEXT NOT NULL
            );

            CREATE TABLE IF NOT EXISTS backlog_students (
                id TEXT PRIMARY KEY,
                tenant_id TEXT NOT NULL REFERENCES tenants(id) ON DELETE CASCADE,
                session_id TEXT REFERENCES academic_sessions(id) ON DELETE CASCADE,
                enrollment_no TEXT,
                name TEXT NOT NULL,
                current_group TEXT NOT NULL,
                current_batch TEXT,
                backlogs_json TEXT NOT NULL,
                created_at TEXT NOT NULL,
                updated_at TEXT NOT NULL
            );

            CREATE TABLE IF NOT EXISTS timetable_jobs (
                id TEXT PRIMARY KEY,
                tenant_id TEXT NOT NULL REFERENCES tenants(id) ON DELETE CASCADE,
                session_id TEXT REFERENCES academic_sessions(id) ON DELETE CASCADE,
                status TEXT NOT NULL,
                config_snapshot_json TEXT NOT NULL,
                solution_json TEXT,
                solver_stats_json TEXT,
                analytics_json TEXT,
                logs TEXT,
                error_message TEXT,
                warnings_json TEXT,
                output_xlsx_path TEXT,
                output_json_path TEXT,
                created_at TEXT NOT NULL,
                started_at TEXT,
                completed_at TEXT
            );
            """
        )
        _ensure_column(conn, "subjects", "session_id", "TEXT")
        _ensure_column(conn, "faculty", "session_id", "TEXT")
        _ensure_column(conn, "faculty", "email", "TEXT")
        _ensure_column(conn, "rooms", "session_id", "TEXT")
        _ensure_column(conn, "student_groups", "session_id", "TEXT")
        _ensure_column(conn, "backlog_students", "session_id", "TEXT")
        _ensure_column(conn, "timetable_jobs", "session_id", "TEXT")
        _migrate_legacy_entity_uniqueness(conn)
        _create_indexes(conn)
        conn.execute("PRAGMA optimize")


def mark_running_jobs_failed(settings: Settings) -> None:
    now = utc_now()
    with connect(settings) as conn:
        conn.execute(
            """
            UPDATE timetable_jobs
            SET status = 'FAILED',
                completed_at = ?,
                error_message = COALESCE(error_message, 'API restarted while this job was running.')
            WHERE status = 'RUNNING'
            """,
            (now,),
        )


def ensure_output_root(settings: Settings) -> Path:
    settings.output_root.mkdir(parents=True, exist_ok=True)
    return settings.output_root


def _ensure_column(
    conn: sqlite3.Connection,
    table_name: str,
    column_name: str,
    column_definition: str,
) -> None:
    existing = conn.execute(f"PRAGMA table_info({table_name})").fetchall()
    if any(row["name"] == column_name for row in existing):
        return
    conn.execute(f"ALTER TABLE {table_name} ADD COLUMN {column_name} {column_definition}")


def _configure_connection(conn: sqlite3.Connection) -> None:
    conn.execute("PRAGMA foreign_keys = ON")
    conn.execute("PRAGMA journal_mode = WAL")
    conn.execute("PRAGMA synchronous = NORMAL")
    conn.execute(f"PRAGMA busy_timeout = {int(SQLITE_TIMEOUT_SECONDS * 1000)}")
    conn.execute("PRAGMA temp_store = MEMORY")


def _migrate_legacy_entity_uniqueness(conn: sqlite3.Connection) -> None:
    for table_name, marker in LEGACY_ENTITY_UNIQUE_MARKERS.items():
        row = conn.execute(
            "SELECT sql FROM sqlite_master WHERE type = 'table' AND name = ?",
            (table_name,),
        ).fetchone()
        if row is None or row["sql"] is None:
            continue
        normalized_sql = "".join(row["sql"].lower().split())
        if marker not in normalized_sql:
            continue
        _rebuild_entity_table(conn, table_name)


def _rebuild_entity_table(conn: sqlite3.Connection, table_name: str) -> None:
    legacy_name = f"_{table_name}_legacy_{uuid.uuid4().hex}"
    columns = ENTITY_COPY_COLUMNS[table_name]
    column_list = ", ".join(columns)
    conn.execute(f"ALTER TABLE {table_name} RENAME TO {legacy_name}")
    conn.executescript(ENTITY_TABLE_DEFINITIONS[table_name])
    conn.execute(
        f"""
        INSERT INTO {table_name} ({column_list})
        SELECT {column_list}
        FROM {legacy_name}
        """
    )
    conn.execute(f"DROP TABLE {legacy_name}")


def _create_indexes(conn: sqlite3.Connection) -> None:
    conn.executescript(
        """
        CREATE INDEX IF NOT EXISTS ix_users_email_active
            ON users(email, is_active);
        CREATE INDEX IF NOT EXISTS ix_users_tenant_active
            ON users(tenant_id, is_active);
        CREATE INDEX IF NOT EXISTS ix_refresh_tokens_user_active
            ON refresh_tokens(user_id, revoked_at, expires_at);
        CREATE INDEX IF NOT EXISTS ix_academic_sessions_tenant_active_updated
            ON academic_sessions(tenant_id, is_active, updated_at DESC);

        CREATE UNIQUE INDEX IF NOT EXISTS ux_subjects_tenant_session_name
            ON subjects(tenant_id, session_id, name);
        CREATE UNIQUE INDEX IF NOT EXISTS ux_faculty_tenant_session_name
            ON faculty(tenant_id, session_id, name);
        CREATE UNIQUE INDEX IF NOT EXISTS ux_rooms_tenant_session_name
            ON rooms(tenant_id, session_id, name);
        CREATE UNIQUE INDEX IF NOT EXISTS ux_student_groups_tenant_session_name
            ON student_groups(tenant_id, session_id, name);
        CREATE UNIQUE INDEX IF NOT EXISTS ux_backlog_students_tenant_session_enrollment
            ON backlog_students(tenant_id, session_id, enrollment_no)
            WHERE enrollment_no IS NOT NULL AND enrollment_no <> '';
        CREATE INDEX IF NOT EXISTS ix_backlog_students_tenant_session_name
            ON backlog_students(tenant_id, session_id, name);

        CREATE INDEX IF NOT EXISTS ix_timetable_jobs_tenant_session_created
            ON timetable_jobs(tenant_id, session_id, created_at DESC);
        CREATE INDEX IF NOT EXISTS ix_timetable_jobs_status_created
            ON timetable_jobs(status, created_at);
        """
    )
