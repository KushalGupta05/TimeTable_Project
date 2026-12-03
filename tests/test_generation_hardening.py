from __future__ import annotations

import shutil
from contextlib import closing
import sqlite3
import unittest
import uuid
from pathlib import Path

from nep_timetable_api.config import Settings
from nep_timetable_api.database import init_db
from nep_timetable_api.jobs import validate_snapshot_for_generation
from nep_timetable_api.repositories import create_academic_session, create_entity
from nep_timetable_generator import ThreeLayerTimetableGenerator


class GenerationHardeningTests(unittest.TestCase):
    def setUp(self) -> None:
        scratch_root = Path.cwd() / "test_runs"
        scratch_root.mkdir(exist_ok=True)
        self.root = scratch_root / f"hardening-{uuid.uuid4().hex}"
        self.root.mkdir()

    def tearDown(self) -> None:
        shutil.rmtree(self.root, ignore_errors=True)

    def test_init_db_migrates_legacy_subject_uniqueness_to_session_scope(self) -> None:
        legacy_db = self.root / "legacy.db"
        conn = sqlite3.connect(legacy_db)
        conn.executescript(
            """
            CREATE TABLE tenants (
                id TEXT PRIMARY KEY,
                college_name TEXT NOT NULL,
                domain TEXT UNIQUE,
                plan TEXT NOT NULL DEFAULT 'starter',
                is_active INTEGER NOT NULL DEFAULT 1,
                created_at TEXT NOT NULL
            );

            CREATE TABLE academic_sessions (
                id TEXT PRIMARY KEY,
                tenant_id TEXT NOT NULL,
                name TEXT NOT NULL,
                term TEXT NOT NULL,
                academic_year TEXT NOT NULL,
                is_active INTEGER NOT NULL DEFAULT 0,
                created_at TEXT NOT NULL,
                updated_at TEXT NOT NULL,
                UNIQUE(tenant_id, name)
            );

            CREATE TABLE subjects (
                id TEXT PRIMARY KEY,
                tenant_id TEXT NOT NULL,
                session_id TEXT,
                name TEXT NOT NULL,
                credits INTEGER NOT NULL,
                lab_credits INTEGER NOT NULL,
                course_type TEXT NOT NULL,
                semester TEXT,
                created_at TEXT NOT NULL,
                updated_at TEXT NOT NULL,
                UNIQUE(tenant_id, name)
            );
            """
        )
        conn.execute(
            "INSERT INTO tenants (id, college_name, domain, plan, is_active, created_at) VALUES (?, ?, ?, 'starter', 1, ?)",
            ("tenant-1", "Legacy College", "legacy.local", "2026-01-01T00:00:00+00:00"),
        )
        conn.execute(
            """
            INSERT INTO academic_sessions (
                id, tenant_id, name, term, academic_year, is_active, created_at, updated_at
            )
            VALUES (?, ?, ?, ?, ?, 1, ?, ?)
            """,
            (
                "session-old",
                "tenant-1",
                "Odd Semester 2025-26",
                "Odd",
                "2025-26",
                "2026-01-01T00:00:00+00:00",
                "2026-01-01T00:00:00+00:00",
            ),
        )
        conn.execute(
            """
            INSERT INTO subjects (
                id, tenant_id, session_id, name, credits, lab_credits, course_type, semester, created_at, updated_at
            )
            VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
            """,
            (
                "subject-old",
                "tenant-1",
                "session-old",
                "OPERATING SYSTEM",
                3,
                1,
                "Major",
                "Odd 2025-26",
                "2026-01-01T00:00:00+00:00",
                "2026-01-01T00:00:00+00:00",
            ),
        )
        conn.execute("ALTER TABLE subjects ADD COLUMN department_id TEXT")
        conn.execute("UPDATE subjects SET department_id = ?", ("engineering",))
        conn.commit()
        conn.close()

        settings = Settings(
            database_path=legacy_db,
            output_root=self.root / "legacy-outputs",
            jwt_secret="legacy-secret-with-at-least-thirty-two-bytes",
            seed_demo_on_startup=False,
        )
        init_db(settings)
        with closing(sqlite3.connect(legacy_db)) as migrated:
            self.assertEqual(migrated.execute("SELECT department_id FROM subjects").fetchone()[0], "engineering")

        new_session = create_academic_session(
            settings,
            "tenant-1",
            {
                "name": "Even Semester 2026-27",
                "term": "Even",
                "academic_year": "2026-27",
                "is_active": True,
            },
        )
        copied = create_entity(
            settings,
            "tenant-1",
            new_session["id"],
            "subjects",
            {
                "name": "OPERATING SYSTEM",
                "credits": 3,
                "lab_credits": 1,
                "course_type": "Major",
                "semester": "Even 2026-27",
            },
        )
        self.assertEqual(copied["name"], "OPERATING SYSTEM")

        with self.assertRaises(ValueError):
            create_entity(
                settings,
                "tenant-1",
                new_session["id"],
                "subjects",
                {
                    "name": "OPERATING SYSTEM",
                    "credits": 3,
                    "lab_credits": 0,
                    "course_type": "Major",
                    "semester": "Even 2026-27",
                },
            )

    def test_validation_flags_insufficient_parallel_lab_rooms(self) -> None:
        snapshot = build_session_snapshot(departments=1, groups_per_department=1, lab_rooms=1)
        errors = validate_snapshot_for_generation(snapshot)
        self.assertTrue(
            any("parallel lab rooms" in error for error in errors),
            errors,
        )

    def test_validation_flags_insufficient_faculty_capacity(self) -> None:
        snapshot = build_session_snapshot(departments=1, groups_per_department=2)
        snapshot["faculty"] = [
            {
                "name": "Overloaded Faculty",
                "type": "Assistant Professor",
                "subjects": [subject["name"] for subject in snapshot["subjects"]],
                "reserved_internship_hours": 0,
                "reserved_project_hours": 0,
                "max_hours": 8,
            }
        ]
        errors = validate_snapshot_for_generation(snapshot)
        self.assertTrue(
            any("Faculty capacity is only" in error for error in errors),
            errors,
        )

    def test_validation_flags_weekly_load_that_exceeds_the_model(self) -> None:
        snapshot = {
            "session_id": "demo-session",
            "subjects": [
                {"name": "OVERLOADED THEORY", "credits": 36, "lab_credits": 0, "course_type": "Major"},
            ],
            "faculty": [
                {
                    "name": "Capacity Faculty",
                    "type": "Assistant Professor",
                    "subjects": ["OVERLOADED THEORY"],
                    "reserved_internship_hours": 0,
                    "reserved_project_hours": 0,
                    "max_hours": 60,
                }
            ],
            "rooms": [{"name": "Theory-1", "type": "Theory", "capacity": 80}],
            "student_groups": [
                {
                    "name": "CSE 2-A",
                    "size": 60,
                    "program": "FYUP",
                    "num_batches": 1,
                    "subjects": ["OVERLOADED THEORY"],
                }
            ],
            "programs": [{"name": "FYUP", "type": "Undergraduate", "duration": 4}],
            "backlog_students": [],
        }
        errors = validate_snapshot_for_generation(snapshot)
        self.assertTrue(
            any("weekly batch-hours" in error for error in errors),
            errors,
        )

    def test_solver_produces_valid_timetable_for_typical_session(self) -> None:
        snapshot = build_session_snapshot(departments=2, groups_per_department=1)
        solution = run_generator(self.root / "typical.xlsx", snapshot, timeout_seconds=20)
        self.assert_valid_solution(solution, snapshot)

    def test_solver_handles_single_faculty_teaching_multiple_subjects(self) -> None:
        snapshot = build_session_snapshot(departments=1, groups_per_department=1)
        snapshot["student_groups"][0]["num_batches"] = 1
        for room in snapshot["rooms"]:
            if room["type"] == "Lab":
                room["capacity"] = 80
        snapshot["faculty"] = [
            {
                "name": "Dr. Multi Subject",
                "type": "Assistant Professor",
                "subjects": [subject["name"] for subject in snapshot["subjects"]],
                "reserved_internship_hours": 0,
                "reserved_project_hours": 0,
                "max_hours": 30,
            }
        ]
        errors = validate_snapshot_for_generation(snapshot)
        self.assertEqual(errors, [], errors)

        solution = run_generator(self.root / "single-faculty.xlsx", snapshot, timeout_seconds=20)
        self.assert_valid_solution(solution, snapshot)
        self.assertEqual({entry["faculty"] for entry in solution}, {"Dr. Multi Subject"})

    def test_solver_handles_six_departments_simultaneously(self) -> None:
        snapshot = build_session_snapshot(departments=6, groups_per_department=1)
        solution = run_generator(self.root / "stress-six-departments.xlsx", snapshot, timeout_seconds=35)
        self.assert_valid_solution(solution, snapshot)

    def assert_valid_solution(
        self,
        solution: list[dict[str, object]],
        snapshot: dict[str, object],
    ) -> None:
        self.assertTrue(solution, "Expected a non-empty timetable solution.")
        subject_map = {subject["name"]: subject for subject in snapshot["subjects"]}
        group_map = {group["name"]: group for group in snapshot["student_groups"]}
        room_type_by_name = {room["name"]: room["type"] for room in snapshot["rooms"]}
        group_batches = {
            group["name"]: [
                f"{group['name']}-B{index}"
                for index in range(1, int(group.get("num_batches", 1)) + 1)
            ]
            for group in snapshot["student_groups"]
        }

        faculty_slots: set[tuple[str, int, int]] = set()
        room_slots: set[tuple[str, int, int]] = set()
        batch_slots: set[tuple[str, int, int]] = set()

        for entry in solution:
            day = int(entry["day"])
            start_slot = int(entry["start_slot"])
            end_slot = int(entry["end_slot"])
            faculty = str(entry["faculty"])
            room = str(entry["room"])
            group_name = str(entry["group"])
            entry_type = str(entry["type"])

            self.assertLess(start_slot, end_slot)
            for slot in range(start_slot, end_slot):
                faculty_key = (faculty, day, slot)
                self.assertNotIn(faculty_key, faculty_slots, f"Faculty overlap detected for {faculty_key}.")
                faculty_slots.add(faculty_key)

                room_key = (room, day, slot)
                self.assertNotIn(room_key, room_slots, f"Room overlap detected for {room_key}.")
                room_slots.add(room_key)

                if entry_type == "Theory":
                    for batch_name in group_batches[group_name]:
                        batch_key = (batch_name, day, slot)
                        self.assertNotIn(batch_key, batch_slots, f"Batch overlap detected for {batch_key}.")
                        batch_slots.add(batch_key)
                else:
                    batch_name = str(entry["batch"])
                    batch_key = (batch_name, day, slot)
                    self.assertNotIn(batch_key, batch_slots, f"Batch overlap detected for {batch_key}.")
                    batch_slots.add(batch_key)

        for group_name, group in group_map.items():
            group_entries = [entry for entry in solution if entry["group"] == group_name]
            for subject_name in group["subjects"]:
                subject = subject_map[subject_name]
                theory_entries = [
                    entry
                    for entry in group_entries
                    if entry["subject"] == subject_name and entry["type"] == "Theory"
                ]
                self.assertEqual(
                    len(theory_entries),
                    int(subject["credits"]),
                    f"Theory credits mismatch for {group_name} / {subject_name}.",
                )
                if int(subject["lab_credits"]):
                    for batch_name in group_batches[group_name]:
                        lab_entries = [
                            entry
                            for entry in group_entries
                            if entry["subject"] == subject_name
                            and entry["type"] == "Lab"
                            and entry["batch"] == batch_name
                        ]
                        self.assertEqual(
                            len(lab_entries),
                            int(subject["lab_credits"]),
                            f"Lab credit mismatch for {batch_name} / {subject_name}.",
                        )
                        for lab_entry in lab_entries:
                            self.assertEqual(int(lab_entry["duration"]), 2)
                            self.assertIn(room_type_by_name[str(lab_entry["room"])], {"Lab", "Both"})


def build_session_snapshot(
    *,
    departments: int,
    groups_per_department: int,
    theory_rooms: int | None = None,
    lab_rooms: int | None = None,
) -> dict[str, object]:
    subjects: list[dict[str, object]] = []
    faculty: list[dict[str, object]] = []
    student_groups: list[dict[str, object]] = []

    for department_index in range(departments):
        department = f"DEPT{department_index + 1}"
        theory_a = f"{department} THEORY A"
        theory_b = f"{department} THEORY B"
        lab_a = f"{department} LAB A"
        lab_b = f"{department} LAB B"
        subjects.extend(
            [
                {"name": theory_a, "credits": 2, "lab_credits": 0, "course_type": "Major"},
                {"name": theory_b, "credits": 2, "lab_credits": 0, "course_type": "Major"},
                {"name": lab_a, "credits": 1, "lab_credits": 1, "course_type": "Major"},
                {"name": lab_b, "credits": 1, "lab_credits": 1, "course_type": "Major"},
            ]
        )
        faculty.extend(
            [
                {
                    "name": f"{department} Faculty 1",
                    "type": "Assistant Professor",
                    "subjects": [theory_a, lab_a],
                    "reserved_internship_hours": 0,
                    "reserved_project_hours": 0,
                    "max_hours": 24,
                },
                {
                    "name": f"{department} Faculty 2",
                    "type": "Assistant Professor",
                    "subjects": [theory_b, lab_b],
                    "reserved_internship_hours": 0,
                    "reserved_project_hours": 0,
                    "max_hours": 24,
                },
                {
                    "name": f"{department} Faculty 3",
                    "type": "Associate Professor",
                    "subjects": [theory_a, theory_b, lab_a, lab_b],
                    "reserved_internship_hours": 0,
                    "reserved_project_hours": 0,
                    "max_hours": 28,
                },
            ]
        )
        for group_index in range(groups_per_department):
            section = chr(ord("A") + group_index)
            student_groups.append(
                {
                    "name": f"{department} 2-{section}",
                    "size": 60,
                    "program": "FYUP",
                    "num_batches": 2,
                    "subjects": [theory_a, theory_b, lab_a, lab_b],
                }
            )

    theory_room_count = theory_rooms if theory_rooms is not None else max(4, departments)
    lab_room_count = lab_rooms if lab_rooms is not None else 3
    rooms = [
        {"name": f"Theory-{index + 1}", "type": "Theory", "capacity": 80}
        for index in range(theory_room_count)
    ] + [
        {"name": f"Lab-{index + 1}", "type": "Lab", "capacity": 40}
        for index in range(lab_room_count)
    ]

    return {
        "session_id": "demo-session",
        "subjects": subjects,
        "faculty": faculty,
        "rooms": rooms,
        "student_groups": student_groups,
        "programs": [{"name": "FYUP", "type": "Undergraduate", "duration": 4}],
        "backlog_students": [],
    }


def run_generator(
    output_file: Path,
    snapshot: dict[str, object],
    *,
    timeout_seconds: int,
) -> list[dict[str, object]]:
    generator = ThreeLayerTimetableGenerator()
    solution = generator.generate(
        subjects=snapshot["subjects"],
        faculty=snapshot["faculty"],
        rooms=snapshot["rooms"],
        student_groups=snapshot["student_groups"],
        programs=snapshot["programs"],
        backlog_students=snapshot["backlog_students"],
        schedule_config=snapshot.get("schedule_config"),
        layer1_timeout=timeout_seconds,
        output_file=str(output_file),
    )
    if not solution:
        raise AssertionError(generator.last_run_stats)
    return solution


if __name__ == "__main__":
    unittest.main()
