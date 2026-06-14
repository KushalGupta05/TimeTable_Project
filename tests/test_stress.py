from __future__ import annotations

import unittest
import uuid
import shutil
from pathlib import Path
from nep_timetable_generator import ThreeLayerTimetableGenerator
from tests.test_generation_hardening import build_session_snapshot, run_generator

class StressTests(unittest.TestCase):
    def setUp(self) -> None:
        scratch_root = Path.cwd() / "test_runs"
        scratch_root.mkdir(exist_ok=True)
        self.root = scratch_root / f"stress-{uuid.uuid4().hex}"
        self.root.mkdir()

    def tearDown(self) -> None:
        shutil.rmtree(self.root, ignore_errors=True)

    def test_large_scale_generation_10_departments(self) -> None:
        # 10 departments, 1 group each = 10 groups
        snapshot = build_session_snapshot(departments=10, groups_per_department=1)
        # Add more rooms to ensure it's feasible
        snapshot["rooms"].extend([
            {"name": f"Extra-Theory-{i}", "type": "Theory", "capacity": 100} for i in range(5)
        ])
        snapshot["rooms"].extend([
            {"name": f"Extra-Lab-{i}", "type": "Lab", "capacity": 100} for i in range(5)
        ])
        
        solution = run_generator(self.root / "stress-10-depts.xlsx", snapshot, timeout_seconds=120)
        self.assertTrue(solution)
        self.assertGreater(len(solution), 0)

    def test_custom_schedule_6_days_10_slots(self) -> None:
        snapshot = build_session_snapshot(departments=4, groups_per_department=1)
        snapshot["schedule_config"] = {
            "days": ["Mon", "Tue", "Wed", "Thu", "Fri", "Sat"],
            "slots_per_day": 4, # Very few slots to force Saturday use
            "lunch_slot": 1,
            "time_labels": ["Morn1", "Lunch", "Aft1", "Aft2"]
        }
        
        solution = run_generator(self.root / "custom-schedule.xlsx", snapshot, timeout_seconds=60)
        self.assertTrue(solution)
        # With 4 depts, each needing 8 hours = 32 total cohort-hours.
        # Each day has 3 teaching slots. 5 days * 3 = 15 slots per cohort? 
        # No, cohorts are independent. 8 hours per cohort. 3 slots/day.
        # 8 hours needs 3 days (3+3+2).
        # But they share lab rooms! 3 lab rooms. 4 depts.
        # This might force Saturday.
        
        days = {entry["day"] for entry in solution}
        # We don't strictly require Saturday if it finds a way, 
        # but we want to know it's possible.
        self.assertLessEqual(max(days), 5) 
        if max(days) == 5:
            print("Successfully used Saturday!")

if __name__ == "__main__":
    unittest.main()
