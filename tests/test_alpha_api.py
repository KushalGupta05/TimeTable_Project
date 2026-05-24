from __future__ import annotations

import json
import shutil
import time
import unittest
import uuid
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import patch

from fastapi.testclient import TestClient

from nep_timetable_api.app import create_app
from nep_timetable_api.analytics import build_analytics
from nep_timetable_api.config import Settings
from nep_timetable_generator import ThreeLayerTimetableGenerator


class FakeGenerator:
    def __init__(self) -> None:
        self.last_solver = SimpleNamespace(backlog_targets=[], backlog_warnings=[])
        self.last_run_stats = {}

    def generate(
        self,
        subjects,
        faculty,
        rooms,
        student_groups,
        programs,
        backlog_students=None,
        comfort_config=None,
        schedule_config=None,
        layer1_timeout=600,
        output_file="timetable.xlsx",
    ):
        solution = [
            {
                "session_id": 1,
                "subject": "OPERATING SYSTEM",
                "type": "Theory",
                "course_type": "Major",
                "group": "IT 2-A",
                "batch": None,
                "batch_num": None,
                "program": "FYUP",
                "day": 0,
                "day_name": "Monday",
                "start_slot": 0,
                "end_slot": 1,
                "time": "09:30-10:30",
                "duration": 1,
                "workload": 1,
                "room_id": 0,
                "room": "Room F10",
                "room_type": "Theory",
                "faculty_id": 0,
                "faculty": "Dr. Sampada Wazalwar",
                "faculty_type": "Assistant Professor",
            }
        ]
        output_path = Path(output_file)
        output_path.parent.mkdir(parents=True, exist_ok=True)
        output_path.write_bytes(b"fake-xlsx")
        json_path = output_path.with_suffix(".json")
        json_path.write_text(json.dumps(solution), encoding="utf-8")
        self.last_run_stats = {
            "status": "OPTIMAL",
            "status_code": 4,
            "wall_time_seconds": 0.01,
            "objective_value": 1,
            "best_objective_bound": 1,
            "num_conflicts": 0,
            "num_branches": 0,
            "backlog_warnings": [],
            "backlog_target_count": 0,
            "output_excel": str(output_path),
            "output_json": str(json_path),
        }
        return solution


class AlphaApiTests(unittest.TestCase):
    def setUp(self) -> None:
        scratch_root = Path.cwd() / "test_runs"
        scratch_root.mkdir(exist_ok=True)
        root = scratch_root / f"case-{uuid.uuid4().hex}"
        root.mkdir()
        self.root = root
        settings = Settings(
            database_path=root / "alpha.db",
            output_root=root / "outputs",
            jwt_secret="test-secret-with-at-least-thirty-two-bytes",
            demo_admin_email="admin@example.com",
            demo_admin_password="secret",
        )
        self.client_context = TestClient(create_app(settings))
        self.client = self.client_context.__enter__()

    def tearDown(self) -> None:
        self.client_context.__exit__(None, None, None)
        shutil.rmtree(self.root, ignore_errors=True)

    def login(self) -> dict:
        response = self.client.post(
            "/api/v1/auth/login",
            json={"email": "admin@example.com", "password": "secret"},
        )
        self.assertEqual(response.status_code, 200, response.text)
        return response.json()

    def auth_headers(self) -> dict[str, str]:
        tokens = self.login()
        return {"Authorization": f"Bearer {tokens['access_token']}"}

    def test_auth_me_and_refresh_rotation(self) -> None:
        tokens = self.login()
        headers = {"Authorization": f"Bearer {tokens['access_token']}"}
        me = self.client.get("/api/v1/auth/me", headers=headers)
        self.assertEqual(me.status_code, 200, me.text)
        self.assertEqual(me.json()["role"], "COLLEGE_ADMIN")

        sessions = self.client.get("/api/v1/sessions", headers=headers)
        self.assertEqual(sessions.status_code, 200, sessions.text)
        self.assertGreaterEqual(len(sessions.json()), 1)

        refreshed = self.client.post(
            "/api/v1/auth/refresh",
            json={"refresh_token": tokens["refresh_token"]},
        )
        self.assertEqual(refreshed.status_code, 200, refreshed.text)

        reused = self.client.post(
            "/api/v1/auth/refresh",
            json={"refresh_token": tokens["refresh_token"]},
        )
        self.assertEqual(reused.status_code, 401)

        teacher = self.client.post(
            "/api/v1/auth/login",
            json={"email": "teacher@demo.local", "password": "demo-teacher"},
        )
        self.assertEqual(teacher.status_code, 200, teacher.text)
        self.assertEqual(teacher.json()["role"], "FACULTY")

    def test_crud_duplicate_and_reference_validation(self) -> None:
        headers = self.auth_headers()
        unauth = self.client.get("/api/v1/subjects")
        self.assertEqual(unauth.status_code, 401)

        subjects = self.client.get("/api/v1/subjects", headers=headers)
        self.assertEqual(subjects.status_code, 200, subjects.text)
        self.assertGreater(len(subjects.json()), 0)

        duplicate = self.client.post(
            "/api/v1/subjects",
            headers=headers,
            json={
                "name": subjects.json()[0]["name"],
                "credits": 3,
                "lab_credits": 0,
                "course_type": "Major",
            },
        )
        self.assertEqual(duplicate.status_code, 409)

        bad_faculty = self.client.post(
            "/api/v1/faculty",
            headers=headers,
            json={
                "name": "No Subject Teacher",
                "designation": "Assistant Professor",
                "qualified_subjects": ["NOT A SUBJECT"],
            },
        )
        self.assertEqual(bad_faculty.status_code, 422)

        imported = self.client.post(
            "/api/v1/imports/subjects",
            headers=headers,
            json={
                "mode": "append",
                "rows": [
                    {
                        "name": "ADVANCED ALGORITHMS",
                        "credits": 3,
                        "lab_credits": 0,
                        "course_type": "Major",
                        "semester": "Even 2026",
                    }
                ],
            },
        )
        self.assertEqual(imported.status_code, 200, imported.text)
        self.assertEqual(imported.json()["imported"], 1)

    def test_entity_names_are_scoped_to_academic_session(self) -> None:
        headers = self.auth_headers()
        sessions = self.client.get("/api/v1/sessions", headers=headers)
        self.assertEqual(sessions.status_code, 200, sessions.text)
        original_session_id = sessions.json()[0]["id"]

        subjects = self.client.get(
            "/api/v1/subjects",
            headers={**headers, "X-Academic-Session": original_session_id},
        )
        self.assertEqual(subjects.status_code, 200, subjects.text)
        existing_subject = subjects.json()[0]

        new_session = self.client.post(
            "/api/v1/sessions",
            headers=headers,
            json={
                "name": f"Even Semester {uuid.uuid4().hex[:8]}",
                "term": "Even",
                "academic_year": "2026-27",
                "is_active": True,
            },
        )
        self.assertEqual(new_session.status_code, 201, new_session.text)
        new_session_headers = {**headers, "X-Academic-Session": new_session.json()["id"]}

        copied_subject = self.client.post(
            "/api/v1/subjects",
            headers=new_session_headers,
            json={
                "name": existing_subject["name"],
                "credits": existing_subject["credits"],
                "lab_credits": existing_subject["lab_credits"],
                "course_type": existing_subject["course_type"],
                "semester": "Even 2026",
            },
        )
        self.assertEqual(copied_subject.status_code, 201, copied_subject.text)

        duplicate_in_same_session = self.client.post(
            "/api/v1/subjects",
            headers=new_session_headers,
            json={
                "name": existing_subject["name"],
                "credits": 3,
                "lab_credits": 0,
                "course_type": "Major",
            },
        )
        self.assertEqual(duplicate_in_same_session.status_code, 409)

    def test_job_flow_with_fake_solver(self) -> None:
        headers = self.auth_headers()
        with patch("nep_timetable_api.jobs.ThreeLayerTimetableGenerator", FakeGenerator):
            created = self.client.post(
                "/api/v1/jobs",
                headers=headers,
                json={"timeout_seconds": 120},
            )
            self.assertEqual(created.status_code, 201, created.text)
            job_id = created.json()["id"]

            job = created.json()
            for _ in range(40):
                if job["status"] in {"DONE", "FEASIBLE", "FAILED", "INFEASIBLE"}:
                    break
                time.sleep(0.05)
                response = self.client.get(f"/api/v1/jobs/{job_id}", headers=headers)
                self.assertEqual(response.status_code, 200, response.text)
                job = response.json()

            self.assertEqual(job["status"], "DONE", job)
            timetable = self.client.get(f"/api/v1/jobs/{job_id}/timetable", headers=headers)
            self.assertEqual(timetable.status_code, 200, timetable.text)
            self.assertEqual(timetable.json()[0]["subject"], "OPERATING SYSTEM")

            analytics = self.client.get(f"/api/v1/jobs/{job_id}/analytics", headers=headers)
            self.assertEqual(analytics.status_code, 200, analytics.text)
            self.assertEqual(analytics.json()["kpis"]["total_sessions_scheduled"], 1)

            export = self.client.get(f"/api/v1/jobs/{job_id}/export", headers=headers)
            self.assertEqual(export.status_code, 200, export.text)
            self.assertEqual(export.content, b"fake-xlsx")

    def test_backlog_overlap_becomes_soft_instead_of_infeasible(self) -> None:
        current_subjects = [
            {
                "name": f"CURRENT SUBJECT {index + 1}",
                "credits": 1,
                "lab_credits": 0,
                "course_type": "Major",
            }
            for index in range(35)
        ]
        backlog_subject = {
            "name": "BACKLOG SUBJECT",
            "credits": 1,
            "lab_credits": 0,
            "course_type": "Major",
        }
        subjects = current_subjects + [backlog_subject]
        all_subject_names = [subject["name"] for subject in subjects]
        faculty = [
            {
                "name": "Dr. Solver One",
                "type": "Assistant Professor",
                "subjects": all_subject_names,
                "reserved_internship_hours": 0,
                "reserved_project_hours": 0,
                "max_hours": 80,
            },
            {
                "name": "Dr. Solver Two",
                "type": "Assistant Professor",
                "subjects": all_subject_names,
                "reserved_internship_hours": 0,
                "reserved_project_hours": 0,
                "max_hours": 80,
            },
        ]
        rooms = [
            {"name": "Room A", "type": "Theory", "capacity": 80},
            {"name": "Room B", "type": "Theory", "capacity": 80},
        ]
        student_groups = [
            {
                "name": "IT 3-B",
                "size": 60,
                "program": "FYUP",
                "num_batches": 1,
                "subjects": [subject["name"] for subject in current_subjects],
            },
            {
                "name": "IT 2-B",
                "size": 60,
                "program": "FYUP",
                "num_batches": 1,
                "subjects": [backlog_subject["name"]],
            },
        ]
        generator = ThreeLayerTimetableGenerator()
        output_file = self.root / "soft-backlog.xlsx"
        solution = generator.generate(
            subjects=subjects,
            faculty=faculty,
            rooms=rooms,
            student_groups=student_groups,
            programs=[{"name": "FYUP", "type": "Undergraduate", "duration": 4}],
            backlog_students=[
                {
                    "name": "Backlog Student",
                    "current_group": "IT 3-B",
                    "backlogs": [{"subject": "BACKLOG SUBJECT"}],
                }
            ],
            layer1_timeout=30,
            output_file=str(output_file),
        )

        self.assertIsNotNone(solution)
        self.assertIn(generator.last_run_stats.get("status"), {"OPTIMAL", "FEASIBLE"})
        self.assertIsNotNone(generator.last_solver)
        self.assertEqual(len(generator.last_solver.backlog_targets), 1)

        analytics = build_analytics(
            solution=solution or [],
            subjects=subjects,
            faculty=faculty,
            rooms=rooms,
            student_groups=student_groups,
            solver_stats=generator.last_run_stats,
            backlog_targets=generator.last_solver.backlog_targets,
            backlog_warnings=generator.last_solver.backlog_warnings,
        )
        status = analytics["backlog_support"]["students"][0]["status"]
        self.assertTrue(status.startswith("Overlap accepted"))


if __name__ == "__main__":
    unittest.main()
