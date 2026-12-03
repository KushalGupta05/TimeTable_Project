from __future__ import annotations

from .config import Settings
from .database import init_db
from .repositories import (
    backfill_sessionless_records,
    create_academic_session,
    create_tenant,
    get_active_session,
    upsert_program,
    upsert_seed_entity,
    upsert_user,
)
from .security import hash_password

from nep_timetable_generator import demo_inputs


def seed_demo_data(settings: Settings) -> None:
    init_db(settings)
    create_tenant(
        settings,
        tenant_id=settings.demo_tenant_id,
        college_name=settings.demo_tenant_name,
        domain="demo.local",
    )
    active_session = get_active_session(settings, settings.demo_tenant_id)
    if active_session is None:
        active_session = create_academic_session(
            settings,
            settings.demo_tenant_id,
            {
                "name": settings.demo_session_name,
                "term": "Odd",
                "academic_year": "2025-26",
                "is_active": True,
            },
        )
    backfill_sessionless_records(settings, settings.demo_tenant_id, active_session["id"])
    upsert_user(
        settings,
        user_id="demo-admin-user",
        tenant_id=settings.demo_tenant_id,
        email=settings.demo_admin_email,
        password_hash=hash_password(settings.demo_admin_password),
        role="COLLEGE_ADMIN",
        full_name="Demo College Admin",
    )

    data = demo_inputs()
    for program in data["programs"]:
        upsert_program(settings, settings.demo_tenant_id, program)

    for subject in data["subjects"]:
        upsert_seed_entity(
            settings,
            settings.demo_tenant_id,
            active_session["id"],
            "subjects",
            {
                "name": subject["name"],
                "credits": int(subject.get("credits", 0)),
                "lab_credits": int(subject.get("lab_credits", 0)),
                "course_type": subject.get("course_type", "Major"),
                "semester": None,
            },
        )

    for member in data["faculty"]:
        upsert_seed_entity(
            settings,
            settings.demo_tenant_id,
            active_session["id"],
            "faculty",
            {
                "name": member["name"],
                "designation": member["type"],
                "email": None,
                "qualified_subjects": member.get("subjects", []),
                "reserved_internship_hours": int(member.get("reserved_internship_hours", 1)),
                "reserved_project_hours": int(member.get("reserved_project_hours", 1)),
                "max_hours": member.get("max_hours"),
                "max_hours_per_day": member.get("max_hours_per_day", 4),
            },
        )

    for room in data["rooms"]:
        upsert_seed_entity(
            settings,
            settings.demo_tenant_id,
            active_session["id"],
            "rooms",
            {
                "name": room["name"],
                "room_type": room["type"],
                "is_oe_room": bool(room.get("is_oe_room", False)),
                "capacity": int(room["capacity"]),
                "building": None,
                "floor": None,
            },
        )

    for group in data["student_groups"]:
        upsert_seed_entity(
            settings,
            settings.demo_tenant_id,
            active_session["id"],
            "student_groups",
            {
                "name": group["name"],
                "program": group.get("program", "FYUP"),
                "year": None,
                "size": int(group["size"]),
                "num_batches": int(group.get("num_batches", 3)),
                "subjects": group.get("subjects", []),
            },
        )

    for student in data["backlog_students"]:
        upsert_seed_entity(
            settings,
            settings.demo_tenant_id,
            active_session["id"],
            "backlog_students",
            {
                "enrollment_no": student.get("id"),
                "name": student.get("name") or student.get("id") or "Backlog student",
                "current_group": student["current_group"],
                "current_batch": student.get("current_batch"),
                "backlogs": student.get("backlogs", []),
            },
            unique_field="enrollment_no",
        )

    demo_faculty_name = data["faculty"][0]["name"] if data.get("faculty") else "Demo Faculty"
    upsert_user(
        settings,
        user_id="demo-teacher-user",
        tenant_id=settings.demo_tenant_id,
        email=settings.demo_teacher_email,
        password_hash=hash_password(settings.demo_teacher_password),
        role="FACULTY",
        full_name=demo_faculty_name,
    )


def main() -> None:
    settings = Settings.from_env()
    seed_demo_data(settings)
    print(f"Seeded demo tenant '{settings.demo_tenant_id}' in {settings.database_path}")
    if settings.uses_default_demo_password:
        print(
            "Local demo credentials: "
            f"{settings.demo_admin_email} / {settings.demo_admin_password}"
        )
    if settings.uses_default_teacher_password:
        print(
            "Local demo teacher credentials: "
            f"{settings.demo_teacher_email} / {settings.demo_teacher_password}"
        )


if __name__ == "__main__":
    main()
