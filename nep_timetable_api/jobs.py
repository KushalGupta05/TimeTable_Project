from __future__ import annotations

import copy
import io
import math
import traceback
from concurrent.futures import ThreadPoolExecutor
from contextlib import redirect_stdout
from pathlib import Path
from threading import Lock
from typing import Any

from nep_timetable_generator import ThreeLayerTimetableGenerator

from .analytics import build_analytics
from .config import Settings
from .database import ensure_output_root
from .repositories import (
    complete_job,
    get_job_any_tenant,
    list_pending_jobs,
    start_job,
)


class JobRunner:
    def __init__(self, settings: Settings) -> None:
        self.settings = settings
        self.executor = ThreadPoolExecutor(max_workers=1, thread_name_prefix="nep-solver")
        self._submitted: set[str] = set()
        self._lock = Lock()

    def enqueue(self, job_id: str) -> None:
        with self._lock:
            if job_id in self._submitted:
                return
            self._submitted.add(job_id)
        self.executor.submit(self._run_job, job_id)

    def resume_pending(self) -> None:
        for job in list_pending_jobs(self.settings):
            self.enqueue(job["id"])

    def shutdown(self) -> None:
        self.executor.shutdown(wait=False, cancel_futures=False)

    def _run_job(self, job_id: str) -> None:
        try:
            start_job(self.settings, job_id)
            job = get_job_any_tenant(self.settings, job_id)
            if job is None:
                return
            config = job["config_snapshot"]
            inputs = copy.deepcopy(config["inputs"])
            timeout_seconds = int(config.get("timeout_seconds", 900))
            comfort_config = config.get("comfort_config")
            output_root = ensure_output_root(self.settings)
            output_dir = output_root / job_id
            output_dir.mkdir(parents=True, exist_ok=True)
            xlsx_path = output_dir / "timetable.xlsx"

            log_buffer = io.StringIO()
            generator = ThreeLayerTimetableGenerator()
            try:
                with redirect_stdout(log_buffer):
                    solution = generator.generate(
                        subjects=inputs["subjects"],
                        faculty=inputs["faculty"],
                        rooms=inputs["rooms"],
                        student_groups=inputs["student_groups"],
                        programs=inputs["programs"],
                        backlog_students=inputs.get("backlog_students", []),
                        comfort_config=comfort_config,
                        layer1_timeout=timeout_seconds,
                        output_file=str(xlsx_path),
                    )
                solver_stats = generator.last_run_stats or {}
                warnings = list(solver_stats.get("backlog_warnings") or [])
                output_json = Path(
                    solver_stats.get("output_json") or xlsx_path.with_suffix(".json")
                )
                if solution:
                    solver_status = solver_stats.get("status")
                    job_status = "DONE" if solver_status == "OPTIMAL" else "FEASIBLE"
                    last_solver = generator.last_solver
                    analytics = build_analytics(
                        solution=solution,
                        subjects=inputs["subjects"],
                        faculty=inputs["faculty"],
                        rooms=inputs["rooms"],
                        student_groups=inputs["student_groups"],
                        solver_stats=solver_stats,
                        backlog_targets=last_solver.backlog_targets if last_solver else [],
                        backlog_warnings=warnings,
                    )
                    complete_job(
                        self.settings,
                        job_id=job_id,
                        status=job_status,
                        solution=solution,
                        solver_stats=solver_stats,
                        analytics=analytics,
                        logs=log_buffer.getvalue(),
                        warnings=warnings,
                        output_xlsx_path=xlsx_path,
                        output_json_path=output_json,
                    )
                else:
                    solver_status = solver_stats.get("status")
                    job_status = "INFEASIBLE" if solver_status == "INFEASIBLE" else "FAILED"
                    complete_job(
                        self.settings,
                        job_id=job_id,
                        status=job_status,
                        solution=None,
                        solver_stats=solver_stats,
                        analytics=None,
                        logs=log_buffer.getvalue(),
                        warnings=warnings,
                        output_xlsx_path=None,
                        output_json_path=None,
                        error_message=f"Solver ended without a solution ({solver_status or 'ERROR'}).",
                    )
            except Exception as exc:
                logs = log_buffer.getvalue() + "\n" + traceback.format_exc()
                complete_job(
                    self.settings,
                    job_id=job_id,
                    status="FAILED",
                    solution=None,
                    solver_stats=getattr(generator, "last_run_stats", {}) or {},
                    analytics=None,
                    logs=logs,
                    warnings=[],
                    output_xlsx_path=None,
                    output_json_path=None,
                    error_message=str(exc),
                )
        finally:
            with self._lock:
                self._submitted.discard(job_id)


def validate_snapshot_for_generation(snapshot: dict[str, Any]) -> list[str]:
    errors: list[str] = []
    subjects = snapshot["subjects"]
    faculty = snapshot["faculty"]
    rooms = snapshot["rooms"]
    groups = snapshot["student_groups"]
    subject_by_name = {subject["name"]: subject for subject in subjects}

    if not subjects:
        errors.append("At least one subject is required.")
    if not faculty:
        errors.append("At least one faculty member is required.")
    if not rooms:
        errors.append("At least one room is required.")
    if not groups:
        errors.append("At least one student group is required.")

    theory_rooms = [room for room in rooms if room["type"] in {"Theory", "Both"}]
    lab_rooms = [room for room in rooms if room["type"] in {"Lab", "Both"}]

    for group in groups:
        if not group.get("subjects"):
            errors.append(f"{group['name']} has no curriculum subjects.")
        for subject_name in group.get("subjects", []):
            if subject_name not in subject_by_name:
                errors.append(f"{group['name']} references missing subject '{subject_name}'.")

        if not any(room["capacity"] >= group["size"] for room in theory_rooms):
            errors.append(f"No theory room can hold {group['name']} ({group['size']} students).")

        num_batches = max(int(group.get("num_batches") or 1), 1)
        batch_size = math.ceil(int(group["size"]) / num_batches)
        has_lab_subject = any(
            subject_by_name.get(name, {}).get("lab_credits", 0) > 0
            for name in group.get("subjects", [])
        )
        if has_lab_subject and not any(room["capacity"] >= batch_size for room in lab_rooms):
            errors.append(
                f"No lab room can hold a {group['name']} practical batch ({batch_size} students)."
            )

    scheduled_subjects = {
        subject_name
        for group in groups
        for subject_name in group.get("subjects", [])
        if subject_name in subject_by_name
    }
    for subject_name in sorted(scheduled_subjects):
        if not any(subject_name in member.get("subjects", []) for member in faculty):
            errors.append(f"No qualified faculty found for subject '{subject_name}'.")

    group_names = {group["name"] for group in groups}
    for student in snapshot.get("backlog_students", []):
        if student["current_group"] not in group_names:
            errors.append(
                f"Backlog student {student['name']} references missing current group "
                f"'{student['current_group']}'."
            )
        for backlog in student.get("backlogs", []):
            subject_name = backlog.get("subject")
            target_group = backlog.get("target_group")
            if subject_name and subject_name not in subject_by_name:
                errors.append(
                    f"Backlog student {student['name']} references missing subject '{subject_name}'."
                )
            if target_group and target_group not in group_names:
                errors.append(
                    f"Backlog student {student['name']} references missing target group "
                    f"'{target_group}'."
                )

    return errors
