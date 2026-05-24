from __future__ import annotations

import sqlite3
from contextlib import contextmanager
from datetime import datetime, timezone
from pathlib import Path
from typing import Iterator

from .config import Settings


SESSION_SCOPED_TABLES = {
    "subjects": {
        "create_sql": """
            CREATE TABLE subjects (
                id TEXT PRIMARY KEY,
                tenant_id TEXT NOT NULL REFERENCES tenants(id) ON DELETE CASCADE,
                session_id TEXT,
                department_id TEXT,
                name TEXT NOT NULL,
                credits INTEGER NOT NULL,
                lab_credits INTEGER NOT NULL,
                course_type TEXT NOT NULL,
                semester TEXT,
                created_at TEXT NOT NULL,
                updated_at TEXT NOT NULL
            )
        """,
        "copy_columns": [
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
        "legacy_unique": ("tenant_id", "name"),
        "index_sql": [
            """
            CREATE UNIQUE INDEX IF NOT EXISTS idx_subjects_tenant_session_name
            ON subjects (tenant_id, session_id, name)
            """
        ],
    },
    "faculty": {
        "create_sql": """
            CREATE TABLE faculty (
                id TEXT PRIMARY KEY,
                tenant_id TEXT NOT NULL REFERENCES tenants(id) ON DELETE CASCADE,
                session_id TEXT,
                name TEXT NOT NULL,
                designation TEXT NOT NULL,
                email TEXT,
                qualified_subjects_json TEXT NOT NULL,
                departments_json TEXT NOT NULL DEFAULT '[]',
                blocked_slots_json TEXT NOT NULL DEFAULT '[]',
                reserved_internship_hours INTEGER NOT NULL DEFAULT 1,
                reserved_project_hours INTEGER NOT NULL DEFAULT 1,
                max_hours INTEGER,
                max_hours_per_day INTEGER DEFAULT 4,
                created_at TEXT NOT NULL,
                updated_at TEXT NOT NULL
            )
        """,
        "copy_columns": [
            "id",
            "tenant_id",
            "session_id",
            "name",
            "designation",
            "email",
            "qualified_subjects_json",
            "blocked_slots_json",
            "reserved_internship_hours",
            "reserved_project_hours",
            "max_hours",
            "max_hours_per_day",
            "created_at",
            "updated_at",
        ],
        "legacy_unique": ("tenant_id", "name"),
        "index_sql": [
            """
            CREATE UNIQUE INDEX IF NOT EXISTS idx_faculty_tenant_session_name
            ON faculty (tenant_id, session_id, name)
            """
        ],
    },
    "rooms": {
        "create_sql": """
            CREATE TABLE rooms (
                id TEXT PRIMARY KEY,
                tenant_id TEXT NOT NULL REFERENCES tenants(id) ON DELETE CASCADE,
                session_id TEXT,
                name TEXT NOT NULL,
                room_type TEXT NOT NULL,
                capacity INTEGER NOT NULL,
                building TEXT,
                floor TEXT,
                departments_json TEXT NOT NULL DEFAULT '[]',
                created_at TEXT NOT NULL,
                updated_at TEXT NOT NULL
            )
        """,
        "copy_columns": [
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
        "legacy_unique": ("tenant_id", "name"),
        "index_sql": [
            """
            CREATE UNIQUE INDEX IF NOT EXISTS idx_rooms_tenant_session_name
            ON rooms (tenant_id, session_id, name)
            """
        ],
    },
    "student_groups": {
        "create_sql": """
            CREATE TABLE student_groups (
                id TEXT PRIMARY KEY,
                tenant_id TEXT NOT NULL REFERENCES tenants(id) ON DELETE CASCADE,
                session_id TEXT,
                department_id TEXT,
                name TEXT NOT NULL,
                program TEXT NOT NULL,
                year INTEGER,
                size INTEGER NOT NULL,
                num_batches INTEGER NOT NULL,
                subjects_json TEXT NOT NULL,
                created_at TEXT NOT NULL,
                updated_at TEXT NOT NULL
            )
        """,
        "copy_columns": [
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
        "legacy_unique": ("tenant_id", "name"),
        "index_sql": [
            """
            CREATE UNIQUE INDEX IF NOT EXISTS idx_student_groups_tenant_session_name
            ON student_groups (tenant_id, session_id, name)
            """
        ],
    },
    "backlog_students": {
        "create_sql": """
            CREATE TABLE backlog_students (
                id TEXT PRIMARY KEY,
                tenant_id TEXT NOT NULL REFERENCES tenants(id) ON DELETE CASCADE,
                session_id TEXT,
                enrollment_no TEXT,
                name TEXT NOT NULL,
                current_group TEXT NOT NULL,
                current_batch TEXT,
                backlogs_json TEXT NOT NULL,
                created_at TEXT NOT NULL,
                updated_at TEXT NOT NULL
            )
        """,
        "copy_columns": [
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
        "legacy_unique": ("tenant_id", "enrollment_no"),
        "index_sql": [
            """
            CREATE UNIQUE INDEX IF NOT EXISTS idx_backlog_students_session_identity
            ON backlog_students (
                tenant_id,
                session_id,
                COALESCE(enrollment_no, ''),
                name,
                current_group,
                COALESCE(current_batch, '')
            )
            """
        ],
    },
}


def utc_now() -> str:
    return datetime.now(timezone.utc).isoformat(timespec="seconds")


def row_to_dict(row: sqlite3.Row | None) -> dict | None:
    return dict(row) if row is not None else None


@contextmanager
def connect(settings: Settings) -> Iterator[sqlite3.Connection]:
    settings.database_path.parent.mkdir(parents=True, exist_ok=True)
    conn = sqlite3.connect(settings.database_path)
    conn.row_factory = sqlite3.Row
    conn.execute("PRAGMA foreign_keys = ON")
    conn.execute("PRAGMA journal_mode = WAL")
    try:
        yield conn
        conn.commit()
    except Exception:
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
                status TEXT NOT NULL DEFAULT 'inactive',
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

            CREATE TABLE IF NOT EXISTS departments (
                id TEXT PRIMARY KEY,
                tenant_id TEXT NOT NULL REFERENCES tenants(id) ON DELETE CASCADE,
                name TEXT NOT NULL,
                code TEXT NOT NULL,
                created_at TEXT NOT NULL,
                updated_at TEXT NOT NULL,
                UNIQUE(tenant_id, code)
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
                session_id TEXT,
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
                session_id TEXT,
                name TEXT NOT NULL,
                designation TEXT NOT NULL,
                email TEXT,
                qualified_subjects_json TEXT NOT NULL,
                reserved_internship_hours INTEGER NOT NULL DEFAULT 1,
                reserved_project_hours INTEGER NOT NULL DEFAULT 1,
                max_hours INTEGER,
                max_hours_per_day INTEGER DEFAULT 4,
                created_at TEXT NOT NULL,
                updated_at TEXT NOT NULL
            );

            CREATE TABLE IF NOT EXISTS rooms (
                id TEXT PRIMARY KEY,
                tenant_id TEXT NOT NULL REFERENCES tenants(id) ON DELETE CASCADE,
                session_id TEXT,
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
                session_id TEXT,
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
                session_id TEXT,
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
                session_id TEXT,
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

            CREATE TABLE IF NOT EXISTS faculty_swaps (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                job_id TEXT,
                original_faculty TEXT,
                substitute_faculty TEXT,
                subject TEXT,
                group_name TEXT,
                day INTEGER,
                slot INTEGER,
                reason TEXT,
                created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
            );
            """
        )
        _ensure_column(conn, "subjects", "session_id", "TEXT")
        _ensure_column(conn, "subjects", "department_id", "TEXT")
        _ensure_column(conn, "faculty", "session_id", "TEXT")
        _ensure_column(conn, "faculty", "email", "TEXT")
        _ensure_column(conn, "faculty", "departments_json", "TEXT NOT NULL DEFAULT '[]'")
        _ensure_column(conn, "rooms", "session_id", "TEXT")
        _ensure_column(conn, "rooms", "departments_json", "TEXT NOT NULL DEFAULT '[]'")
        _ensure_column(conn, "student_groups", "session_id", "TEXT")
        _ensure_column(conn, "student_groups", "department_id", "TEXT")
        _ensure_column(conn, "backlog_students", "session_id", "TEXT")
        _ensure_column(conn, "timetable_jobs", "session_id", "TEXT")
        _ensure_column(conn, "timetable_jobs", "target_department_id", "TEXT")
        _ensure_column(conn, "timetable_jobs", "infeasibility_reason", "TEXT")
        _ensure_column(conn, "faculty", "blocked_slots_json", "TEXT NOT NULL DEFAULT '[]'")
        _ensure_column(conn, "faculty", "max_hours_per_day", "INTEGER DEFAULT 4")
        _ensure_column(conn, "academic_sessions", "status", "TEXT NOT NULL DEFAULT 'inactive'")
        _ensure_session_scoped_uniqueness(conn)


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


def _ensure_session_scoped_uniqueness(conn: sqlite3.Connection) -> None:
    for table_name, spec in SESSION_SCOPED_TABLES.items():
        if _has_unique_index(conn, table_name, spec["legacy_unique"]):
            # Older databases scoped names only by tenant, so a new academic session could not
            # reuse the same subject/faculty/room/group identifiers. Rebuild the table once so
            # each session becomes an isolated workspace instead of leaking conflicts across terms.
            _rebuild_table(conn, table_name, spec["create_sql"], spec["copy_columns"])
        for index_sql in spec["index_sql"]:
            conn.execute(index_sql)


def _has_unique_index(
    conn: sqlite3.Connection,
    table_name: str,
    expected_columns: tuple[str, ...],
) -> bool:
    for index_row in conn.execute(f"PRAGMA index_list({table_name})").fetchall():
        if not index_row["unique"]:
            continue
        columns = tuple(
            column_row["name"]
            for column_row in conn.execute(f"PRAGMA index_info({index_row['name']})").fetchall()
        )
        if columns == expected_columns:
            return True
    return False


def _rebuild_table(
    conn: sqlite3.Connection,
    table_name: str,
    create_sql: str,
    copy_columns: list[str],
) -> None:
    legacy_name = f"{table_name}__legacy"
    conn.execute(f"ALTER TABLE {table_name} RENAME TO {legacy_name}")
    conn.execute(create_sql)
    column_list = ", ".join(copy_columns)
    conn.execute(
        f"""
        INSERT INTO {table_name} ({column_list})
        SELECT {column_list}
        FROM {legacy_name}
        """
    )
    conn.execute(f"DROP TABLE {legacy_name}")
