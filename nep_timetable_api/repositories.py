from __future__ import annotations

import json
import sqlite3
import uuid
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

from .config import Settings
from .database import connect, row_to_dict, transaction, utc_now


ENTITY_SPECS = {
    "departments": {
        "table": "departments",
        "columns": ["name", "code", "lunch_break_mode", "created_at", "updated_at"],
        "json_fields": {},
        "order": "name",
        "unique_field": "code",
    },
    "subjects": {
        "table": "subjects",
        "columns": ["name", "credits", "lab_credits", "course_type", "semester", "department_id", "lab_batches"],
        "json_fields": {},
        "order": "name",
        "unique_field": "name",
    },
    "faculty": {
        "table": "faculty",
        "columns": [
            "name",
            "designation",
            "email",
            "qualified_subjects",
            "departments",
            "reserved_internship_hours",
            "reserved_project_hours",
            "max_hours",
            "max_hours_per_day",
        ],
        "json_fields": {
            "qualified_subjects": "qualified_subjects_json",
            "departments": "departments_json",
            "blocked_slots": "blocked_slots_json",
        },
        "order": "name",
        "unique_field": "name",
    },
    "rooms": {
        "table": "rooms",
        "columns": [
            "name",
            "room_type",
            "capacity",
            "building",
            "floor",
            "departments",
            "assigned_subjects",
            "assigned_groups",
            "is_oe_room",
        ],
        "json_fields": {
            "departments": "departments_json",
            "assigned_subjects": "assigned_subjects_json",
            "assigned_groups": "assigned_groups_json",
        },
        "order": "name",
        "unique_field": "name",
    },
    "student_groups": {
        "table": "student_groups",
        "columns": ["name", "program", "year", "size", "num_batches", "subjects", "department_id"],
        "json_fields": {"subjects": "subjects_json"},
        "order": "name",
        "unique_field": "name",
    },
    "backlog_students": {
        "table": "backlog_students",
        "columns": ["enrollment_no", "name", "current_group", "current_batch", "backlogs"],
        "json_fields": {"backlogs": "backlogs_json"},
        "order": "name",
        "unique_field": "enrollment_no",
    },
}


def _new_id() -> str:
    return str(uuid.uuid4())


def _loads(value: str | None, default: Any) -> Any:
    if value is None:
        return default
    return json.loads(value)


def _dumps(value: Any) -> str:
    return json.dumps(value, ensure_ascii=True, sort_keys=True)


def _spec(kind: str) -> dict[str, Any]:
    if kind not in ENTITY_SPECS:
        raise KeyError(f"unknown entity kind: {kind}")
    return ENTITY_SPECS[kind]


def _db_column(spec: dict[str, Any], column: str) -> str:
    return spec["json_fields"].get(column, column)


def _db_value(spec: dict[str, Any], column: str, value: Any) -> Any:
    if column in spec["json_fields"]:
        return _dumps(value or [])
    return value


def _row_to_entity(kind: str, row: sqlite3.Row | None) -> dict[str, Any] | None:
    if row is None:
        return None
    spec = _spec(kind)
    item = {
        "id": row["id"],
        "tenant_id": row["tenant_id"],
    }
    # Some entities (like departments) are tenant-wide and don't have a session_id
    if "session_id" in row.keys():
        item["session_id"] = row["session_id"]
        
    for column in spec["columns"]:
        db_column = _db_column(spec, column)
        value = row[db_column]
        item[column] = _loads(value, []) if column in spec["json_fields"] else value
    return item


def _row_to_session(row: sqlite3.Row | None) -> dict[str, Any] | None:
    if row is None:
        return None
    return {
        "id": row["id"],
        "tenant_id": row["tenant_id"],
        "name": row["name"],
        "term": row["term"],
        "academic_year": row["academic_year"],
        "is_active": bool(row["is_active"]),
        "status": row["status"],
        "created_at": row["created_at"],
        "updated_at": row["updated_at"],
    }


def create_tenant(settings: Settings, tenant_id: str, college_name: str, domain: str) -> None:
    now = utc_now()
    with connect(settings) as conn:
        conn.execute(
            """
            INSERT INTO tenants (id, college_name, domain, plan, is_active, created_at)
            VALUES (?, ?, ?, 'starter', 1, ?)
            ON CONFLICT(id) DO UPDATE SET
                college_name = excluded.college_name,
                domain = excluded.domain,
                is_active = 1
            """,
            (tenant_id, college_name, domain, now),
        )


def upsert_user(
    settings: Settings,
    *,
    user_id: str,
    tenant_id: str,
    email: str,
    password_hash: str,
    role: str,
    full_name: str,
) -> None:
    now = utc_now()
    with connect(settings) as conn:
        conn.execute(
            """
            INSERT INTO users (id, tenant_id, email, password_hash, role, full_name, is_active, created_at)
            VALUES (?, ?, ?, ?, ?, ?, 1, ?)
            ON CONFLICT(tenant_id, email) DO UPDATE SET
                password_hash = excluded.password_hash,
                role = excluded.role,
                full_name = excluded.full_name,
                is_active = 1
            """,
            (user_id, tenant_id, email.lower(), password_hash, role, full_name, now),
        )


def get_user_by_email(settings: Settings, email: str) -> dict[str, Any] | None:
    with connect(settings) as conn:
        row = conn.execute(
            """
            SELECT id, tenant_id, email, password_hash, role, full_name, is_active
            FROM users
            WHERE email = ? AND is_active = 1
            """,
            (email.lower(),),
        ).fetchone()
        return row_to_dict(row)


def get_user(settings: Settings, tenant_id: str, user_id: str) -> dict[str, Any] | None:
    with connect(settings) as conn:
        row = conn.execute(
            """
            SELECT id, tenant_id, email, role, full_name, is_active
            FROM users
            WHERE id = ? AND tenant_id = ? AND is_active = 1
            """,
            (user_id, tenant_id),
        ).fetchone()
    user = row_to_dict(row)
    if user:
        user["is_active"] = bool(user["is_active"])
    return user


def insert_refresh_token(
    settings: Settings,
    *,
    tenant_id: str,
    user_id: str,
    token_hash: str,
    expires_at: str,
) -> None:
    with connect(settings) as conn:
        conn.execute(
            """
            INSERT INTO refresh_tokens (id, tenant_id, user_id, token_hash, expires_at, created_at)
            VALUES (?, ?, ?, ?, ?, ?)
            """,
            (_new_id(), tenant_id, user_id, token_hash, expires_at, utc_now()),
        )


def get_refresh_token(settings: Settings, token_hash: str) -> dict[str, Any] | None:
    with connect(settings) as conn:
        row = conn.execute(
            """
            SELECT id, tenant_id, user_id, token_hash, expires_at, revoked_at, created_at
            FROM refresh_tokens
            WHERE token_hash = ?
            """,
            (token_hash,),
        ).fetchone()
        return row_to_dict(row)


def revoke_refresh_token(settings: Settings, token_hash: str) -> bool:
    with connect(settings) as conn:
        cursor = conn.execute(
            "UPDATE refresh_tokens SET revoked_at = ? WHERE token_hash = ?",
            (utc_now(), token_hash),
        )
    return cursor.rowcount > 0


def list_academic_sessions(settings: Settings, tenant_id: str) -> list[dict[str, Any]]:
    with connect(settings) as conn:
        rows = conn.execute(
            """
            SELECT *
            FROM academic_sessions
            WHERE tenant_id = ?
            ORDER BY is_active DESC, datetime(created_at) DESC, created_at DESC
            """,
            (tenant_id,),
        ).fetchall()
    return [_row_to_session(row) for row in rows if row is not None]


def get_academic_session(
    settings: Settings,
    tenant_id: str,
    session_id: str,
) -> dict[str, Any] | None:
    with connect(settings) as conn:
        row = conn.execute(
            "SELECT * FROM academic_sessions WHERE tenant_id = ? AND id = ?",
            (tenant_id, session_id),
        ).fetchone()
    return _row_to_session(row)


def get_active_session(settings: Settings, tenant_id: str) -> dict[str, Any] | None:
    with connect(settings) as conn:
        row = conn.execute(
            """
            SELECT *
            FROM academic_sessions
            WHERE tenant_id = ? AND is_active = 1 AND status = 'active'
            ORDER BY datetime(updated_at) DESC, updated_at DESC
            LIMIT 1
            """,
            (tenant_id,),
        ).fetchone()
    return _row_to_session(row)


def get_unique_active_session(settings: Settings, tenant_id: str) -> dict[str, Any]:
    """
    Fetches the active session and enforces business rules:
    - Must have exactly one session where is_active=1 and status='active'.
    """
    with connect(settings) as conn:
        rows = conn.execute(
            """
            SELECT *
            FROM academic_sessions
            WHERE tenant_id = ? AND is_active = 1 AND status = 'active'
            """,
            (tenant_id,),
        ).fetchall()
        
    if not rows:
        raise ValueError("No active academic session found. Please activate a session before generating a timetable.")
    if len(rows) > 1:
        raise ValueError("Multiple active sessions detected. Please ensure only one session is active at a time.")
    
    return _row_to_session(rows[0])


def create_academic_session(
    settings: Settings,
    tenant_id: str,
    payload: dict[str, Any],
) -> dict[str, Any]:
    session_id = _new_id()
    now = utc_now()
    is_active = bool(payload.get("is_active", True))
    with connect(settings) as conn:
        if is_active:
            conn.execute(
                "UPDATE academic_sessions SET is_active = 0, status = 'inactive', updated_at = ? WHERE tenant_id = ?",
                (now, tenant_id),
            )
        conn.execute(
            """
            INSERT INTO academic_sessions (
                id, tenant_id, name, term, academic_year, is_active, status, created_at, updated_at
            )
            VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)
            """,
            (
                session_id,
                tenant_id,
                payload["name"],
                payload.get("term", "Custom"),
                payload["academic_year"],
                1 if is_active else 0,
                "active" if is_active else "inactive",
                now,
                now,
            ),
        )
    created = get_academic_session(settings, tenant_id, session_id)
    if created is None:
        raise ValueError("created session could not be loaded")
    return created


def delete_academic_session(settings: Settings, tenant_id: str, session_id: str) -> None:
    with connect(settings) as conn:
        # Delete related data first (since we don't rely solely on cascades)
        # We delete from all session-scoped tables
        for kind, spec in ENTITY_SPECS.items():
            if kind == "departments":
                continue  # Departments are tenant-wide
            conn.execute(
                f"DELETE FROM {spec['table']} WHERE tenant_id = ? AND session_id = ?",
                (tenant_id, session_id),
            )
        
        # Delete jobs (not in ENTITY_SPECS)
        conn.execute(
            "DELETE FROM timetable_jobs WHERE tenant_id = ? AND session_id = ?",
            (tenant_id, session_id),
        )
        
        # Delete the session itself
        cursor = conn.execute(
            "DELETE FROM academic_sessions WHERE tenant_id = ? AND id = ?",
            (tenant_id, session_id),
        )
        if cursor.rowcount == 0:
            raise LookupError(session_id)


def update_academic_session(
    settings: Settings,
    tenant_id: str,
    session_id: str,
    payload: dict[str, Any],
) -> dict[str, Any]:
    current = get_academic_session(settings, tenant_id, session_id)
    if current is None:
        raise LookupError(session_id)
    merged = {**current, **payload}
    now = utc_now()
    with connect(settings) as conn:
        if merged.get("is_active"):
            conn.execute(
                """
                UPDATE academic_sessions
                SET is_active = 0, status = 'inactive', updated_at = ?
                WHERE tenant_id = ? AND id != ?
                """,
                (now, tenant_id, session_id),
            )
        conn.execute(
            """
            UPDATE academic_sessions
            SET name = ?, term = ?, academic_year = ?, is_active = ?, status = ?, updated_at = ?
            WHERE tenant_id = ? AND id = ?
            """,
            (
                merged["name"],
                merged["term"],
                merged["academic_year"],
                1 if merged.get("is_active") else 0,
                "active" if merged.get("is_active") else "inactive",
                now,
                tenant_id,
                session_id,
            ),
        )
        active = conn.execute(
            """
            SELECT id
            FROM academic_sessions
            WHERE tenant_id = ? AND is_active = 1
            LIMIT 1
            """,
            (tenant_id,),
        ).fetchone()
        if active is None:
            conn.execute(
                """
                UPDATE academic_sessions
                SET is_active = 1, status = 'active', updated_at = ?
                WHERE tenant_id = ? AND id = ?
                """,
                (now, tenant_id, session_id),
            )
    updated = get_academic_session(settings, tenant_id, session_id)
    if updated is None:
        raise LookupError(session_id)
    return updated


def backfill_sessionless_records(settings: Settings, tenant_id: str, session_id: str) -> None:
    with connect(settings) as conn:
        for table_name in [
            "subjects",
            "faculty",
            "rooms",
            "student_groups",
            "backlog_students",
            "timetable_jobs",
        ]:
            conn.execute(
                f"""
                UPDATE {table_name}
                SET session_id = ?
                WHERE tenant_id = ? AND (session_id IS NULL OR session_id = '')
                """,
                (session_id, tenant_id),
            )


def list_entities(
    settings: Settings,
    tenant_id: str,
    kind: str,
    session_id: str,
) -> list[dict[str, Any]]:
    spec = _spec(kind)
    
    # Check if table has session_id column
    with connect(settings) as conn:
        cursor = conn.execute(f"PRAGMA table_info({spec['table']})")
        columns = [row[1] for row in cursor.fetchall()]
        has_session_id = "session_id" in columns

    query = f"SELECT * FROM {spec['table']} WHERE tenant_id = ?"
    params = [tenant_id]
    if has_session_id:
        query += " AND session_id = ?"
        params.append(session_id)
    
    query += f" ORDER BY {spec['order']}"

    with connect(settings) as conn:
        rows = conn.execute(query, params).fetchall()
    return [_row_to_entity(kind, row) for row in rows if row is not None]


def get_entity(
    settings: Settings,
    tenant_id: str,
    kind: str,
    session_id: str,
    entity_id: str,
) -> dict[str, Any] | None:
    spec = _spec(kind)
    
    # Check if table has session_id column
    with connect(settings) as conn:
        cursor = conn.execute(f"PRAGMA table_info({spec['table']})")
        columns = [row[1] for row in cursor.fetchall()]
        has_session_id = "session_id" in columns

    query = f"SELECT * FROM {spec['table']} WHERE tenant_id = ?"
    params = [tenant_id]
    if has_session_id:
        query += " AND session_id = ?"
        params.append(session_id)
    
    query += " AND id = ?"
    params.append(entity_id)

    with connect(settings) as conn:
        row = conn.execute(query, params).fetchone()
    return _row_to_entity(kind, row)


def get_entity_by_field(
    settings: Settings,
    tenant_id: str,
    kind: str,
    session_id: str,
    field: str,
    value: Any,
) -> dict[str, Any] | None:
    spec = _spec(kind)
    db_field = _db_column(spec, field)
    
    # Check if table has session_id column
    with connect(settings) as conn:
        cursor = conn.execute(f"PRAGMA table_info({spec['table']})")
        columns = [row[1] for row in cursor.fetchall()]
        has_session_id = "session_id" in columns

    query = f"SELECT * FROM {spec['table']} WHERE tenant_id = ?"
    params = [tenant_id]
    if has_session_id:
        query += " AND session_id = ?"
        params.append(session_id)
    
    query += f" AND {db_field} = ?"
    params.append(value)

    with connect(settings) as conn:
        row = conn.execute(query, params).fetchone()
    return _row_to_entity(kind, row)


def create_entity(
    settings: Settings,
    tenant_id: str,
    session_id: str,
    kind: str,
    payload: dict[str, Any],
    *,
    entity_id: str | None = None,
) -> dict[str, Any]:
    spec = _spec(kind)
    now = utc_now()
    item_id = entity_id or _new_id()
    
    # Check if table has session_id column
    with connect(settings) as conn:
        cursor = conn.execute(f"PRAGMA table_info({spec['table']})")
        columns = [row[1] for row in cursor.fetchall()]
        has_session_id = "session_id" in columns

    db_columns = ["id", "tenant_id"]
    if has_session_id:
        db_columns.append("session_id")
    
    db_columns.extend([_db_column(spec, column) for column in spec["columns"] if column not in ("created_at", "updated_at")])
    
    # Avoid duplicate created_at/updated_at if they are already in spec["columns"]
    if "created_at" not in db_columns:
        db_columns.append("created_at")
    if "updated_at" not in db_columns:
        db_columns.append("updated_at")

    values = [item_id, tenant_id]
    if has_session_id:
        values.append(session_id)
        
    for column in spec["columns"]:
        if column in ("created_at", "updated_at"):
            continue
        values.append(_db_value(spec, column, payload.get(column)))
    
    values.extend([now, now])
    placeholders = ", ".join("?" for _ in db_columns)
    with connect(settings) as conn:
        try:
            conn.execute(
                f"INSERT INTO {spec['table']} ({', '.join(db_columns)}) VALUES ({placeholders})",
                values,
            )
        except sqlite3.IntegrityError as exc:
            raise ValueError(str(exc)) from exc
    created = get_entity(settings, tenant_id, kind, session_id, item_id)
    if created is None:
        raise ValueError("created record could not be loaded")
    return created


def update_entity(
    settings: Settings,
    tenant_id: str,
    session_id: str,
    kind: str,
    entity_id: str,
    payload: dict[str, Any],
) -> dict[str, Any]:
    spec = _spec(kind)
    
    # Filter columns to update, excluding special ones handled manually
    columns = [column for column in spec["columns"] if column in payload and column not in ("created_at", "updated_at")]
    
    if not columns:
        current = get_entity(settings, tenant_id, kind, session_id, entity_id)
        if current is None:
            raise LookupError(entity_id)
        return current
        
    assignments = ", ".join(f"{_db_column(spec, column)} = ?" for column in columns)
    values = [_db_value(spec, column, payload[column]) for column in columns]
    values.append(utc_now()) # for updated_at
    values.append(tenant_id)
    
    # Check if table has session_id column
    with connect(settings) as conn:
        cursor = conn.execute(f"PRAGMA table_info({spec['table']})")
        columns_in_db = [row[1] for row in cursor.fetchall()]
        has_session_id = "session_id" in columns_in_db

    query = f"UPDATE {spec['table']} SET {assignments}, updated_at = ? WHERE tenant_id = ?"
    if has_session_id:
        query += " AND session_id = ?"
        values.append(session_id)
    
    query += " AND id = ?"
    values.append(entity_id)
    
    with connect(settings) as conn:
        try:
            cursor = conn.execute(query, values)
        except sqlite3.IntegrityError as exc:
            raise ValueError(str(exc)) from exc
        if cursor.rowcount == 0:
            raise LookupError(entity_id)
    updated = get_entity(settings, tenant_id, kind, session_id, entity_id)
    if updated is None:
        raise LookupError(entity_id)
    return updated


def delete_entity(
    settings: Settings,
    tenant_id: str,
    session_id: str,
    kind: str,
    entity_id: str,
) -> None:
    spec = _spec(kind)
    
    # Check if table has session_id column
    with connect(settings) as conn:
        cursor = conn.execute(f"PRAGMA table_info({spec['table']})")
        columns = [row[1] for row in cursor.fetchall()]
        has_session_id = "session_id" in columns

    query = f"DELETE FROM {spec['table']} WHERE tenant_id = ?"
    params = [tenant_id]
    if has_session_id:
        query += " AND session_id = ?"
        params.append(session_id)
    
    query += " AND id = ?"
    params.append(entity_id)

    with connect(settings) as conn:
        cursor = conn.execute(query, params)
        if cursor.rowcount == 0:
            raise LookupError(entity_id)


def delete_entities_for_session(
    settings: Settings,
    tenant_id: str,
    session_id: str,
    kind: str,
) -> None:
    spec = _spec(kind)
    
    # Check if table has session_id column
    with connect(settings) as conn:
        cursor = conn.execute(f"PRAGMA table_info({spec['table']})")
        columns = [row[1] for row in cursor.fetchall()]
        has_session_id = "session_id" in columns

    query = f"DELETE FROM {spec['table']} WHERE tenant_id = ?"
    params = [tenant_id]
    if has_session_id:
        query += " AND session_id = ?"
        params.append(session_id)

    with connect(settings) as conn:
        conn.execute(query, params)


def upsert_seed_entity(
    settings: Settings,
    tenant_id: str,
    session_id: str,
    kind: str,
    payload: dict[str, Any],
    unique_field: str | None = None,
) -> dict[str, Any]:
    unique = unique_field or _spec(kind)["unique_field"]
    unique_value = payload.get(unique)
    if not unique_value:
        return create_entity(settings, tenant_id, session_id, kind, payload)
    existing = get_entity_by_field(settings, tenant_id, kind, session_id, unique, unique_value)
    if existing:
        return update_entity(settings, tenant_id, session_id, kind, existing["id"], payload)
    return create_entity(settings, tenant_id, session_id, kind, payload)


def bulk_upsert_entities(
    settings: Settings,
    tenant_id: str,
    session_id: str,
    kind: str,
    rows: list[dict[str, Any]],
    *,
    mode: str = "append",
    unique_field: str | None = None,
) -> int:
    if mode == "replace" and not rows:
        raise ValueError("A replacement import must contain at least one data row.")
    with transaction(settings):
        if mode == "replace":
            delete_entities_for_session(settings, tenant_id, session_id, kind)
        count = 0
        for row in rows:
            upsert_seed_entity(
                settings,
                tenant_id,
                session_id,
                kind,
                row,
                unique_field=unique_field,
            )
            count += 1
    return count


def list_programs(settings: Settings, tenant_id: str) -> list[dict[str, Any]]:
    with connect(settings) as conn:
        rows = conn.execute(
            """
            SELECT id, tenant_id, name, program_type, duration
            FROM programs
            WHERE tenant_id = ?
            ORDER BY name
            """,
            (tenant_id,),
        ).fetchall()
    return [
        {
            "id": row["id"],
            "tenant_id": row["tenant_id"],
            "name": row["name"],
            "type": row["program_type"],
            "duration": row["duration"],
        }
        for row in rows
    ]


def upsert_program(settings: Settings, tenant_id: str, payload: dict[str, Any]) -> None:
    now = utc_now()
    with connect(settings) as conn:
        conn.execute(
            """
            INSERT INTO programs (id, tenant_id, name, program_type, duration, created_at, updated_at)
            VALUES (?, ?, ?, ?, ?, ?, ?)
            ON CONFLICT(tenant_id, name) DO UPDATE SET
                program_type = excluded.program_type,
                duration = excluded.duration,
                updated_at = excluded.updated_at
            """,
            (
                _new_id(),
                tenant_id,
                payload["name"],
                payload.get("type", "Undergraduate"),
                int(payload.get("duration", 4)),
                now,
                now,
            ),
        )


def subject_names(settings: Settings, tenant_id: str, session_id: str) -> set[str]:
    return {item["name"] for item in list_entities(settings, tenant_id, "subjects", session_id)}


def group_names(settings: Settings, tenant_id: str, session_id: str) -> set[str]:
    return {
        item["name"] for item in list_entities(settings, tenant_id, "student_groups", session_id)
    }


def build_engine_snapshot(
    settings: Settings,
    tenant_id: str,
    session_id: str,
    *,
    target_department_id: str | None = None,
) -> dict[str, Any]:
    subjects = list_entities(settings, tenant_id, "subjects", session_id)
    faculty = list_entities(settings, tenant_id, "faculty", session_id)
    rooms = list_entities(settings, tenant_id, "rooms", session_id)
    groups = list_entities(settings, tenant_id, "student_groups", session_id)
    backlog_students = list_entities(settings, tenant_id, "backlog_students", session_id)
    programs = list_programs(settings, tenant_id) or [
        {"name": "FYUP", "type": "Undergraduate", "duration": 4}
    ]

    # If generating for a specific department, we only load its groups and subjects.
    # However, we load ALL faculty and rooms because they are shared resources.
    if target_department_id:
        subjects = [s for s in subjects if s.get("department_id") == target_department_id]
        groups = [g for g in groups if g.get("department_id") == target_department_id]
        # For faculty and rooms, we keep them all but the solver will use the ACL tags.

    return {
        "session_id": session_id,
        "target_department_id": target_department_id,
        "departments": [
            {
                "id": item["id"],
                "name": item["name"],
                "lunch_break_mode": item.get("lunch_break_mode", "fixed"),
            }
            for item in list_entities(settings, tenant_id, "departments", session_id=None)
        ],
        "subjects": [
            {
                "id": item["id"],
                "name": item["name"],
                "credits": item["credits"],
                "lab_credits": item["lab_credits"],
                "course_type": item["course_type"],
                "department_id": item.get("department_id"),
                "lab_batches": item.get("lab_batches"),
            }
            for item in subjects
        ],
        "faculty": [
            {
                "id": item["id"],
                "name": item["name"],
                "type": item["designation"],
                "subjects": item["qualified_subjects"],
                "departments": item.get("departments", []),
                "reserved_internship_hours": item["reserved_internship_hours"],
                "reserved_project_hours": item["reserved_project_hours"],
                "max_hours_per_day": item.get("max_hours_per_day", 4),
                **({"max_hours": item["max_hours"]} if item.get("max_hours") else {}),
            }
            for item in faculty
        ],
        "rooms": [
            {
                "id": item["id"],
                "name": item["name"],
                "type": item["room_type"],
                "capacity": item["capacity"],
                "departments": item.get("departments", []),
                "assigned_subjects": item.get("assigned_subjects", []),
                "assigned_groups": item.get("assigned_groups", []),
                "is_oe_room": bool(item.get("is_oe_room", False)),
            }
            for item in rooms
        ],
        "student_groups": [
            {
                "id": item["id"],
                "name": item["name"],
                "size": item["size"],
                "program": item["program"],
                "num_batches": item["num_batches"],
                "subjects": item["subjects"],
                "department_id": item.get("department_id"),
            }
            for item in groups
        ],
        "programs": programs,
        "backlog_students": [
            {
                "id": item.get("enrollment_no") or item["id"],
                "name": item["name"],
                "current_group": item["current_group"],
                "current_batch": item.get("current_batch"),
                "backlogs": item["backlogs"],
            }
            for item in backlog_students
        ],
    }


def create_job(
    settings: Settings,
    tenant_id: str,
    session_id: str,
    config_snapshot: dict[str, Any],
    *,
    target_department_id: str | None = None,
) -> dict[str, Any]:
    job_id = _new_id()
    now = utc_now()
    with connect(settings) as conn:
        conn.execute(
            """
            INSERT INTO timetable_jobs (
                id, tenant_id, session_id, status, config_snapshot_json, created_at, target_department_id
            )
            VALUES (?, ?, ?, 'PENDING', ?, ?, ?)
            """,
            (job_id, tenant_id, session_id, _dumps(config_snapshot), now, target_department_id),
        )
    job = get_job(settings, tenant_id, job_id, session_id=session_id)
    if job is None:
        raise ValueError("created job could not be loaded")
    return job


def get_job(
    settings: Settings,
    tenant_id: str,
    job_id: str,
    *,
    session_id: str | None = None,
) -> dict[str, Any] | None:
    query = "SELECT * FROM timetable_jobs WHERE tenant_id = ? AND id = ?"
    params: list[Any] = [tenant_id, job_id]
    if session_id is not None:
        query += " AND session_id = ?"
        params.append(session_id)
    with connect(settings) as conn:
        row = conn.execute(query, params).fetchone()
    return _row_to_job(row)


def list_jobs(
    settings: Settings,
    tenant_id: str,
    session_id: str,
    limit: int = 20,
    *,
    department_id: str | None = None,
) -> list[dict[str, Any]]:
    limit = max(1, min(limit, 100))
    query = """
        SELECT id, tenant_id, session_id, status, created_at, started_at, completed_at,
               error_message, output_xlsx_path, target_department_id, solver_stats_json,
               substr(logs, -4000) AS logs, coalesce(json_array_length(warnings_json), 0) AS warning_count,
               json_extract(config_snapshot_json, '$.schedule_config') AS calendar
        FROM timetable_jobs
        WHERE tenant_id = ? AND session_id = ?
    """
    params: list[Any] = [tenant_id, session_id]
    if department_id:
        query += " AND target_department_id = ?"
        params.append(department_id)
    
    query += " ORDER BY datetime(created_at) DESC, created_at DESC LIMIT ?"
    params.append(limit)

    with connect(settings) as conn:
        rows = conn.execute(query, params).fetchall()
    summaries = []
    for row in rows:
        item = dict(row)
        item["solver_stats"] = _loads(item.pop("solver_stats_json"), {})
        item["schedule_config"] = _loads(item.pop("calendar"), None)
        summaries.append(item)
    return summaries


def get_job_any_tenant(settings: Settings, job_id: str) -> dict[str, Any] | None:
    with connect(settings) as conn:
        row = conn.execute("SELECT * FROM timetable_jobs WHERE id = ?", (job_id,)).fetchone()
    return _row_to_job(row)


def list_pending_jobs(settings: Settings) -> list[dict[str, Any]]:
    with connect(settings) as conn:
        rows = conn.execute(
            "SELECT * FROM timetable_jobs WHERE status = 'PENDING' ORDER BY created_at"
        ).fetchall()
    return [_row_to_job(row) for row in rows]


def start_job(settings: Settings, job_id: str) -> None:
    with connect(settings) as conn:
        conn.execute(
            """
            UPDATE timetable_jobs
            SET status = 'RUNNING', started_at = ?, logs = NULL, error_message = NULL
            WHERE id = ?
            """,
            (utc_now(), job_id),
        )


def complete_job(
    settings: Settings,
    *,
    job_id: str,
    status: str,
    solution: list[dict[str, Any]] | None,
    solver_stats: dict[str, Any],
    analytics: dict[str, Any] | None,
    logs: str,
    warnings: list[str],
    output_xlsx_path: Path | None,
    output_json_path: Path | None,
    error_message: str | None = None,
    infeasibility_reason: str | None = None,
) -> None:
    with connect(settings) as conn:
        conn.execute(
            """
            UPDATE timetable_jobs
            SET status = ?,
                solution_json = ?,
                solver_stats_json = ?,
                analytics_json = ?,
                logs = ?,
                error_message = ?,
                infeasibility_reason = ?,
                warnings_json = ?,
                output_xlsx_path = ?,
                output_json_path = ?,
                completed_at = ?
            WHERE id = ?
            """,
            (
                status,
                _dumps(solution) if solution is not None else None,
                _dumps(solver_stats),
                _dumps(analytics) if analytics is not None else None,
                logs,
                error_message,
                infeasibility_reason,
                _dumps(warnings),
                str(output_xlsx_path) if output_xlsx_path else None,
                str(output_json_path) if output_json_path else None,
                utc_now(),
                job_id,
            ),
        )


def archive_session_jobs(settings: Settings, tenant_id: str, session_id: str, exclude_job_id: str) -> None:
    """
    Mark all DONE/FEASIBLE jobs for a session as ARCHIVED, 
    except for the newly completed winning job.
    """
    with connect(settings) as conn:
        conn.execute(
            """
            UPDATE timetable_jobs
            SET status = 'ARCHIVED'
            WHERE tenant_id = ? 
              AND session_id = ? 
              AND id != ?
              AND status IN ('DONE', 'FEASIBLE')
            """,
            (tenant_id, session_id, exclude_job_id),
        )


def _row_to_job(row: sqlite3.Row | None) -> dict[str, Any] | None:
    if row is None:
        return None
    return {
        "id": row["id"],
        "tenant_id": row["tenant_id"],
        "session_id": row["session_id"],
        "status": row["status"],
        "config_snapshot": _loads(row["config_snapshot_json"], {}),
        "solution": _loads(row["solution_json"], None),
        "solver_stats": _loads(row["solver_stats_json"], None),
        "analytics": _loads(row["analytics_json"], None),
        "logs": row["logs"],
        "error_message": row["error_message"],
        "infeasibility_reason": row["infeasibility_reason"],
        "warnings": _loads(row["warnings_json"], []),
        "output_xlsx_path": row["output_xlsx_path"],
        "output_json_path": row["output_json_path"],
        "created_at": row["created_at"],
        "started_at": row["started_at"],
        "completed_at": row["completed_at"],
        "target_department_id": row["target_department_id"],
    }


def get_all_session_entries(settings: Settings, tenant_id: str, session_id: str) -> list[dict[str, Any]]:
    """Fetch all entries from all successful jobs in the session."""
    with connect(settings) as conn:
        rows = conn.execute(
            """
            SELECT solution_json
            FROM timetable_jobs
            WHERE tenant_id = ? AND session_id = ? AND status IN ('DONE', 'FEASIBLE')
            AND solution_json IS NOT NULL
            """,
            (tenant_id, session_id),
        ).fetchall()
    
    all_entries = []
    seen_keys = set() # (group, subject, day, slot) to avoid duplicates if jobs overlap
    
    for row in rows:
        solution = _loads(row["solution_json"], [])
        for entry in solution:
            key = (entry["group"], entry["subject"], entry["day"], entry["start_slot"])
            if key not in seen_keys:
                all_entries.append(entry)
                seen_keys.add(key)
                
    return all_entries


def parse_iso_datetime(value: str) -> datetime:
    return datetime.fromisoformat(value.replace("Z", "+00:00")).astimezone(timezone.utc)
