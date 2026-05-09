"""
Enhanced NEP 2020 timetable generator.

Key model features:
- Fixed theory room per section.
- Practical batches rotate in synchronized lab blocks.
- Student comfort objective: fewer idle gaps, fewer isolated classes, and lower daily overload.
- Backlog students can attend junior classes without clashing with their current timetable.
- Faculty workload sheet separates teaching, internship, and project/reserved hours correctly.

The file is intentionally self-contained so it can be run directly for the demo data at
the bottom or imported by a larger college portal later.
"""

from __future__ import annotations

import json
import math
import re
from collections import defaultdict
from dataclasses import dataclass
from pathlib import Path
from typing import Any

from openpyxl import Workbook
from openpyxl.chart import BarChart, Reference
from openpyxl.styles import Alignment, Border, Font, PatternFill, Side
from openpyxl.utils import get_column_letter
from ortools.sat.python import cp_model


FACULTY_TYPE_LIMITS = {
    "Professor": 11,
    "Associate Professor": 14,
    "Assistant Professor": 20,
    "Guest Faculty": 16,
}


DEFAULT_COMFORT_CONFIG = {
    "late_slot_weight": 4,
    "student_gap_weight": 35,
    "isolated_class_weight": 18,
    "student_daily_overload_weight": 22,
    "faculty_daily_overload_weight": 8,
    "faculty_gap_weight": 4,
    "backlog_overlap_weight": 250,
    "max_student_hours_per_day": 6,
    "max_faculty_hours_per_day": 5,
}


@dataclass(frozen=True)
class BacklogTarget:
    student_name: str
    current_group: str
    current_batch: str | None
    subject: str
    target_group: str | None
    target_batch: str | None


class Layer1HardConstraintSolver:
    """Layer 1: CP-SAT constraint model plus quality objectives."""

    def __init__(
        self,
        subjects: list[dict[str, Any]],
        faculty: list[dict[str, Any]],
        rooms: list[dict[str, Any]],
        student_groups: list[dict[str, Any]],
        programs: list[dict[str, Any]],
        backlog_students: list[dict[str, Any]] | None = None,
        comfort_config: dict[str, int] | None = None,
    ) -> None:
        self.model = cp_model.CpModel()
        self.subjects = subjects
        self.faculty = faculty
        self.rooms = rooms
        self.student_groups = student_groups
        self.programs = programs
        self.backlog_students = backlog_students or []
        self.comfort_config = {**DEFAULT_COMFORT_CONFIG, **(comfort_config or {})}

        self.days = ["Monday", "Tuesday", "Wednesday", "Thursday", "Friday"]
        self.slots_per_day = 8
        self.lunch_slot = 3
        self.teaching_slots = [0, 1, 2, 4, 5, 6, 7]
        self.time_labels = [
            "09:30-10:30",
            "10:30-11:30",
            "11:30-12:30",
            "12:30-13:30",
            "13:30-14:30",
            "14:30-15:30",
            "15:30-16:30",
            "16:30-17:30",
        ]

        self.class_sessions: list[dict[str, Any]] = []
        self.variables: dict[int, dict[str, Any]] = {}
        self.group_theory_rooms: dict[str, int] = {}
        self.backlog_targets: list[BacklogTarget] = []
        self.backlog_warnings: list[str] = []
        self.backlog_overlap_terms: list[Any] = []
        self.faculty_load_vars: dict[int, Any] = {}
        self.solver_stats: dict[str, Any] = {}

        self._day_bool_cache: dict[tuple[int, int], Any] = {}
        self._slot_bool_cache: dict[tuple[int, int], Any] = {}
        self._start_bool_cache: dict[tuple[int, int, int], Any] = {}
        self._cover_bool_cache: dict[tuple[int, int, int], Any] = {}
        self._faculty_bool_cache: dict[tuple[int, int], Any] = {}
        self._faculty_cover_cache: dict[tuple[int, int, int, int], Any] = {}

    def create_sessions(self) -> list[dict[str, Any]]:
        """Create theory and lab sessions from the curriculum input."""
        print("\nCreating class sessions...")
        session_id = 0

        for group in self.student_groups:
            total_students = group["size"]
            num_batches = group.get("num_batches", 3)
            batch_size = math.ceil(total_students / num_batches)
            batch_sizes: list[int] = []
            remaining = total_students

            for batch_index in range(num_batches):
                slots_left = num_batches - batch_index
                size = math.ceil(remaining / slots_left)
                size = min(size, batch_size)
                batch_sizes.append(size)
                remaining -= size

            for subject_name in group.get("subjects", []):
                subject = self._subject_by_name(subject_name)
                if subject is None:
                    self.backlog_warnings.append(
                        f"Subject '{subject_name}' listed for {group['name']} is missing from subjects."
                    )
                    continue

                course_type = subject.get("course_type", "Major")

                for lecture_index in range(int(subject.get("credits", 0))):
                    self.class_sessions.append(
                        {
                            "id": session_id,
                            "subject": subject_name,
                            "lecture_index": lecture_index + 1,
                            "group": group["name"],
                            "batch": None,
                            "batch_num": None,
                            "type": "Theory",
                            "course_type": course_type,
                            "duration": 1,
                            "group_size": group["size"],
                            "workload": 1,
                            "program": group.get("program", "FYUP"),
                        }
                    )
                    session_id += 1

                lab_credits = int(subject.get("lab_credits", 0))
                for lab_index in range(lab_credits):
                    for batch_num, batch_group_size in enumerate(batch_sizes, 1):
                        batch_name = f"{group['name']}-B{batch_num}"
                        self.class_sessions.append(
                            {
                                "id": session_id,
                                "subject": subject_name,
                                "lab_index": lab_index + 1,
                                "group": group["name"],
                                "batch": batch_name,
                                "batch_num": batch_num,
                                "type": "Lab",
                                "course_type": course_type,
                                "duration": 2,
                                "group_size": batch_group_size,
                                "workload": 2,
                                "program": group.get("program", "FYUP"),
                            }
                        )
                        session_id += 1

        print(f"   Total sessions: {len(self.class_sessions)}")
        return self.class_sessions

    def create_variables(self) -> None:
        """Create CP-SAT decision variables."""
        print("   Creating variables...")

        if not self.rooms:
            raise ValueError("At least one room is required.")
        if not self.faculty:
            raise ValueError("At least one faculty member is required.")

        for session in self.class_sessions:
            sid = session["id"]
            duration = session["duration"]
            self.variables[sid] = {
                "day": self.model.NewIntVar(0, len(self.days) - 1, f"day_{sid}"),
                "slot": self.model.NewIntVar(0, self.slots_per_day - duration, f"slot_{sid}"),
                "room": self.model.NewIntVar(0, len(self.rooms) - 1, f"room_{sid}"),
                "faculty": self.model.NewIntVar(0, len(self.faculty) - 1, f"faculty_{sid}"),
                "duration": duration,
            }

    def add_hard_constraints(self) -> None:
        """Add non-negotiable scheduling constraints."""
        print("   Adding hard constraints...")

        self._block_lunch_crossings()
        self._assign_fixed_theory_rooms()
        self._add_room_constraints()
        self._add_faculty_qualification_constraints()
        self._add_faculty_workload_constraints()
        self._add_no_clash_intervals()
        self._enforce_parallel_labs()
        self._add_theory_spread_and_teacher_stability()
        self._add_backlog_constraints()

    def add_soft_constraints_for_compactness(self) -> None:
        """Add quality objectives for student and teacher comfort."""
        print("   Adding comfort and compactness objectives...")

        terms: list[Any] = []
        cfg = self.comfort_config

        self._add_late_slot_penalties(terms, cfg["late_slot_weight"])
        self._add_student_comfort_penalties(terms)
        self._add_faculty_comfort_penalties(terms)
        self._add_backlog_overlap_penalties(terms, cfg["backlog_overlap_weight"])

        if self.faculty_load_vars:
            max_load = self.model.NewIntVar(0, 200, "max_teaching_load")
            self.model.AddMaxEquality(max_load, list(self.faculty_load_vars.values()))
            terms.append(max_load * 2)

        self.model.Minimize(sum(terms) if terms else 0)
        print("   Optimization objective set")

    def solve(self, time_limit: int = 300) -> list[dict[str, Any]] | None:
        """Solve the model and extract the timetable."""
        print(f"   Solving (timeout: {time_limit}s)...")

        solver = cp_model.CpSolver()
        solver.parameters.max_time_in_seconds = time_limit
        solver.parameters.num_search_workers = 8
        solver.parameters.random_seed = 7
        solver.parameters.relative_gap_limit = 0.02

        status = solver.Solve(self.model)
        self.solver_stats = {
            "status": solver.StatusName(status),
            "status_code": int(status),
            "wall_time_seconds": solver.WallTime(),
            "objective_value": solver.ObjectiveValue()
            if status in (cp_model.OPTIMAL, cp_model.FEASIBLE)
            else None,
            "best_objective_bound": solver.BestObjectiveBound(),
            "num_conflicts": solver.NumConflicts(),
            "num_branches": solver.NumBranches(),
        }

        if status in (cp_model.OPTIMAL, cp_model.FEASIBLE):
            print(f"   Solution found. Status: {solver.StatusName(status)}")
            return self._extract_solution(solver)

        print(f"   No solution: {solver.StatusName(status)}")
        return None

    def _subject_by_name(self, subject_name: str) -> dict[str, Any] | None:
        return next((subject for subject in self.subjects if subject["name"] == subject_name), None)

    def _block_lunch_crossings(self) -> None:
        for session in self.class_sessions:
            sid = session["id"]
            duration = session["duration"]
            for start_slot in range(self.slots_per_day - duration + 1):
                if start_slot <= self.lunch_slot < start_slot + duration:
                    self.model.Add(self.variables[sid]["slot"] != start_slot)

    def _assign_fixed_theory_rooms(self) -> None:
        """Assign one capacity-compatible theory room to each section."""
        print("      Assigning fixed theory rooms to sections...")

        theory_room_ids = [
            rid for rid, room in enumerate(self.rooms) if room["type"] in ("Theory", "Both")
        ]
        if not theory_room_ids:
            raise ValueError("No theory-capable rooms are available.")

        next_room_index = 0
        for group in self.student_groups:
            compatible = [
                rid for rid in theory_room_ids if self.rooms[rid]["capacity"] >= group["size"]
            ]
            if not compatible:
                raise ValueError(
                    f"No theory room can hold {group['name']} ({group['size']} students)."
                )

            room_id = compatible[next_room_index % len(compatible)]
            self.group_theory_rooms[group["name"]] = room_id
            next_room_index += 1
            print(f"         {group['name']} -> {self.rooms[room_id]['name']}")

    def _add_room_constraints(self) -> None:
        for session in self.class_sessions:
            sid = session["id"]
            allowed: list[int] = []

            if session["type"] == "Theory":
                room_id = self.group_theory_rooms.get(session["group"])
                if room_id is not None and self.rooms[room_id]["capacity"] >= session["group_size"]:
                    allowed = [room_id]
            else:
                allowed = [
                    rid
                    for rid, room in enumerate(self.rooms)
                    if room["type"] in ("Lab", "Both") and room["capacity"] >= session["group_size"]
                ]

            if not allowed:
                raise ValueError(
                    f"No valid room for {session['type']} session {session['subject']} "
                    f"({session['group']}, size {session['group_size']})."
                )

            self.model.AddAllowedAssignments(
                [self.variables[sid]["room"]],
                [[room_id] for room_id in allowed],
            )

    def _add_faculty_qualification_constraints(self) -> None:
        for session in self.class_sessions:
            sid = session["id"]
            subject = session["subject"]
            qualified = [
                fid for fid, fac in enumerate(self.faculty) if subject in fac.get("subjects", [])
            ]

            if not qualified:
                raise ValueError(f"No qualified faculty found for subject '{subject}'.")

            self.model.AddAllowedAssignments(
                [self.variables[sid]["faculty"]],
                [[fid] for fid in qualified],
            )

    def _add_faculty_workload_constraints(self) -> None:
        for fid, fac in enumerate(self.faculty):
            raw_max = int(fac.get("max_hours", FACULTY_TYPE_LIMITS.get(fac["type"], 20)))

            if "reserved_hours" in fac and (
                "reserved_internship_hours" not in fac and "reserved_project_hours" not in fac
            ):
                reserved_total = int(fac["reserved_hours"])
                reserved_internship = min(1, reserved_total)
                reserved_project = max(reserved_total - reserved_internship, 0)
            else:
                reserved_internship = int(fac.get("reserved_internship_hours", 1))
                reserved_project = int(fac.get("reserved_project_hours", 1))
                reserved_total = reserved_internship + reserved_project

            effective_max = max(raw_max - reserved_total, 0)
            fac["raw_max_hours"] = raw_max
            fac["reserved_internship_hours"] = reserved_internship
            fac["reserved_project_hours"] = reserved_project
            fac["reserved_hours"] = reserved_total
            fac["effective_max"] = effective_max

            contributions = []
            for session in self.class_sessions:
                sid = session["id"]
                is_this_faculty = self._get_is_faculty(sid, fid)
                contributions.append(session["workload"] * is_this_faculty)

            load_var = self.model.NewIntVar(0, sum(s["workload"] for s in self.class_sessions), f"load_{fid}")
            self.model.Add(load_var == sum(contributions))
            self.model.Add(load_var <= effective_max)
            self.faculty_load_vars[fid] = load_var

    def _add_no_clash_intervals(self) -> None:
        total_slots = len(self.days) * self.slots_per_day

        for sid, vars_for_session in self.variables.items():
            abs_start = self.model.NewIntVar(0, total_slots - 1, f"abs_{sid}")
            self.model.Add(abs_start == vars_for_session["day"] * self.slots_per_day + vars_for_session["slot"])
            vars_for_session["abs_start"] = abs_start
            vars_for_session["interval"] = self.model.NewIntervalVar(
                abs_start,
                vars_for_session["duration"],
                abs_start + vars_for_session["duration"],
                f"int_{sid}",
            )

        group_intervals: dict[str, list[Any]] = defaultdict(list)
        group_batches: dict[str, set[str]] = defaultdict(set)

        for session in self.class_sessions:
            if session["batch"]:
                group_batches[session["group"]].add(session["batch"])

        for session in self.class_sessions:
            sid = session["id"]
            interval = self.variables[sid]["interval"]

            if session["type"] == "Theory":
                batches = group_batches.get(session["group"]) or {session["group"]}
                for batch_name in batches:
                    group_intervals[batch_name].append(interval)
            elif session["batch"]:
                group_intervals[session["batch"]].append(interval)

        for intervals in group_intervals.values():
            self.model.AddNoOverlap(intervals)

        room_intervals: dict[int, list[Any]] = defaultdict(list)
        for session in self.class_sessions:
            sid = session["id"]
            interval = self.variables[sid]["interval"]

            for rid in range(len(self.rooms)):
                is_room = self.model.NewBoolVar(f"room_{sid}_{rid}")
                self.model.Add(self.variables[sid]["room"] == rid).OnlyEnforceIf(is_room)
                self.model.Add(self.variables[sid]["room"] != rid).OnlyEnforceIf(is_room.Not())
                room_intervals[rid].append(
                    self.model.NewOptionalIntervalVar(
                        interval.StartExpr(),
                        interval.SizeExpr(),
                        interval.EndExpr(),
                        is_room,
                        f"opt_room_{sid}_{rid}",
                    )
                )

        for intervals in room_intervals.values():
            self.model.AddNoOverlap(intervals)

        faculty_intervals: dict[int, list[Any]] = defaultdict(list)
        for session in self.class_sessions:
            sid = session["id"]
            interval = self.variables[sid]["interval"]

            for fid in range(len(self.faculty)):
                is_faculty = self._get_is_faculty(sid, fid)
                faculty_intervals[fid].append(
                    self.model.NewOptionalIntervalVar(
                        interval.StartExpr(),
                        interval.SizeExpr(),
                        interval.EndExpr(),
                        is_faculty,
                        f"opt_fac_{sid}_{fid}",
                    )
                )

        for intervals in faculty_intervals.values():
            self.model.AddNoOverlap(intervals)

    def _enforce_parallel_labs(self) -> None:
        """Use Latin-rotation lab blocks for each section.

        For a section with three practical batches and four lab subjects, each lab round
        has all three batches in labs at the same day/slot, and the subjects are all
        different. Across rounds every batch attends every required lab subject.
        """
        print("      Setting up synchronized practical rotations...")

        sessions_by_key: dict[tuple[str, int, str, int], dict[str, Any]] = {}
        for session in self.class_sessions:
            if session["type"] == "Lab":
                sessions_by_key[
                    (
                        session["group"],
                        int(session["batch_num"]),
                        session["subject"],
                        int(session.get("lab_index", 1)),
                    )
                ] = session

        for group in self.student_groups:
            group_name = group["name"]
            group_labs = [s for s in self.class_sessions if s["group"] == group_name and s["type"] == "Lab"]
            if not group_labs:
                continue

            batch_nums = sorted({int(s["batch_num"]) for s in group_labs})
            lab_subjects = [
                subject_name
                for subject_name in group.get("subjects", [])
                if self._subject_by_name(subject_name) and int(self._subject_by_name(subject_name).get("lab_credits", 0)) > 0
            ]
            lab_indices = sorted({int(s.get("lab_index", 1)) for s in group_labs})

            if len(batch_nums) < 2:
                continue

            for lab_index in lab_indices:
                if len(lab_subjects) >= len(batch_nums):
                    rotation_rounds = []
                    for round_index in range(len(lab_subjects)):
                        rotation_rounds.append(
                            [
                                (
                                    batch_num,
                                    lab_subjects[(round_index + batch_offset) % len(lab_subjects)],
                                )
                                for batch_offset, batch_num in enumerate(batch_nums)
                            ]
                        )
                else:
                    rotation_rounds = []
                    for round_index in range(len(batch_nums)):
                        rotation_rounds.append(
                            [
                                (
                                    batch_nums[(round_index + subject_offset) % len(batch_nums)],
                                    subject,
                                )
                                for subject_offset, subject in enumerate(lab_subjects)
                            ]
                        )

                for rotation_round in rotation_rounds:
                    round_sessions: list[dict[str, Any]] = []
                    for batch_num, subject in rotation_round:
                        session = sessions_by_key.get((group_name, batch_num, subject, lab_index))
                        if session:
                            round_sessions.append(session)

                    if len(round_sessions) != len(rotation_round):
                        continue

                    anchor = round_sessions[0]["id"]
                    for session in round_sessions[1:]:
                        sid = session["id"]
                        self.model.Add(self.variables[sid]["day"] == self.variables[anchor]["day"])
                        self.model.Add(self.variables[sid]["slot"] == self.variables[anchor]["slot"])

                    self.model.AddAllDifferent([self.variables[s["id"]]["room"] for s in round_sessions])

    def _add_theory_spread_and_teacher_stability(self) -> None:
        subject_groups: dict[tuple[str, str], list[int]] = defaultdict(list)
        for session in self.class_sessions:
            if session["type"] == "Theory":
                subject_groups[(session["subject"], session["group"])].append(session["id"])

        for session_ids in subject_groups.values():
            if len(session_ids) > 1:
                self.model.AddAllDifferent([self.variables[sid]["day"] for sid in session_ids])
                for left, right in zip(session_ids, session_ids[1:]):
                    self.model.Add(self.variables[left]["faculty"] == self.variables[right]["faculty"])

        lab_subject_groups: dict[tuple[str, str], list[int]] = defaultdict(list)
        for session in self.class_sessions:
            if session["type"] == "Lab":
                lab_subject_groups[(session["subject"], session["group"])].append(session["id"])

        for session_ids in lab_subject_groups.values():
            if len(session_ids) > 1:
                for left, right in zip(session_ids, session_ids[1:]):
                    self.model.Add(self.variables[left]["faculty"] == self.variables[right]["faculty"])

    def _add_backlog_constraints(self) -> None:
        if not self.backlog_students:
            return

        print("      Adding backlog-student clash protection preferences...")

        for target in self._normalize_backlog_students():
            current_sessions = self._sessions_for_current_student(target.current_group, target.current_batch)
            target_group = target.target_group or self._infer_backlog_target_group(
                target.current_group, target.subject
            )
            target_batch = target.target_batch or self._infer_backlog_target_batch(
                target.current_batch, target_group
            )

            if not target_group:
                self.backlog_warnings.append(
                    f"{target.student_name}: no junior group found for backlog subject {target.subject}."
                )
                continue

            backlog_sessions = self._sessions_for_backlog_subject(
                target.subject,
                target_group,
                target_batch,
            )
            if not backlog_sessions:
                self.backlog_warnings.append(
                    f"{target.student_name}: no sessions found for {target.subject} in {target_group}."
                )
                continue

            self._register_backlog_overlap_terms(current_sessions, backlog_sessions)

            self.backlog_targets.append(
                BacklogTarget(
                    student_name=target.student_name,
                    current_group=target.current_group,
                    current_batch=target.current_batch,
                    subject=target.subject,
                    target_group=target_group,
                    target_batch=target_batch,
                )
            )

    def _register_backlog_overlap_terms(
        self,
        current_sessions: list[dict[str, Any]],
        backlog_sessions: list[dict[str, Any]],
    ) -> None:
        for current in current_sessions:
            for backlog in backlog_sessions:
                for day in range(len(self.days)):
                    for slot in self.teaching_slots:
                        current_cover = self._get_session_covers_slot(current["id"], day, slot)
                        backlog_cover = self._get_session_covers_slot(backlog["id"], day, slot)
                        if current_cover is None or backlog_cover is None:
                            continue
                        overlap = self.model.NewBoolVar(
                            f"backlog_overlap_{len(self.backlog_overlap_terms)}"
                        )
                        self.model.AddBoolAnd([current_cover, backlog_cover]).OnlyEnforceIf(overlap)
                        self.model.AddBoolOr(
                            [current_cover.Not(), backlog_cover.Not(), overlap]
                        )
                        self.backlog_overlap_terms.append(overlap)

    def _add_backlog_overlap_penalties(self, terms: list[Any], weight: int) -> None:
        if weight <= 0 or not self.backlog_overlap_terms:
            return
        terms.extend(overlap * weight for overlap in self.backlog_overlap_terms)

    def _normalize_backlog_students(self) -> list[BacklogTarget]:
        normalized: list[BacklogTarget] = []
        for record in self.backlog_students:
            student_name = record.get("name") or record.get("id") or "Backlog student"
            current_group = record.get("current_group") or record.get("group")
            current_batch = record.get("current_batch") or record.get("batch")
            raw_backlogs = (
                record.get("backlogs")
                or record.get("backlog_subjects")
                or record.get("subjects")
                or []
            )

            if isinstance(raw_backlogs, (str, dict)):
                raw_backlogs = [raw_backlogs]

            if not current_group:
                self.backlog_warnings.append(f"{student_name}: current_group is missing.")
                continue

            for item in raw_backlogs:
                if isinstance(item, str):
                    normalized.append(
                        BacklogTarget(student_name, current_group, current_batch, item, None, None)
                    )
                elif isinstance(item, dict) and item.get("subject"):
                    normalized.append(
                        BacklogTarget(
                            student_name=student_name,
                            current_group=current_group,
                            current_batch=current_batch,
                            subject=item["subject"],
                            target_group=item.get("target_group"),
                            target_batch=item.get("target_batch"),
                        )
                    )
        return normalized

    def _sessions_for_current_student(
        self,
        current_group: str,
        current_batch: str | None,
    ) -> list[dict[str, Any]]:
        sessions = []
        for session in self.class_sessions:
            if session["group"] != current_group:
                continue
            if session["type"] == "Theory":
                sessions.append(session)
            elif current_batch is None or session["batch"] == current_batch:
                sessions.append(session)
        return sessions

    def _sessions_for_backlog_subject(
        self,
        subject: str,
        target_group: str,
        target_batch: str | None,
    ) -> list[dict[str, Any]]:
        sessions = []
        for session in self.class_sessions:
            if session["group"] != target_group or session["subject"] != subject:
                continue
            if session["type"] == "Theory":
                sessions.append(session)
            elif target_batch is None or session["batch"] == target_batch:
                sessions.append(session)
        return sessions

    def _infer_backlog_target_group(self, current_group: str, subject: str) -> str | None:
        current_year = self._extract_year(current_group)
        current_section = current_group.rsplit("-", 1)[-1] if "-" in current_group else None
        candidates = [
            group["name"]
            for group in self.student_groups
            if subject in group.get("subjects", []) and group["name"] != current_group
        ]

        if current_year is not None:
            junior_candidates = [
                name for name in candidates if (self._extract_year(name) or 99) < current_year
            ]
            if junior_candidates:
                candidates = junior_candidates

        if current_section:
            same_section = [name for name in candidates if name.endswith(f"-{current_section}")]
            if same_section:
                candidates = same_section

        return sorted(candidates, key=lambda name: self._extract_year(name) or 99)[0] if candidates else None

    def _infer_backlog_target_batch(
        self,
        current_batch: str | None,
        target_group: str | None,
    ) -> str | None:
        if not current_batch or not target_group:
            return None
        match = re.search(r"-B(\d+)$", current_batch)
        if not match:
            return None
        return f"{target_group}-B{match.group(1)}"

    @staticmethod
    def _extract_year(group_name: str) -> int | None:
        match = re.search(r"\b(\d+)-[A-Za-z]\b", group_name)
        return int(match.group(1)) if match else None

    def _add_late_slot_penalties(self, terms: list[Any], weight: int) -> None:
        if weight <= 0:
            return

        for session in self.class_sessions:
            sid = session["id"]
            for slot in range(self.slots_per_day):
                if slot == self.lunch_slot:
                    continue
                slot_bool = self._get_is_slot(sid, slot)
                normalized_slot = slot if slot < self.lunch_slot else slot - 1
                duration_weight = 2 if session["type"] == "Lab" else 1
                terms.append(slot_bool * normalized_slot * weight * duration_weight)

    def _add_student_comfort_penalties(self, terms: list[Any]) -> None:
        cfg = self.comfort_config
        cohorts = self._build_student_cohorts()

        for cohort_name, sessions in cohorts.items():
            for day in range(len(self.days)):
                occupied = {
                    slot: self._get_cohort_occupied(cohort_name, sessions, day, slot)
                    for slot in self.teaching_slots
                }

                daily_load = self.model.NewIntVar(0, len(self.teaching_slots), f"load_{cohort_name}_{day}")
                self.model.Add(daily_load == sum(occupied.values()))
                excess = self.model.NewIntVar(0, len(self.teaching_slots), f"daily_excess_{cohort_name}_{day}")
                self.model.Add(excess >= daily_load - cfg["max_student_hours_per_day"])
                terms.append(excess * cfg["student_daily_overload_weight"])

                for slot in self.teaching_slots:
                    before_slots = [s for s in self.teaching_slots if s < slot]
                    after_slots = [s for s in self.teaching_slots if s > slot]

                    if before_slots and after_slots:
                        before = self.model.NewBoolVar(f"before_{cohort_name}_{day}_{slot}")
                        after = self.model.NewBoolVar(f"after_{cohort_name}_{day}_{slot}")
                        self.model.AddMaxEquality(before, [occupied[s] for s in before_slots])
                        self.model.AddMaxEquality(after, [occupied[s] for s in after_slots])

                        gap = self.model.NewBoolVar(f"gap_{cohort_name}_{day}_{slot}")
                        self.model.AddBoolAnd([before, after, occupied[slot].Not()]).OnlyEnforceIf(gap)
                        self.model.AddBoolOr([before.Not(), after.Not(), occupied[slot], gap])
                        terms.append(gap * cfg["student_gap_weight"])

                    prev_occ = occupied.get(slot - 1)
                    next_occ = occupied.get(slot + 1)
                    isolated = self.model.NewBoolVar(f"isolated_{cohort_name}_{day}_{slot}")
                    blockers = [occupied[slot]]
                    reverse_or = [occupied[slot].Not(), isolated]
                    if prev_occ is not None:
                        blockers.append(prev_occ.Not())
                        reverse_or.append(prev_occ)
                    if next_occ is not None:
                        blockers.append(next_occ.Not())
                        reverse_or.append(next_occ)
                    self.model.AddBoolAnd(blockers).OnlyEnforceIf(isolated)
                    self.model.AddBoolOr(reverse_or)
                    terms.append(isolated * cfg["isolated_class_weight"])

    def _add_faculty_comfort_penalties(self, terms: list[Any]) -> None:
        cfg = self.comfort_config

        for fid, fac in enumerate(self.faculty):
            for day in range(len(self.days)):
                occupied = {
                    slot: self._get_faculty_occupied(fid, day, slot)
                    for slot in self.teaching_slots
                }

                daily_load = self.model.NewIntVar(0, len(self.teaching_slots), f"fac_load_{fid}_{day}")
                self.model.Add(daily_load == sum(occupied.values()))
                excess = self.model.NewIntVar(0, len(self.teaching_slots), f"fac_excess_{fid}_{day}")
                self.model.Add(excess >= daily_load - cfg["max_faculty_hours_per_day"])
                terms.append(excess * cfg["faculty_daily_overload_weight"])

                for slot in self.teaching_slots:
                    before_slots = [s for s in self.teaching_slots if s < slot]
                    after_slots = [s for s in self.teaching_slots if s > slot]
                    if not before_slots or not after_slots:
                        continue

                    before = self.model.NewBoolVar(f"fac_before_{fid}_{day}_{slot}")
                    after = self.model.NewBoolVar(f"fac_after_{fid}_{day}_{slot}")
                    self.model.AddMaxEquality(before, [occupied[s] for s in before_slots])
                    self.model.AddMaxEquality(after, [occupied[s] for s in after_slots])

                    gap = self.model.NewBoolVar(f"fac_gap_{fid}_{day}_{slot}")
                    self.model.AddBoolAnd([before, after, occupied[slot].Not()]).OnlyEnforceIf(gap)
                    self.model.AddBoolOr([before.Not(), after.Not(), occupied[slot], gap])
                    terms.append(gap * cfg["faculty_gap_weight"])

    def _build_student_cohorts(self) -> dict[str, list[dict[str, Any]]]:
        cohorts: dict[str, list[dict[str, Any]]] = defaultdict(list)
        batches_by_group: dict[str, set[str]] = defaultdict(set)

        for session in self.class_sessions:
            if session["batch"]:
                batches_by_group[session["group"]].add(session["batch"])

        for group in self.student_groups:
            group_name = group["name"]
            batches = sorted(batches_by_group[group_name]) or [group_name]
            for batch in batches:
                for session in self.class_sessions:
                    if session["group"] != group_name:
                        continue
                    if session["type"] == "Theory" or session["batch"] == batch:
                        cohorts[batch].append(session)

        return cohorts

    def _get_cohort_occupied(
        self,
        cohort_name: str,
        sessions: list[dict[str, Any]],
        day: int,
        slot: int,
    ) -> Any:
        covers = [
            self._get_session_covers_slot(session["id"], day, slot)
            for session in sessions
            if self._get_session_covers_slot(session["id"], day, slot) is not None
        ]
        occupied = self.model.NewBoolVar(f"occ_{cohort_name}_{day}_{slot}")
        if covers:
            self.model.AddMaxEquality(occupied, covers)
        else:
            self.model.Add(occupied == 0)
        return occupied

    def _get_faculty_occupied(self, fid: int, day: int, slot: int) -> Any:
        covers = []
        for session in self.class_sessions:
            sid = session["id"]
            faculty_cover = self._get_faculty_covers_slot(sid, fid, day, slot)
            if faculty_cover is not None:
                covers.append(faculty_cover)

        occupied = self.model.NewBoolVar(f"fac_occ_{fid}_{day}_{slot}")
        if covers:
            self.model.AddMaxEquality(occupied, covers)
        else:
            self.model.Add(occupied == 0)
        return occupied

    def _get_is_day(self, sid: int, day: int) -> Any:
        key = (sid, day)
        if key not in self._day_bool_cache:
            var = self.model.NewBoolVar(f"is_day_{sid}_{day}")
            self.model.Add(self.variables[sid]["day"] == day).OnlyEnforceIf(var)
            self.model.Add(self.variables[sid]["day"] != day).OnlyEnforceIf(var.Not())
            self._day_bool_cache[key] = var
        return self._day_bool_cache[key]

    def _get_is_slot(self, sid: int, slot: int) -> Any:
        key = (sid, slot)
        if key not in self._slot_bool_cache:
            var = self.model.NewBoolVar(f"is_slot_{sid}_{slot}")
            self.model.Add(self.variables[sid]["slot"] == slot).OnlyEnforceIf(var)
            self.model.Add(self.variables[sid]["slot"] != slot).OnlyEnforceIf(var.Not())
            self._slot_bool_cache[key] = var
        return self._slot_bool_cache[key]

    def _get_starts_at(self, sid: int, day: int, slot: int) -> Any:
        key = (sid, day, slot)
        if key not in self._start_bool_cache:
            is_day = self._get_is_day(sid, day)
            is_slot = self._get_is_slot(sid, slot)
            starts = self.model.NewBoolVar(f"starts_{sid}_{day}_{slot}")
            self.model.AddBoolAnd([is_day, is_slot]).OnlyEnforceIf(starts)
            self.model.AddBoolOr([is_day.Not(), is_slot.Not(), starts])
            self._start_bool_cache[key] = starts
        return self._start_bool_cache[key]

    def _get_session_covers_slot(self, sid: int, day: int, slot: int) -> Any | None:
        key = (sid, day, slot)
        if key in self._cover_bool_cache:
            return self._cover_bool_cache[key]

        duration = self.variables[sid]["duration"]
        possible_starts = [
            start
            for start in range(self.slots_per_day - duration + 1)
            if start <= slot < start + duration
        ]
        if not possible_starts:
            return None

        start_bools = [self._get_starts_at(sid, day, start) for start in possible_starts]
        covers = self.model.NewBoolVar(f"covers_{sid}_{day}_{slot}")
        self.model.AddMaxEquality(covers, start_bools)
        self._cover_bool_cache[key] = covers
        return covers

    def _get_is_faculty(self, sid: int, fid: int) -> Any:
        key = (sid, fid)
        if key not in self._faculty_bool_cache:
            is_faculty = self.model.NewBoolVar(f"is_fac_{sid}_{fid}")
            self.model.Add(self.variables[sid]["faculty"] == fid).OnlyEnforceIf(is_faculty)
            self.model.Add(self.variables[sid]["faculty"] != fid).OnlyEnforceIf(is_faculty.Not())
            self._faculty_bool_cache[key] = is_faculty
        return self._faculty_bool_cache[key]

    def _get_faculty_covers_slot(self, sid: int, fid: int, day: int, slot: int) -> Any | None:
        key = (sid, fid, day, slot)
        if key in self._faculty_cover_cache:
            return self._faculty_cover_cache[key]

        session_cover = self._get_session_covers_slot(sid, day, slot)
        if session_cover is None:
            return None

        is_faculty = self._get_is_faculty(sid, fid)
        faculty_cover = self.model.NewBoolVar(f"fac_covers_{sid}_{fid}_{day}_{slot}")
        self.model.AddBoolAnd([session_cover, is_faculty]).OnlyEnforceIf(faculty_cover)
        self.model.AddBoolOr([session_cover.Not(), is_faculty.Not(), faculty_cover])
        self._faculty_cover_cache[key] = faculty_cover
        return faculty_cover

    def _extract_solution(self, solver: cp_model.CpSolver) -> list[dict[str, Any]]:
        solution = []
        for session in self.class_sessions:
            sid = session["id"]
            day = solver.Value(self.variables[sid]["day"])
            start_slot = solver.Value(self.variables[sid]["slot"])
            room_id = solver.Value(self.variables[sid]["room"])
            faculty_id = solver.Value(self.variables[sid]["faculty"])
            end_slot = start_slot + session["duration"]

            solution.append(
                {
                    "session_id": sid,
                    "subject": session["subject"],
                    "type": session["type"],
                    "course_type": session.get("course_type", "Major"),
                    "group": session["group"],
                    "batch": session["batch"],
                    "batch_num": session.get("batch_num"),
                    "program": session.get("program", "FYUP"),
                    "day": day,
                    "day_name": self.days[day],
                    "start_slot": start_slot,
                    "end_slot": end_slot,
                    "time": self.time_labels[start_slot],
                    "duration": session["duration"],
                    "workload": session["workload"],
                    "room_id": room_id,
                    "room": self.rooms[room_id]["name"],
                    "room_type": self.rooms[room_id]["type"],
                    "faculty_id": faculty_id,
                    "faculty": self.faculty[faculty_id]["name"],
                    "faculty_type": self.faculty[faculty_id]["type"],
                }
            )

        return solution


class Layer3ReportGenerator:
    """Excel report generation and analytics."""

    def __init__(
        self,
        solution: list[dict[str, Any]],
        subjects: list[dict[str, Any]],
        faculty: list[dict[str, Any]],
        rooms: list[dict[str, Any]],
        student_groups: list[dict[str, Any]],
        days: list[str],
        time_labels: list[str],
        backlog_targets: list[BacklogTarget] | None = None,
        backlog_warnings: list[str] | None = None,
    ) -> None:
        self.solution = solution
        self.subjects = subjects
        self.faculty = faculty
        self.rooms = rooms
        self.student_groups = student_groups
        self.days = days
        self.time_labels = time_labels
        self.backlog_targets = backlog_targets or []
        self.backlog_warnings = backlog_warnings or []

        self.header_fill = PatternFill(start_color="366092", end_color="366092", fill_type="solid")
        self.header_font = Font(color="FFFFFF", bold=True, size=11)
        self.title_font = Font(bold=True, size=14, color="1F4E78")
        self.subheader_fill = PatternFill(start_color="D9E1F2", end_color="D9E1F2", fill_type="solid")
        self.theory_fill = PatternFill(start_color="E2EFDA", end_color="E2EFDA", fill_type="solid")
        self.lab_fill = PatternFill(start_color="FCE4D6", end_color="FCE4D6", fill_type="solid")
        self.lunch_fill = PatternFill(start_color="FFF2CC", end_color="FFF2CC", fill_type="solid")
        self.warning_fill = PatternFill(start_color="FFC7CE", end_color="FFC7CE", fill_type="solid")
        self.ok_fill = PatternFill(start_color="C6EFCE", end_color="C6EFCE", fill_type="solid")
        self.thin_border = Border(
            left=Side(style="thin"),
            right=Side(style="thin"),
            top=Side(style="thin"),
            bottom=Side(style="thin"),
        )

    def export_excel(self, filename: str = "timetable_enhanced.xlsx") -> None:
        print("\nGenerating Excel report...")

        wb = Workbook()
        self._create_summary_dashboard(wb)

        sections = sorted({entry["group"] for entry in self.solution})
        for section in sections:
            entries = [entry for entry in self.solution if entry["group"] == section]
            ws = wb.create_sheet(self._safe_sheet_name(f"Section {section}"))
            self._create_section_timetable(ws, section, entries)

        batches = sorted({entry["batch"] for entry in self.solution if entry["batch"]})
        for batch in batches:
            batch_entries = [entry for entry in self.solution if entry.get("batch") == batch]
            group_name = batch.rsplit("-", 1)[0]
            theory_entries = [
                entry
                for entry in self.solution
                if entry["group"] == group_name and entry["type"] == "Theory"
            ]
            ws = wb.create_sheet(self._safe_sheet_name(f"Batch {batch}"))
            self._create_batch_timetable(ws, batch, batch_entries + theory_entries)

        self._create_faculty_workload_sheet(wb)
        self._create_room_utilization_sheet(wb)
        self._create_lab_verification_sheet(wb)
        self._create_backlog_sheet(wb)

        if "Sheet" in wb.sheetnames:
            wb.remove(wb["Sheet"])

        output = Path(filename)
        output.parent.mkdir(parents=True, exist_ok=True)
        wb.save(output)
        print(f"   Excel saved: {output}")
        self._print_analytics_summary()

    def _create_summary_dashboard(self, wb: Workbook) -> None:
        ws = wb.active
        ws.title = "Summary Dashboard"

        ws.merge_cells("A1:F1")
        title = ws["A1"]
        title.value = "NEP 2020 Timetable - Summary Dashboard"
        title.font = Font(bold=True, size=16, color="1F4E78")
        title.alignment = Alignment(horizontal="center", vertical="center")
        ws.row_dimensions[1].height = 30

        row = 3
        comfort = self._student_comfort_metrics()
        metrics = [
            ("Total Sections", len({entry["group"] for entry in self.solution})),
            ("Total Students", sum(group["size"] for group in self.student_groups)),
            ("Total Subjects", len(self.subjects)),
            ("Total Faculty", len(self.faculty)),
            ("Total Rooms", len(self.rooms)),
            ("Total Classes", len(self.solution)),
            ("Student Idle Gap Slots", comfort["gap_slots"]),
            ("Isolated Student Classes", comfort["isolated_classes"]),
            ("Backlog Protected Subjects", len(self.backlog_targets)),
        ]

        for label, value in metrics:
            ws.cell(row, 1, label).font = Font(bold=True, size=11)
            ws.cell(row, 2, value).font = Font(size=11)
            ws.cell(row, 2).alignment = Alignment(horizontal="right")
            row += 1

        row += 1
        ws.cell(row, 1, "Faculty Workload Summary").font = Font(bold=True, size=12, color="1F4E78")
        row += 1

        headers = [
            "Faculty",
            "Type",
            "Teaching Hrs",
            "Reserved Hrs",
            "Total Working Hrs",
            "Raw Max Hrs",
            "Utilization %",
        ]
        self._write_header(ws, row, headers)
        row += 1

        for fac in self.faculty:
            teaching = sum(entry["workload"] for entry in self.solution if entry["faculty"] == fac["name"])
            reserved = int(fac.get("reserved_hours", 2))
            total_working = teaching + reserved
            raw_max = int(fac.get("raw_max_hours", FACULTY_TYPE_LIMITS.get(fac["type"], 20)))
            utilization = (total_working / raw_max * 100) if raw_max else 0

            values = [
                fac["name"],
                fac["type"],
                teaching,
                reserved,
                total_working,
                raw_max,
                f"{utilization:.1f}%",
            ]
            for col, value in enumerate(values, 1):
                ws.cell(row, col, value)
                ws.cell(row, col).border = self.thin_border
                ws.cell(row, col).alignment = Alignment(horizontal="center", vertical="center", wrap_text=True)
            self._color_utilization(ws.cell(row, 7), utilization)
            row += 1

        widths = [30, 24, 14, 14, 18, 14, 14]
        for col, width in enumerate(widths, 1):
            ws.column_dimensions[get_column_letter(col)].width = width

        if row > 6:
            chart = BarChart()
            chart.title = "Faculty Working Hours"
            chart.y_axis.title = "Hours"
            chart.x_axis.title = "Faculty"
            data = Reference(ws, min_col=5, min_row=15, max_row=row - 1)
            cats = Reference(ws, min_col=1, min_row=15, max_row=row - 1)
            chart.add_data(data, titles_from_data=False)
            chart.set_categories(cats)
            chart.height = 8
            chart.width = 16
            ws.add_chart(chart, "I3")

    def _create_section_timetable(self, ws: Any, name: str, entries: list[dict[str, Any]]) -> None:
        self._setup_timetable_sheet(ws, f"{name} - Timetable")
        schedule_map = self._build_schedule_map(entries)

        for day_idx in range(len(self.days)):
            for slot in range(8):
                row = slot + 3
                col = day_idx + 2
                cell = ws.cell(row, col)

                if slot == 3:
                    self._write_lunch_cell(cell)
                    continue

                slot_entries = schedule_map.get((day_idx, slot), [])
                if not slot_entries:
                    self._write_empty_cell(cell)
                    continue

                first = slot_entries[0]
                if first["type"] == "Lab" and first["duration"] == 2:
                    if slot != first["start_slot"]:
                        continue
                    ws.merge_cells(start_row=row, start_column=col, end_row=row + 1, end_column=col)
                    merged_cell = ws.cell(row, col)
                    lines = []
                    for entry in sorted(slot_entries, key=lambda item: item.get("batch_num") or 0):
                        batch_label = f"B{entry['batch_num']}" if entry.get("batch_num") else ""
                        lines.append(f"{batch_label}: {entry['subject']}")
                        lines.append(f"{entry['faculty']} | {entry['room']}")
                    lines.append("2 Hours Lab")
                    merged_cell.value = "\n".join(lines)
                    self._style_class_cell(merged_cell, self.lab_fill)
                else:
                    lines = []
                    for entry in slot_entries:
                        lines.append(entry["subject"])
                        lines.append(f"{entry['faculty']} | {entry['room']}")
                    cell.value = "\n".join(lines)
                    self._style_class_cell(cell, self.theory_fill)

    def _create_batch_timetable(self, ws: Any, batch_name: str, entries: list[dict[str, Any]]) -> None:
        self._setup_timetable_sheet(ws, f"{batch_name} - Batch Timetable")
        schedule_map = self._build_schedule_map(
            [entry for entry in entries if entry["type"] == "Theory" or entry.get("batch") == batch_name]
        )

        for day_idx in range(len(self.days)):
            for slot in range(8):
                row = slot + 3
                col = day_idx + 2
                cell = ws.cell(row, col)

                if slot == 3:
                    self._write_lunch_cell(cell)
                    continue

                slot_entries = schedule_map.get((day_idx, slot), [])
                if not slot_entries:
                    self._write_empty_cell(cell)
                    continue

                entry = slot_entries[0]
                if entry["type"] == "Lab" and entry["duration"] == 2:
                    if slot != entry["start_slot"]:
                        continue
                    ws.merge_cells(start_row=row, start_column=col, end_row=row + 1, end_column=col)
                    merged_cell = ws.cell(row, col)
                    merged_cell.value = (
                        f"{entry['subject']}\n{entry['faculty']}\n"
                        f"{entry['room']}\n2 Hours Lab"
                    )
                    self._style_class_cell(merged_cell, self.lab_fill)
                else:
                    entry_lines = [
                        entry["subject"],
                        entry["faculty"],
                        entry["room"],
                    ]
                    cell.value = "\n".join(entry_lines)
                    self._style_class_cell(cell, self.theory_fill)

    def _setup_timetable_sheet(self, ws: Any, title_text: str) -> None:
        ws.column_dimensions["A"].width = 15
        for col_idx in range(2, len(self.days) + 2):
            ws.column_dimensions[get_column_letter(col_idx)].width = 30

        ws.merge_cells("A1:F1")
        title = ws["A1"]
        title.value = title_text
        title.font = self.title_font
        title.alignment = Alignment(horizontal="center", vertical="center")
        ws.row_dimensions[1].height = 25

        self._write_header(ws, 2, ["Time"] + self.days)
        for row_idx, time in enumerate(self.time_labels, 3):
            cell = ws.cell(row_idx, 1, time)
            cell.font = Font(bold=True, size=10)
            cell.fill = self.subheader_fill
            cell.alignment = Alignment(horizontal="center", vertical="center")
            cell.border = self.thin_border
            ws.row_dimensions[row_idx].height = 62

    def _build_schedule_map(
        self,
        entries: list[dict[str, Any]],
    ) -> dict[tuple[int, int], list[dict[str, Any]]]:
        schedule_map: dict[tuple[int, int], list[dict[str, Any]]] = defaultdict(list)
        for entry in entries:
            schedule_map[(entry["day"], entry["start_slot"])].append(entry)
            if entry["type"] == "Lab" and entry["duration"] == 2:
                schedule_map[(entry["day"], entry["start_slot"] + 1)].append(entry)
        return schedule_map

    def _create_faculty_workload_sheet(self, wb: Workbook) -> None:
        ws = wb.create_sheet("Faculty Workload")

        ws.merge_cells("A1:M1")
        title = ws["A1"]
        title.value = "Faculty Workload Analysis"
        title.font = self.title_font
        title.alignment = Alignment(horizontal="center", vertical="center")
        ws.row_dimensions[1].height = 25

        headers = [
            "Faculty",
            "Type",
            "Subjects Assigned",
            "Theory Hrs",
            "Lab Hrs",
            "Teaching Hrs",
            "Internship Hr",
            "Project Hr",
            "Reserved Hrs",
            "Total Working Hrs",
            "Raw Max Hrs",
            "Teaching Capacity",
            "Utilization %",
        ]
        self._write_header(ws, 2, headers)

        row = 3
        for fac in sorted(self.faculty, key=lambda item: item["name"]):
            entries = [entry for entry in self.solution if entry["faculty"] == fac["name"]]
            theory_hrs = sum(entry["workload"] for entry in entries if entry["type"] == "Theory")
            lab_hrs = sum(entry["workload"] for entry in entries if entry["type"] == "Lab")
            teaching = theory_hrs + lab_hrs
            internship = int(fac.get("reserved_internship_hours", 1))
            project = int(fac.get("reserved_project_hours", 1))
            reserved = internship + project
            total_working = teaching + reserved
            raw_max = int(fac.get("raw_max_hours", FACULTY_TYPE_LIMITS.get(fac["type"], 20)))
            teaching_capacity = max(raw_max - reserved, 0)
            utilization = (total_working / raw_max * 100) if raw_max else 0
            subjects = ", ".join(sorted({entry["subject"] for entry in entries}))

            values = [
                fac["name"],
                fac["type"],
                subjects,
                theory_hrs,
                lab_hrs,
                teaching,
                internship,
                project,
                reserved,
                total_working,
                raw_max,
                teaching_capacity,
                f"{utilization:.1f}%",
            ]
            for col, value in enumerate(values, 1):
                cell = ws.cell(row, col, value)
                cell.border = self.thin_border
                cell.alignment = Alignment(horizontal="center", vertical="center", wrap_text=True)
            self._color_utilization(ws.cell(row, 13), utilization)
            row += 1

        widths = [30, 22, 44, 12, 12, 13, 13, 12, 12, 17, 13, 17, 13]
        for col, width in enumerate(widths, 1):
            ws.column_dimensions[get_column_letter(col)].width = width

    def _create_room_utilization_sheet(self, wb: Workbook) -> None:
        ws = wb.create_sheet("Room Utilization")

        ws.merge_cells("A1:F1")
        title = ws["A1"]
        title.value = "Room Utilization Analysis"
        title.font = self.title_font
        title.alignment = Alignment(horizontal="center", vertical="center")
        ws.row_dimensions[1].height = 25

        headers = ["Room", "Type", "Capacity", "Hours Used", "Total Available", "Utilization %"]
        self._write_header(ws, 2, headers)

        total_available = len(self.days) * 7
        row = 3
        for room in sorted(self.rooms, key=lambda item: item["name"]):
            entries = [entry for entry in self.solution if entry["room"] == room["name"]]
            hours_used = sum(entry["duration"] for entry in entries)
            utilization = (hours_used / total_available * 100) if total_available else 0
            values = [
                room["name"],
                room["type"],
                room["capacity"],
                hours_used,
                total_available,
                f"{utilization:.1f}%",
            ]
            for col, value in enumerate(values, 1):
                cell = ws.cell(row, col, value)
                cell.border = self.thin_border
                cell.alignment = Alignment(horizontal="center", vertical="center")
            self._color_utilization(ws.cell(row, 6), utilization, high=70, medium=50)
            row += 1

        for col in range(1, 7):
            ws.column_dimensions[get_column_letter(col)].width = 18

    def _create_lab_verification_sheet(self, wb: Workbook) -> None:
        ws = wb.create_sheet("Lab Verification")

        ws.merge_cells("A1:H1")
        title = ws["A1"]
        title.value = "Lab Rotation Verification"
        title.font = self.title_font
        title.alignment = Alignment(horizontal="center")
        ws.row_dimensions[1].height = 25

        headers = ["Group", "Day & Time", "Batch 1", "Batch 2", "Batch 3", "Status", "Rooms", "Notes"]
        self._write_header(ws, 2, headers)

        row = 3
        for group in self.student_groups:
            lab_sessions = [
                entry
                for entry in self.solution
                if entry["group"] == group["name"] and entry["type"] == "Lab"
            ]
            expected_batches = len({entry["batch"] for entry in lab_sessions})
            lab_subject_count = len({entry["subject"] for entry in lab_sessions})
            expected_parallel = min(expected_batches, lab_subject_count) if lab_subject_count else 0
            blocks: dict[tuple[int, int], list[dict[str, Any]]] = defaultdict(list)
            for session in lab_sessions:
                blocks[(session["day"], session["start_slot"])].append(session)

            for (day, slot), sessions in sorted(blocks.items()):
                sessions_sorted = sorted(sessions, key=lambda item: item.get("batch_num") or 0)
                subjects = [session["subject"] for session in sessions_sorted]
                rooms = [session["room"] for session in sessions_sorted]
                faculty = [session["faculty"] for session in sessions_sorted]
                complete = len(sessions_sorted) == expected_parallel
                unique_subjects = len(subjects) == len(set(subjects))
                unique_rooms = len(rooms) == len(set(rooms))
                unique_faculty = len(faculty) == len(set(faculty))

                ws.cell(row, 1, group["name"])
                ws.cell(row, 2, f"{self.days[day]} {self.time_labels[slot]}")
                for index, session in enumerate(sessions_sorted[:3], 1):
                    ws.cell(
                        row,
                        2 + index,
                        f"B{session['batch_num']}\n{session['subject']}\n{session['faculty']}\n{session['room']}",
                    )
                    ws.cell(row, 2 + index).alignment = Alignment(wrap_text=True, horizontal="center")

                if complete and unique_subjects and unique_rooms and unique_faculty:
                    if lab_subject_count < expected_batches:
                        status = "Limited rotation"
                        fill = PatternFill(start_color="FFEB9C", end_color="FFEB9C", fill_type="solid")
                        note = f"{lab_subject_count} lab subjects for {expected_batches} batches"
                    else:
                        status = "Complete rotation"
                        fill = self.ok_fill
                        note = ""
                else:
                    status = "Check block"
                    fill = self.warning_fill
                    note = (
                        f"complete={complete}; unique_subjects={unique_subjects}; "
                        f"unique_rooms={unique_rooms}; unique_faculty={unique_faculty}"
                    )

                ws.cell(row, 6, status)
                ws.cell(row, 6).fill = fill
                ws.cell(row, 7, ", ".join(rooms))
                ws.cell(row, 8, note)
                for col in range(1, 9):
                    ws.cell(row, col).border = self.thin_border
                    ws.cell(row, col).alignment = Alignment(
                        horizontal="center", vertical="center", wrap_text=True
                    )
                ws.row_dimensions[row].height = 72
                row += 1

        for col in range(1, 9):
            ws.column_dimensions[get_column_letter(col)].width = 24

    def _create_backlog_sheet(self, wb: Workbook) -> None:
        ws = wb.create_sheet("Backlog Support")
        ws.merge_cells("A1:H1")
        title = ws["A1"]
        title.value = "Backlog Student Support"
        title.font = self.title_font
        title.alignment = Alignment(horizontal="center")
        ws.row_dimensions[1].height = 25

        headers = [
            "Student",
            "Current Group",
            "Current Batch",
            "Backlog Subject",
            "Target Group",
            "Target Batch",
            "Status",
            "Warnings",
        ]
        self._write_header(ws, 2, headers)

        row = 3
        if not self.backlog_targets and not self.backlog_warnings:
            ws.cell(row, 1, "No backlog students were supplied.")
            ws.merge_cells(start_row=row, start_column=1, end_row=row, end_column=8)
            ws.cell(row, 1).alignment = Alignment(horizontal="center")
            return

        for target in self.backlog_targets:
            status = self._backlog_status(target)
            values = [
                target.student_name,
                target.current_group,
                target.current_batch or "",
                target.subject,
                target.target_group or "",
                target.target_batch or "",
                status,
                "",
            ]
            for col, value in enumerate(values, 1):
                cell = ws.cell(row, col, value)
                cell.border = self.thin_border
                cell.alignment = Alignment(horizontal="center", vertical="center", wrap_text=True)
            ws.cell(row, 7).fill = self.ok_fill if status == "Protected" else self.warning_fill
            row += 1

        for warning in self.backlog_warnings:
            ws.cell(row, 8, warning)
            for col in range(1, 9):
                ws.cell(row, col).border = self.thin_border
                ws.cell(row, col).alignment = Alignment(wrap_text=True, vertical="center")
            ws.cell(row, 8).fill = self.warning_fill
            row += 1

        for col in range(1, 9):
            ws.column_dimensions[get_column_letter(col)].width = 24

    def _backlog_status(self, target: BacklogTarget) -> str:
        overlap_slots = self._backlog_overlap_slots(target)
        if overlap_slots == 0:
            return "Protected"
        slot_label = "slot" if overlap_slots == 1 else "slots"
        return f"Overlap accepted ({overlap_slots} {slot_label})"

    def _backlog_overlap_slots(self, target: BacklogTarget) -> int:
        overlap_slots = 0
        current_entries = [
            entry
            for entry in self.solution
            if entry["group"] == target.current_group
            and (entry["type"] == "Theory" or not target.current_batch or entry.get("batch") == target.current_batch)
        ]
        backlog_entries = [
            entry
            for entry in self.solution
            if entry["group"] == target.target_group
            and entry["subject"] == target.subject
            and (entry["type"] == "Theory" or not target.target_batch or entry.get("batch") == target.target_batch)
        ]
        for current in current_entries:
            for backlog in backlog_entries:
                if current["day"] != backlog["day"]:
                    continue
                overlap_start = max(current["start_slot"], backlog["start_slot"])
                overlap_end = min(current["end_slot"], backlog["end_slot"])
                if overlap_start < overlap_end:
                    overlap_slots += overlap_end - overlap_start
        return overlap_slots

    def _student_comfort_metrics(self) -> dict[str, int]:
        gap_slots = 0
        isolated_classes = 0
        cohorts: dict[str, list[dict[str, Any]]] = defaultdict(list)

        for entry in self.solution:
            if entry["type"] == "Theory":
                batches = sorted(
                    {
                        item["batch"]
                        for item in self.solution
                        if item["group"] == entry["group"] and item.get("batch")
                    }
                ) or [entry["group"]]
                for batch in batches:
                    cohorts[batch].append(entry)
            elif entry.get("batch"):
                cohorts[entry["batch"]].append(entry)

        for entries in cohorts.values():
            for day in range(len(self.days)):
                occupied = set()
                for entry in entries:
                    if entry["day"] != day:
                        continue
                    for slot in range(entry["start_slot"], entry["end_slot"]):
                        if slot != 3:
                            occupied.add(slot)
                if not occupied:
                    continue
                for slot in [0, 1, 2, 4, 5, 6, 7]:
                    if slot not in occupied and any(s < slot for s in occupied) and any(s > slot for s in occupied):
                        gap_slots += 1
                    if slot in occupied and (slot - 1 not in occupied) and (slot + 1 not in occupied):
                        isolated_classes += 1

        return {"gap_slots": gap_slots, "isolated_classes": isolated_classes}

    def _write_header(self, ws: Any, row: int, headers: list[str]) -> None:
        for col, header in enumerate(headers, 1):
            cell = ws.cell(row, col, header)
            cell.font = self.header_font
            cell.fill = self.header_fill
            cell.alignment = Alignment(horizontal="center", vertical="center", wrap_text=True)
            cell.border = self.thin_border

    def _write_lunch_cell(self, cell: Any) -> None:
        cell.value = "LUNCH BREAK"
        cell.fill = self.lunch_fill
        cell.font = Font(bold=True, size=11)
        cell.alignment = Alignment(horizontal="center", vertical="center")
        cell.border = self.thin_border

    def _write_empty_cell(self, cell: Any) -> None:
        cell.value = "-"
        cell.alignment = Alignment(horizontal="center", vertical="center")
        cell.border = self.thin_border

    def _style_class_cell(self, cell: Any, fill: PatternFill) -> None:
        cell.fill = fill
        cell.alignment = Alignment(horizontal="center", vertical="center", wrap_text=True)
        cell.border = self.thin_border
        cell.font = Font(size=9)

    def _color_utilization(
        self,
        cell: Any,
        utilization: float,
        high: float = 90,
        medium: float = 70,
    ) -> None:
        if utilization > high:
            cell.fill = self.warning_fill
        elif utilization > medium:
            cell.fill = PatternFill(start_color="FFEB9C", end_color="FFEB9C", fill_type="solid")
        else:
            cell.fill = self.ok_fill

    @staticmethod
    def _safe_sheet_name(name: str) -> str:
        cleaned = re.sub(r"[:\\/?*\[\]]", "-", name)
        return cleaned[:31]

    def _print_analytics_summary(self) -> None:
        print("\n" + "=" * 80)
        print("Analytics Summary")
        print("=" * 80)
        comfort = self._student_comfort_metrics()
        print(f"Student gap slots: {comfort['gap_slots']}")
        print(f"Isolated student classes: {comfort['isolated_classes']}")

        print("\nFaculty utilization:")
        for fac in self.faculty:
            teaching = sum(entry["workload"] for entry in self.solution if entry["faculty"] == fac["name"])
            reserved = int(fac.get("reserved_hours", 2))
            raw_max = int(fac.get("raw_max_hours", FACULTY_TYPE_LIMITS.get(fac["type"], 20)))
            total = teaching + reserved
            utilization = (total / raw_max * 100) if raw_max else 0
            print(f"   {fac['name']}: teaching {teaching}, reserved {reserved}, total {total}/{raw_max} ({utilization:.1f}%)")

        total_slots = len(self.days) * 7
        print("\nRoom utilization:")
        for room in self.rooms:
            used = sum(entry["duration"] for entry in self.solution if entry["room"] == room["name"])
            utilization = (used / total_slots * 100) if total_slots else 0
            print(f"   {room['name']}: {used}/{total_slots} slots ({utilization:.1f}%)")


class ThreeLayerTimetableGenerator:
    """Main orchestration class."""

    def __init__(self) -> None:
        self.days = ["Monday", "Tuesday", "Wednesday", "Thursday", "Friday"]
        self.time_labels = [
            "09:30-10:30",
            "10:30-11:30",
            "11:30-12:30",
            "12:30-13:30",
            "13:30-14:30",
            "14:30-15:30",
            "15:30-16:30",
            "16:30-17:30",
        ]
        self.last_solver: Layer1HardConstraintSolver | None = None
        self.last_run_stats: dict[str, Any] = {}

    def generate(
        self,
        subjects: list[dict[str, Any]],
        faculty: list[dict[str, Any]],
        rooms: list[dict[str, Any]],
        student_groups: list[dict[str, Any]],
        programs: list[dict[str, Any]],
        backlog_students: list[dict[str, Any]] | None = None,
        comfort_config: dict[str, int] | None = None,
        layer1_timeout: int = 600,
        output_file: str = "timetable_enhanced.xlsx",
    ) -> list[dict[str, Any]] | None:
        """Generate timetable and reports."""
        print("=" * 80)
        print("Enhanced NEP 2020 Timetable Generator")
        print("=" * 80)

        self.subjects = subjects
        self.faculty = faculty
        self.rooms = rooms
        self.student_groups = student_groups
        self.programs = programs

        print("\nLayer 1: CP-SAT solver with comfort optimization")
        print("=" * 80)
        layer1 = Layer1HardConstraintSolver(
            subjects=subjects,
            faculty=faculty,
            rooms=rooms,
            student_groups=student_groups,
            programs=programs,
            backlog_students=backlog_students,
            comfort_config=comfort_config,
        )
        self.last_solver = layer1

        layer1.create_sessions()
        layer1.create_variables()
        layer1.add_hard_constraints()
        layer1.add_soft_constraints_for_compactness()
        solution = layer1.solve(time_limit=layer1_timeout)

        if not solution:
            print("\nFailed: could not find a valid solution.")
            self.last_run_stats = {
                **layer1.solver_stats,
                "backlog_warnings": layer1.backlog_warnings,
                "backlog_target_count": len(layer1.backlog_targets),
                "output_excel": None,
                "output_json": None,
            }
            return None

        self._analyze_solution_quality(solution)

        print("\nLayer 3: reporting")
        print("=" * 80)
        report = Layer3ReportGenerator(
            solution=solution,
            subjects=subjects,
            faculty=faculty,
            rooms=rooms,
            student_groups=student_groups,
            days=self.days,
            time_labels=self.time_labels,
            backlog_targets=layer1.backlog_targets,
            backlog_warnings=layer1.backlog_warnings,
        )
        report.export_excel(output_file)

        json_file = str(Path(output_file).with_suffix(".json"))
        with open(json_file, "w", encoding="utf-8") as file:
            json.dump(solution, file, indent=2)
        print(f"   JSON saved: {json_file}")
        self.last_run_stats = {
            **layer1.solver_stats,
            "backlog_warnings": layer1.backlog_warnings,
            "backlog_target_count": len(layer1.backlog_targets),
            "output_excel": str(Path(output_file)),
            "output_json": json_file,
        }

        print("\n" + "=" * 80)
        print("Generation complete")
        print("=" * 80)
        print(f"Output files:\n   {output_file}\n   {json_file}")
        return solution

    def _analyze_solution_quality(self, solution: list[dict[str, Any]]) -> None:
        print("\nSolution Quality Analysis:")

        for group in getattr(self, "student_groups", []):
            entries = [
                entry
                for entry in solution
                if entry["group"] == group["name"] and entry["type"] == "Theory"
            ]
            days_used = len({entry["day"] for entry in entries})
            total_hours = sum(entry["duration"] for entry in entries)
            gaps = 0
            for day in range(5):
                day_entries = sorted(
                    [entry for entry in entries if entry["day"] == day],
                    key=lambda entry: entry["start_slot"],
                )
                for left, right in zip(day_entries, day_entries[1:]):
                    gap = right["start_slot"] - left["end_slot"]
                    if gap > 0:
                        gaps += gap
            print(f"   {group['name']}: {days_used} theory days, {total_hours} theory hrs, {gaps} theory gap slots")

        faculty_loads: dict[str, int] = defaultdict(int)
        for entry in solution:
            faculty_loads[entry["faculty"]] += entry["workload"]
        if faculty_loads:
            average_load = sum(faculty_loads.values()) / len(faculty_loads)
            most_utilized = max(faculty_loads.items(), key=lambda item: item[1])
            least_utilized = min(faculty_loads.items(), key=lambda item: item[1])
            print(f"\n   Average faculty teaching load: {average_load:.1f} hours")
            print(f"   Most utilized: {most_utilized[0]} ({most_utilized[1]} hrs)")
            print(f"   Least utilized: {least_utilized[0]} ({least_utilized[1]} hrs)")


def demo_inputs() -> dict[str, Any]:
    subjects = [
        {"name": "OPERATING SYSTEM", "credits": 3, "lab_credits": 1, "course_type": "Major"},
        {"name": "COMPUTER NETWORK", "credits": 2, "lab_credits": 1, "course_type": "Major"},
        {"name": "FORMAL LANGUAGES AND  AUTOMATA", "credits": 3, "lab_credits": 0, "course_type": "Major"},
        {"name": "DESIGN AND ANALYSIS OF ALGORITHMS", "credits": 3, "lab_credits": 1, "course_type": "Major"},
        {"name": "Machine Learning Algorithm", "credits": 3, "lab_credits": 1, "course_type": "Major"},
        {"name": "Web Development", "credits": 2, "lab_credits": 0, "course_type": "Major"},
        {"name": "DATA PREPROCESSING", "credits": 3, "lab_credits": 1, "course_type": "Major"},
        {"name": "DIGITAL SIGNAL PROCESSING", "credits": 3, "lab_credits": 1, "course_type": "Major"},
        {"name": "UNIVERSAL HUMAN VALUES 2", "credits": 3, "lab_credits": 0, "course_type": "Skill-Based"},
        {"name": "REAL TIME OPERATING SYSTEM", "credits": 2, "lab_credits": 1, "course_type": "Major"},
        {"name": "DataBase Management System", "credits": 2, "lab_credits": 1, "course_type": "Major"},
        {"name": "Java Programming", "credits": 2, "lab_credits": 1, "course_type": "Major"},
        {"name": "ELECTIVE I: Deep Learning", "credits": 3, "lab_credits": 1, "course_type": "Major"},
        {"name": "ELECTIVE II: AUDIO AND SPEECH SIGNAL PROCESSING", "credits": 3, "lab_credits": 1, "course_type": "Major"},
        {"name": "ELECTIVE III: NATURAL LANGUAGE PROCESSING", "credits": 3, "lab_credits": 0, "course_type": "Major"},
        {"name": "ELECTIVE IV: Artifical Intelligence and Expert System", "credits": 3, "lab_credits": 0, "course_type": "Major"},
        {"name": "ELECTIVE V: BIOMEDICAL IMAGING", "credits": 3, "lab_credits": 0, "course_type": "Major"},
        {"name": "ELECTIVE VI: MOBILE GAME DEVELOPMENT", "credits": 3, "lab_credits": 0, "course_type": "Major"},
    ]

    faculty = [
        {"name": "Dr. Mahindra Gaikwad", "type": "Professor", "subjects": ["DIGITAL SIGNAL PROCESSING"]},
        {"name": "Dr. Sampada Wazalwar", "type": "Assistant Professor", "subjects": ["OPERATING SYSTEM", "UNIVERSAL HUMAN VALUES 2", "ELECTIVE I: Deep Learning"]},
        {"name": "Dr. A. S. Nagdive", "type": "Assistant Professor", "subjects": ["ELECTIVE VI: MOBILE GAME DEVELOPMENT", "COMPUTER NETWORK", "Web Development"]},
        {"name": "Mr. Mohammad Tahir", "type": "Assistant Professor", "subjects": ["ELECTIVE I: Deep Learning", "REAL TIME OPERATING SYSTEM", "ELECTIVE II: AUDIO AND SPEECH SIGNAL PROCESSING"]},
        {"name": "Ms. Archana Dongardive", "type": "Assistant Professor", "subjects": ["Machine Learning Algorithm", "COMPUTER NETWORK"]},
        {"name": "Dr. Nirmal Mungale", "type": "Assistant Professor", "subjects": ["FORMAL LANGUAGES AND  AUTOMATA", "ELECTIVE III: NATURAL LANGUAGE PROCESSING", "Machine Learning Algorithm", "REAL TIME OPERATING SYSTEM", "Java Programming"]},
        {"name": "Prof. Rajesh Nakhate", "type": "Assistant Professor", "subjects": ["OPERATING SYSTEM", "Machine Learning Algorithm", "DATA PREPROCESSING"]},
        {"name": "Dr. Sagar Rathore", "type": "Assistant Professor", "subjects": ["ELECTIVE IV: Artifical Intelligence and Expert System", "OPERATING SYSTEM", "FORMAL LANGUAGES AND  AUTOMATA", "DATA PREPROCESSING"]},
        {"name": "Dr. Rupali Vairagade", "type": "Assistant Professor", "subjects": ["DESIGN AND ANALYSIS OF ALGORITHMS", "OPERATING SYSTEM"]},
        {"name": "Prof. Pravin Jaronde", "type": "Assistant Professor", "subjects": ["ELECTIVE I: Deep Learning", "ELECTIVE V: BIOMEDICAL IMAGING", "DIGITAL SIGNAL PROCESSING"]},
        {"name": "Prof. Swati Shamkuwar", "type": "Assistant Professor", "subjects": ["ELECTIVE III: NATURAL LANGUAGE PROCESSING", "DATA PREPROCESSING", "REAL TIME OPERATING SYSTEM", "ELECTIVE II: AUDIO AND SPEECH SIGNAL PROCESSING", "Java Programming"]},
        {"name": "Prof.Swati Tiwari", "type": "Assistant Professor", "subjects": ["ELECTIVE V: BIOMEDICAL IMAGING", "REAL TIME OPERATING SYSTEM", "UNIVERSAL HUMAN VALUES 2"]},
        {"name": "Prof. Priti Kakde", "type": "Assistant Professor", "subjects": ["DESIGN AND ANALYSIS OF ALGORITHMS", "ELECTIVE IV: Artifical Intelligence and Expert System", "UNIVERSAL HUMAN VALUES 2", "ELECTIVE I: Deep Learning", "ELECTIVE II: AUDIO AND SPEECH SIGNAL PROCESSING", "DataBase Management System"]},
        {"name": "Dr. Vinay Keswani", "type": "Associate Professor", "subjects": ["DIGITAL SIGNAL PROCESSING", "ELECTIVE II: AUDIO AND SPEECH SIGNAL PROCESSING"]},
        {"name": "Prof. Sonali Guhe", "type": "Assistant Professor", "subjects": ["COMPUTER NETWORK", "DATA PREPROCESSING", "Machine Learning Algorithm", "OPERATING SYSTEM", "DataBase Management System"]},
        {"name": "Prof. Shilpa Ghode", "type": "Assistant Professor", "subjects": ["ELECTIVE I: Deep Learning", "DESIGN AND ANALYSIS OF ALGORITHMS", "DIGITAL SIGNAL PROCESSING"]},
        {"name": "Prof. Pallavi Sambhare", "type": "Assistant Professor", "subjects": ["ELECTIVE VI: MOBILE GAME DEVELOPMENT", "DataBase Management System", "Java Programming", "Web Development"]},
    ]

    rooms = [
        {"name": "Room F10", "type": "Theory", "capacity": 70},
        {"name": "Room F08", "type": "Theory", "capacity": 70},
        {"name": "Room F38", "type": "Theory", "capacity": 70},
        {"name": "Room F09", "type": "Theory", "capacity": 70},
        {"name": "Room F12", "type": "Theory", "capacity": 70},
        {"name": "Room F13", "type": "Theory", "capacity": 70},
        {"name": "Room F14", "type": "Theory", "capacity": 70},
        {"name": "Lab F16", "type": "Lab", "capacity": 25},
        {"name": "Lab E49", "type": "Lab", "capacity": 25},
        {"name": "Lab F23", "type": "Lab", "capacity": 25},
        {"name": "Lab E38", "type": "Lab", "capacity": 25},
        {"name": "Lab E50", "type": "Lab", "capacity": 25},
        {"name": "Lab F22", "type": "Lab", "capacity": 25},
    ]

    student_groups = [
        {
            "name": "IT 2-A",
            "size": 60,
            "program": "FYUP",
            "num_batches": 3,
            "subjects": [
                "Machine Learning Algorithm",
                "DESIGN AND ANALYSIS OF ALGORITHMS",
                "FORMAL LANGUAGES AND  AUTOMATA",
                "OPERATING SYSTEM",
                "COMPUTER NETWORK",
                "Web Development",
            ],
        },
        {
            "name": "IT 2-B",
            "size": 60,
            "program": "FYUP",
            "num_batches": 3,
            "subjects": [
                "Machine Learning Algorithm",
                "DESIGN AND ANALYSIS OF ALGORITHMS",
                "FORMAL LANGUAGES AND  AUTOMATA",
                "OPERATING SYSTEM",
                "COMPUTER NETWORK",
                "Web Development",
            ],
        },
        {
            "name": "IT 2-C",
            "size": 60,
            "program": "FYUP",
            "num_batches": 3,
            "subjects": [
                "Machine Learning Algorithm",
                "DESIGN AND ANALYSIS OF ALGORITHMS",
                "FORMAL LANGUAGES AND  AUTOMATA",
                "OPERATING SYSTEM",
                "COMPUTER NETWORK",
                "Web Development",
            ],
        },
        {
            "name": "IT 3-A",
            "size": 60,
            "program": "FYUP",
            "num_batches": 3,
            "subjects": [
                "DATA PREPROCESSING",
                "DIGITAL SIGNAL PROCESSING",
                "UNIVERSAL HUMAN VALUES 2",
                "REAL TIME OPERATING SYSTEM",
                "DataBase Management System",
                "Java Programming",
            ],
        },
        {
            "name": "IT 3-B",
            "size": 60,
            "program": "FYUP",
            "num_batches": 3,
            "subjects": [
                "DATA PREPROCESSING",
                "DIGITAL SIGNAL PROCESSING",
                "UNIVERSAL HUMAN VALUES 2",
                "REAL TIME OPERATING SYSTEM",
                "DataBase Management System",
                "Java Programming",
            ],
        },
        {
            "name": "IT 3-C",
            "size": 60,
            "program": "FYUP",
            "num_batches": 3,
            "subjects": [
                "DATA PREPROCESSING",
                "DIGITAL SIGNAL PROCESSING",
                "UNIVERSAL HUMAN VALUES 2",
                "REAL TIME OPERATING SYSTEM",
                "DataBase Management System",
                "Java Programming",
            ],
        },
        {
            "name": "IT 4-C",
            "size": 60,
            "program": "FYUP",
            "num_batches": 3,
            "subjects": [
                "ELECTIVE VI: MOBILE GAME DEVELOPMENT",
                "ELECTIVE V: BIOMEDICAL IMAGING",
                "ELECTIVE IV: Artifical Intelligence and Expert System",
                "ELECTIVE III: NATURAL LANGUAGE PROCESSING",
                "ELECTIVE II: AUDIO AND SPEECH SIGNAL PROCESSING",
                "ELECTIVE I: Deep Learning",
            ],
        },
    ]

    backlog_students = [
        {
            "id": "BG-001",
            "name": "Sample Backlog Student 1",
            "current_group": "IT 3-A",
            "current_batch": "IT 3-A-B1",
            "backlogs": [
                {
                    "subject": "OPERATING SYSTEM",
                    "target_group": "IT 2-A",
                    "target_batch": "IT 2-A-B1",
                }
            ],
        },
        {
            "id": "BG-002",
            "name": "Sample Backlog Student 2",
            "current_group": "IT 4-C",
            "current_batch": "IT 4-C-B2",
            "backlogs": [
                {
                    "subject": "DIGITAL SIGNAL PROCESSING",
                    "target_group": "IT 3-C",
                    "target_batch": "IT 3-C-B2",
                }
            ],
        },
    ]

    return {
        "subjects": subjects,
        "faculty": faculty,
        "rooms": rooms,
        "student_groups": student_groups,
        "programs": [{"name": "FYUP", "type": "Undergraduate", "duration": 4}],
        "backlog_students": backlog_students,
    }


if __name__ == "__main__":
    data = demo_inputs()
    generator = ThreeLayerTimetableGenerator()
    generator.generate(
        subjects=data["subjects"],
        faculty=data["faculty"],
        rooms=data["rooms"],
        student_groups=data["student_groups"],
        programs=data["programs"],
        backlog_students=data["backlog_students"],
        layer1_timeout=900,
        output_file="timetable_enhanced_nep.xlsx",
    )
