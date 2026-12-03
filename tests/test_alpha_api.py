from __future__ import annotations

import shutil
import time
import unittest
import uuid
from pathlib import Path
from io import BytesIO
from unittest.mock import patch

from fastapi.testclient import TestClient
from openpyxl import load_workbook

from nep_timetable_api.app import create_app
from nep_timetable_api.analytics import build_analytics
from nep_timetable_api.config import Settings
from nep_timetable_generator import ThreeLayerTimetableGenerator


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
            seed_demo_on_startup=True,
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

    def test_replace_import_rolls_back_and_passwords_are_write_only(self) -> None:
        headers = self.auth_headers()
        path = "/api/v1/faculty"
        initial = self.client.get(path, headers=headers).json()
        record = {"name": "Fixture Instructor", "designation": "Assistant Professor",
                  "email": "instructor@example.org", "password": "sample-password",
                  "qualified_subjects": initial[0]["qualified_subjects"]}
        created = self.client.post(path, json=record, headers=headers)
        self.assertEqual(created.status_code, 201, created.text)
        self.assertNotIn("password", created.json())
        login = self.client.post("/api/v1/auth/login", json={"email": record["email"], "password": record["password"]})
        self.assertEqual(login.status_code, 200, login.text)
        before = self.client.get(path, headers=headers).json()
        self.assertTrue(all("password" not in member for member in before))
        imported = self.client.post("/api/v1/imports/faculty", headers=headers,
                                    json={"mode": "replace", "rows": []})
        self.assertEqual(imported.status_code, 422)
        # A credential conflict occurs after import writes, so both writes must roll back.
        imported = self.client.post("/api/v1/imports/faculty", headers=headers, json={
            "mode": "replace", "rows": [record, {**record, "name": "Other", "email": "admin@example.com"}],
        })
        self.assertEqual(imported.status_code, 409, imported.text)
        self.assertEqual(self.client.get(path, headers=headers).json(), before)

    def test_job_from_import_to_excel(self) -> None:
        headers = self.auth_headers()
        term = self.client.post("/api/v1/sessions", headers=headers, json={
            "name": "Integration term", "term": "Even", "academic_year": "2026", "is_active": True,
        })
        self.assertEqual(term.status_code, 201, term.text)
        headers["X-Academic-Session"] = term.json()["id"]
        rows = {
            "subjects": [{"name": "Algebra", "credits": 1, "lab_credits": 0}],
            "faculty": [{"name": "Example Teacher", "designation": "Assistant Professor",
                         "qualified_subjects": ["Algebra"]}],
            "rooms": [{"name": "Small", "room_type": "Theory", "capacity": 60},
                      {"name": "Large", "room_type": "Theory", "capacity": 100}],
            "student_groups": [{"name": "Section A", "size": 90, "subjects": ["Algebra"]}],
        }
        for kind, items in rows.items():
            imported = self.client.post(f"/api/v1/imports/{kind}", headers=headers, json={"rows": items})
            self.assertEqual(imported.status_code, 200, imported.text)
        calendar = {"days": ["Saturday"], "time_labels": ["Morning", "Lunch", "Afternoon"],
                    "slots_per_day": 3, "lunch_slot": 1}
        # Only the external model vote is stubbed; the real solver generates both exports.
        with patch("nep_timetable_api.jobs.LLMEvaluator.evaluate_all_groups", return_value={}):
            created = self.client.post("/api/v1/jobs", headers=headers, json={"schedule_config": calendar})
            self.assertEqual(created.status_code, 201, created.text)
            path = "/api/v1/jobs/" + created.json()["id"]
            deadline = time.monotonic() + 20
            while time.monotonic() < deadline:
                job = self.client.get(path, headers=headers).json()
                if job["status"] not in {"RUNNING", "PENDING"}:
                    break
                time.sleep(0.05)
        self.assertIn(job["status"], {"DONE", "FEASIBLE"}, job)
        entries = self.client.get(path + "/timetable", headers=headers).json()
        self.assertEqual([(e["group_size"], e["room"], e["day_name"]) for e in entries], [(90, "Large", "Saturday")])
        self.assertNotEqual(entries[0]["start_slot"], 1)
        analytics = self.client.get(path + "/analytics", headers=headers).json()
        self.assertEqual(analytics["room_utilization"][0]["total_available"], 2)
        history = self.client.get("/api/v1/jobs", headers=headers).json()
        self.assertEqual(history[0]["schedule_config"]["days"], ["Saturday"])
        book = load_workbook(BytesIO(self.client.get(path + "/export", headers=headers).content))
        section_sheet = next(ws for ws in book if "Section A" in ws.title)
        self.assertTrue(any("Large" in str(cell.value) for row in section_sheet for cell in row))
        book.close()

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
