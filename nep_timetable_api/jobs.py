from __future__ import annotations

import copy
import io
import json
import math
import traceback
from concurrent.futures import ThreadPoolExecutor
from contextlib import redirect_stdout
from pathlib import Path
from threading import Lock
from typing import Any
import asyncio

from nep_timetable_generator import FACULTY_TYPE_LIMITS, ThreeLayerTimetableGenerator

from .analytics import build_analytics
from .config import Settings
from .llm_evaluator import LLMEvaluator
from .database import ensure_output_root
from .repositories import (
    complete_job,
    get_all_session_entries,
    get_job_any_tenant,
    get_unique_active_session,
    list_pending_jobs,
    start_job,
    archive_session_jobs,
)


import sys

class DualTee:
    def __init__(self, buffer, file_path):
        self.buffer = buffer
        self.file = open(file_path, "w", encoding="utf-8")

    def write(self, message):
        self.buffer.write(message)
        self.file.write(message)
        self.file.flush()

    def flush(self):
        self.buffer.flush()
        self.file.flush()
        
    def close(self):
        self.file.close()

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
            
            tenant_id = job["tenant_id"]
            
            # Active Session Lock Implementation
            try:
                active_session = get_unique_active_session(self.settings, tenant_id)
            except ValueError as e:
                complete_job(
                    self.settings,
                    job_id=job_id,
                    status="FAILED",
                    solution=None,
                    solver_stats={},
                    analytics=None,
                    logs=str(e),
                    warnings=[],
                    output_xlsx_path=None,
                    output_json_path=None,
                    error_message=str(e),
                )
                return

            active_session_id = active_session["id"]
            active_session_name = active_session["name"]
            
            # Ensure job session matches active session
            if job["session_id"] != active_session_id:
                msg = f"Job session ({job['session_id']}) does not match current active session ({active_session_id})."
                complete_job(
                    self.settings,
                    job_id=job_id,
                    status="FAILED",
                    solution=None,
                    solver_stats={},
                    analytics=None,
                    logs=msg,
                    warnings=[],
                    output_xlsx_path=None,
                    output_json_path=None,
                    error_message=msg,
                )
                return

            config = job["config_snapshot"]
            inputs = copy.deepcopy(config["inputs"])
            timeout_seconds = int(config.get("timeout_seconds", 900))
            comfort_config = config.get("comfort_config")
            schedule_config = config.get("schedule_config")

            # Fetch existing entries for resource locking (FCFS)
            # We strictly filter by the current session_id to avoid mixing workloads from other years/terms.
            all_existing = get_all_session_entries(
                self.settings, tenant_id, active_session_id
            )
            target_dept_id = job.get("target_department_id")
            
            if target_dept_id:
                rescheduling_groups = {g["name"] for g in inputs["student_groups"]}
                existing_entries = [
                    e for e in all_existing if e["group"] not in rescheduling_groups
                ]
            else:
                # Global Mode: We are rescheduling everything. 
                # Ignore all past JSON entries so phantom groups (like "Year 2 OE") don't survive as locks.
                existing_entries = []
            
            output_root = ensure_output_root(self.settings)
            output_dir = output_root / job_id
            output_dir.mkdir(parents=True, exist_ok=True)
            xlsx_path = output_dir / "timetable.xlsx"
            log_path = output_dir / "solver.log"

            log_buffer = io.StringIO()
            dual_logger = DualTee(log_buffer, log_path)
            generator = ThreeLayerTimetableGenerator()
            try:
                with redirect_stdout(dual_logger):
                    print(f"[INFO] Generation locked to active session: {active_session_name} (ID: {active_session_id})")
                    
                    # Phase 3 Implementation: Judge-Refiner Orchestration
                    from .orchestrator import run_refinement_loop

                    print("\n--- STEP 1: MATHEMATICAL REFINEMENT LOOP ---")
                    best_refined_solution = run_refinement_loop(
                        generator=generator,
                        inputs=inputs,
                        comfort_config=comfort_config,
                        schedule_config=schedule_config,
                        existing_entries=existing_entries,
                        target_dept_id=target_dept_id,
                        layer1_timeout=timeout_seconds,
                        output_dir=output_dir,
                        ollama_url=self.settings.ollama_url,
                        ollama_model=self.settings.ollama_model
                    )

                    if not best_refined_solution:
                        solution = None
                    else:
                        print("\n--- STEP 2: GENERATING STRUCTURAL CANDIDATES ---")
                        # The refinement loop leaves the best rules in the generator's last_solver.
                        # We extract them to generate 3 diverse candidates using the improved constraints.
                        best_rules = getattr(generator.last_solver, 'feedback_rules', []) if generator.last_solver else []
                        
                        candidates = generator.generate_candidates(
                            subjects=inputs["subjects"],
                            faculty=inputs["faculty"],
                            rooms=inputs["rooms"],
                            student_groups=inputs["student_groups"],
                            programs=inputs["programs"],
                            backlog_students=inputs.get("backlog_students", []),
                            comfort_config=comfort_config,
                            schedule_config=schedule_config,
                            existing_entries=existing_entries,
                            target_department_id=target_dept_id,
                            layer1_timeout=min(timeout_seconds, 120),
                            num_candidates=3,
                            feedback_rules=best_rules
                        )
                        
                        if not candidates:
                            # Fallback to the single refined solution
                            solution = best_refined_solution
                            print("Candidate generation failed, falling back to refined solution.")
                        elif len(candidates) == 1:
                            solution = candidates[0]
                            if hasattr(generator, "candidate_solvers") and generator.candidate_solvers:
                                generator.last_solver = generator.candidate_solvers[0]
                            print("Only one valid variant generated, skipping LLM evaluation.")
                        else:
                            print(f"\n--- STEP 3: LLM SUBJECTIVE EVALUATION ---")
                            print(f"Asking LLM to evaluate {len(candidates)} variants for {len(inputs['student_groups'])} groups...")
                            evaluator = LLMEvaluator(
                                ollama_url=self.settings.ollama_url,
                                model=self.settings.ollama_model
                            )
                            
                            # Pre-compute global faculty overloads for each candidate
                            faculty_capacities = {f["name"]: int(f.get("max_hours") or 20) for f in inputs.get("faculty", [])}
                            global_overloads = []
                            from collections import defaultdict
                            for cand in candidates:
                                fac_loads = defaultdict(int)
                                for e in cand:
                                    fac_loads[e['faculty']] += e['workload']
                                overloaded_list = []
                                for f_name, f_load in fac_loads.items():
                                    cap = faculty_capacities.get(f_name, 20)
                                    if f_load > cap:
                                        overloaded_list.append(f"{f_name}: {f_load}h (max {cap}h)")
                                global_overloads.append(", ".join(overloaded_list) if overloaded_list else "")
                            
                            groups_data = {}
                            for group in inputs["student_groups"]:
                                name = group["name"]
                                groups_data[name] = [
                                    [e for e in cand if e["group"] == name]
                                    for cand in candidates
                                ]
                            
                            try:
                                loop = asyncio.get_event_loop()
                            except RuntimeError:
                                loop = asyncio.new_event_loop()
                                asyncio.set_event_loop(loop)
                            
                            if loop.is_running():
                                votes = loop.run_until_complete(evaluator.evaluate_all_groups(groups_data, active_session_id=active_session_id, global_overloads=global_overloads))
                            else:
                                votes = asyncio.run(evaluator.evaluate_all_groups(groups_data, active_session_id=active_session_id, global_overloads=global_overloads))
                            
                            vote_counts = [0] * len(candidates)
                            for group_name, vote in votes.items():
                                vote_counts[vote.best] += 1
                                print(f"  - {group_name} prefers Variant {vote.best} (Reason: {vote.reason})")
                                if hasattr(vote, 'problems') and vote.problems:
                                    print(f"    Problems: {vote.problems}")

                            winner_idx = vote_counts.index(max(vote_counts))
                            solution = candidates[winner_idx]
                            print(f"\nFinal Winner: Variant {winner_idx} with {max(vote_counts)} votes.")
                            if hasattr(generator, "candidate_solvers") and len(generator.candidate_solvers) > winner_idx:
                                generator.last_solver = generator.candidate_solvers[winner_idx]

                        generator.last_run_stats = generator.last_solver.solver_stats if generator.last_solver else {}
                    generator.finalize_report(solution, output_file=str(xlsx_path))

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

                    # If this was a Global Mode run, archive all previous jobs for this session
                    # to prevent "Phantom Locks" in future Silo Mode runs.
                    if not target_dept_id:
                        print(f"   [JOBS] Global run complete. Archiving previous jobs for session {active_session_id}...")
                        archive_session_jobs(self.settings, tenant_id, active_session_id, exclude_job_id=job_id)
                else:
                    solver_status = solver_stats.get("status")
                    job_status = "INFEASIBLE" if solver_status == "INFEASIBLE" else "FAILED"
                    
                    infeasibility_reason = None
                    if job_status == "INFEASIBLE":
                        print("[INFEASIBLE] Attempting LLM diagnosis...")
                        from .llm_infeasibility import InfeasibilityExplainer
                        explainer = InfeasibilityExplainer(
                            ollama_url=self.settings.ollama_url,
                            model=self.settings.ollama_model
                        )
                        
                        last_solver = generator.last_solver
                        context = {
                            "faculty_count": len(inputs["faculty"]),
                            "faculty_capacities": {f["name"]: f.get("max_hours", 20) for f in inputs["faculty"]},
                            "room_count": len(inputs["rooms"]),
                            "room_types": {r["name"]: r["type"] for r in inputs["rooms"]},
                            "session_count": len(last_solver.class_sessions) if last_solver else 0,
                            "constraints": [
                                "Lunch blocks", "Resource locks", "Theory rooms", "Room capacity",
                                "Faculty qualification", "Faculty workload", "No clash", "Parallel labs"
                            ],
                            "last_constraint": "Parallel labs"
                        }
                        
                        try:
                            loop = asyncio.get_event_loop()
                        except RuntimeError:
                            loop = asyncio.new_event_loop()
                            asyncio.set_event_loop(loop)
                        
                        if loop.is_running():
                            explanation = loop.run_until_complete(explainer.explain(context))
                        else:
                            explanation = asyncio.run(explainer.explain(context))
                        
                        if explanation:
                            infeasibility_reason = json.dumps(explanation)
                            print(f"[INFEASIBLE DIAGNOSIS] {explanation.get('likely_cause')}")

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
                        error_message=_build_infeasible_error_message(inputs, solver_status),
                        infeasibility_reason=infeasibility_reason,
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
                dual_logger.close()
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

    errors.extend(_duplicate_name_errors("subject", [subject.get("name") for subject in subjects]))
    errors.extend(_duplicate_name_errors("faculty member", [member.get("name") for member in faculty]))
    errors.extend(_duplicate_name_errors("room", [room.get("name") for room in rooms]))
    errors.extend(_duplicate_name_errors("student group", [group.get("name") for group in groups]))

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
    schedule_config = snapshot.get("schedule_config") or {}
    days_count = len(schedule_config.get("days", ["Mon", "Tue", "Wed", "Thu", "Fri"]))
    slots_per_day = int(schedule_config.get("slots_per_day", 8))
    teachable_slots_per_day = slots_per_day - 1  # assuming one lunch slot
    teachable_slots_per_week = days_count * teachable_slots_per_day
    total_theory_hours = 0
    total_lab_hours = 0
    total_requested_workload = 0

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
        lab_subject_count = sum(
            1
            for name in group.get("subjects", [])
            if subject_by_name.get(name, {}).get("lab_credits", 0) > 0
        )
        compatible_lab_rooms = [
            room for room in lab_rooms if room["capacity"] >= batch_size
        ]
        if lab_subject_count and not compatible_lab_rooms:
            errors.append(
                f"No lab room can hold a {group['name']} practical batch ({batch_size} students)."
            )
        required_parallel_labs = min(num_batches, lab_subject_count)
        if required_parallel_labs and len(compatible_lab_rooms) < required_parallel_labs:
            errors.append(
                f"{group['name']} needs {required_parallel_labs} parallel lab rooms for its "
                f"rotation blocks, but only {len(compatible_lab_rooms)} compatible lab rooms exist."
            )

        cohort_hours = 0
        for subject_name in group.get("subjects", []):
            subject = subject_by_name.get(subject_name)
            if not subject:
                continue
            theory_credits = int(subject.get("credits", 0))
            lab_credits = int(subject.get("lab_credits", 0))
            total_theory_hours += theory_credits
            total_lab_hours += lab_credits * num_batches * 2
            total_requested_workload += theory_credits + (lab_credits * num_batches * 2)
            cohort_hours += theory_credits + (lab_credits * 2)
        if cohort_hours > teachable_slots_per_week:
            errors.append(
                f"{group['name']} needs {cohort_hours} weekly batch-hours, but only "
                f"{teachable_slots_per_week} teaching slots are available in the current week model."
            )

    scheduled_subjects = {
        subject_name
        for group in groups
        for subject_name in group.get("subjects", [])
        if subject_name in subject_by_name
    }
    for subject_name in sorted(scheduled_subjects):
        qualified_faculty = [
            member for member in faculty if subject_name in member.get("subjects", [])
        ]
        if not qualified_faculty:
            errors.append(f"No qualified faculty found for subject '{subject_name}'.")
            continue

        subject_workload = 0
        for group in groups:
            if subject_name not in group.get("subjects", []):
                continue
            subject = subject_by_name[subject_name]
            num_batches = max(int(group.get("num_batches") or 1), 1)
            subject_workload += int(subject.get("credits", 0))
            subject_workload += int(subject.get("lab_credits", 0)) * num_batches * 2
        qualified_capacity = sum(_faculty_effective_capacity(member) for member in qualified_faculty)
        if qualified_capacity < subject_workload:
            errors.append(
                f"Subject '{subject_name}' needs {subject_workload} weekly teaching hours, "
                f"but qualified faculty capacity adds up to only {qualified_capacity}."
            )

    total_faculty_capacity = sum(_faculty_effective_capacity(member) for member in faculty)
    if faculty and total_faculty_capacity < total_requested_workload:
        errors.append(
            f"Faculty capacity is only {total_faculty_capacity} weekly teaching hours, "
            f"but the current session requests {total_requested_workload}."
        )

    total_theory_capacity = len(theory_rooms) * teachable_slots_per_week
    if theory_rooms and total_theory_capacity < total_theory_hours:
        errors.append(
            f"Theory rooms provide {total_theory_capacity} weekly slot-hours, "
            f"but theory classes require {total_theory_hours}."
        )

    total_lab_capacity = len(lab_rooms) * teachable_slots_per_week
    if total_lab_hours and total_lab_capacity < total_lab_hours:
        errors.append(
            f"Lab rooms provide {total_lab_capacity} weekly slot-hours, "
            f"but labs require {total_lab_hours}."
        )

    group_names = {group["name"] for group in groups}
    for student in snapshot.get("backlog_students", []):
        if student["current_group"] not in group_names:
            errors.append(
                f"Backlog student {student['name']} references missing current group "
                f"'{student['current_group']}'."
            )
        current_batch = student.get("current_batch")
        if current_batch and not current_batch.startswith(f"{student['current_group']}-B"):
            errors.append(
                f"Backlog student {student['name']} has current batch '{current_batch}' that does "
                f"not belong to group '{student['current_group']}'."
            )
        for backlog in student.get("backlogs", []):
            subject_name = backlog.get("subject")
            target_group = backlog.get("target_group")
            target_batch = backlog.get("target_batch")
            if subject_name and subject_name not in subject_by_name:
                errors.append(
                    f"Backlog student {student['name']} references missing subject '{subject_name}'."
                )
            if target_group and target_group not in group_names:
                errors.append(
                    f"Backlog student {student['name']} references missing target group "
                    f"'{target_group}'."
                )
            if target_group and target_batch and not target_batch.startswith(f"{target_group}-B"):
                errors.append(
                    f"Backlog student {student['name']} has target batch '{target_batch}' that does "
                    f"not belong to group '{target_group}'."
                )

    return errors


def _duplicate_name_errors(label: str, values: list[Any]) -> list[str]:
    cleaned = [str(value).strip() for value in values if value is not None and str(value).strip()]
    duplicates = sorted({value for value in cleaned if cleaned.count(value) > 1})
    return [f"Duplicate {label} name '{value}' found in the current session data." for value in duplicates]


def _faculty_effective_capacity(member: dict[str, Any]) -> int:
    raw_max = int(member.get("max_hours", FACULTY_TYPE_LIMITS.get(member.get("type"), 20)) or 20)
    reserved = int(member.get("reserved_internship_hours", 1) or 0) + int(
        member.get("reserved_project_hours", 1) or 0
    )
    return max(raw_max - reserved, 0)


def _build_infeasible_error_message(snapshot: dict[str, Any], solver_status: Any) -> str:
    diagnostics = validate_snapshot_for_generation(snapshot)
    if diagnostics:
        top_diagnostics = "; ".join(diagnostics[:3])
        return (
            f"Generation could not complete ({solver_status or 'ERROR'}). "
            f"Pre-flight issues detected: {top_diagnostics}"
        )
    
    if solver_status == "UNKNOWN":
        return (
            "The generator timed out without finding a solution. This usually happens when "
            "constraints are very tight (e.g., too few lab rooms or faculty are over-capacity). "
            "Try increasing the timeout or adding more rooms."
        )
    
    return (
        f"The generator could not find a valid solution ({solver_status}). "
        "This is likely due to a conflict in requirements. Review faculty capacity, "
        "weekly cohort load, and parallel lab room availability."
    )
