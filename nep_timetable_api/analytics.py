from __future__ import annotations

from collections import defaultdict
from typing import Any

from nep_timetable_generator import FACULTY_TYPE_LIMITS, DEFAULT_SCHEDULE_CONFIG


def build_analytics(
    *,
    solution: list[dict[str, Any]],
    subjects: list[dict[str, Any]],
    faculty: list[dict[str, Any]],
    rooms: list[dict[str, Any]],
    student_groups: list[dict[str, Any]],
    solver_stats: dict[str, Any],
    backlog_targets: list[Any],
    backlog_warnings: list[str],
    schedule_config: dict[str, Any] | None = None,
) -> dict[str, Any]:
    calendar = {**DEFAULT_SCHEDULE_CONFIG, **(schedule_config or {})}
    faculty_utilization = _faculty_utilization(solution, faculty)
    room_utilization = _room_utilization(solution, rooms, len(calendar["days"]) * (calendar["slots_per_day"] - 1))
    lab_rotation = _lab_rotation(solution, student_groups)
    backlog_support = _backlog_support(solution, backlog_targets, backlog_warnings)
    comfort = _student_comfort_metrics(solution, calendar)

    return {
        "kpis": {
            "total_sessions_scheduled": len(solution),
            "total_unscheduled": 0,
            "total_subjects": len(subjects),
            "total_faculty": len(faculty),
            "total_rooms": len(rooms),
            "total_sections": len(student_groups),
            "solver_status": solver_stats.get("status"),
            "solver_wall_time_seconds": solver_stats.get("wall_time_seconds"),
            "hard_constraints_met": "all_model_constraints",
            "student_idle_gap_slots": comfort["gap_slots"],
            "isolated_student_classes": comfort["isolated_classes"],
            "backlog_warning_count": len(backlog_warnings),
        },
        "faculty_utilization": faculty_utilization,
        "room_utilization": room_utilization,
        "lab_rotation": lab_rotation,
        "backlog_support": backlog_support,
    }


def _faculty_utilization(solution: list[dict[str, Any]], faculty: list[dict[str, Any]]) -> list[dict[str, Any]]:
    rows = []
    for member in sorted(faculty, key=lambda item: item["name"]):
        entries = [entry for entry in solution if entry["faculty"] == member["name"]]
        theory_hours = sum(entry["workload"] for entry in entries if entry["type"] == "Theory")
        lab_hours = sum(entry["workload"] for entry in entries if entry["type"] == "Lab")
        teaching_hours = theory_hours + lab_hours
        internship = int(member.get("reserved_internship_hours", 1))
        project = int(member.get("reserved_project_hours", 1))
        reserved = internship + project
        total_load = teaching_hours + reserved
        raw_max = int(member.get("raw_max_hours", FACULTY_TYPE_LIMITS.get(member["type"], 20)))
        total_capacity = raw_max + reserved
        utilization = (total_load / total_capacity * 100) if total_capacity else 0
        rows.append(
            {
                "faculty": member["name"],
                "designation": member["type"],
                "theory_hours": theory_hours,
                "lab_hours": lab_hours,
                "teaching_hours": teaching_hours,
                "reserved_hours": reserved,
                "total_working_hours": total_load,
                "raw_max_hours": raw_max,
                "teaching_capacity": total_capacity,
                "utilization_percent": round(utilization, 1),
                "status": _utilization_status(utilization),
            }
        )
    return rows


def _room_utilization(solution: list[dict[str, Any]], rooms: list[dict[str, Any]], total_available: int) -> list[dict[str, Any]]:
    rows = []
    for room in sorted(rooms, key=lambda item: item["name"]):
        entries = [entry for entry in solution if entry["room"] == room["name"]]
        hours_used = sum(entry["duration"] for entry in entries)
        utilization = (hours_used / total_available * 100) if total_available else 0
        rows.append(
            {
                "room": room["name"],
                "room_type": room["type"],
                "capacity": room["capacity"],
                "hours_used": hours_used,
                "total_available": total_available,
                "utilization_percent": round(utilization, 1),
            }
        )
    return rows


def _lab_rotation(
    solution: list[dict[str, Any]], student_groups: list[dict[str, Any]]
) -> list[dict[str, Any]]:
    rows = []
    for group in student_groups:
        lab_sessions = [
            entry
            for entry in solution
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
            if complete and unique_subjects and unique_rooms and unique_faculty:
                status = "Limited rotation" if lab_subject_count < expected_batches else "Complete rotation"
                note = "" if status == "Complete rotation" else f"{lab_subject_count} lab subjects for {expected_batches} batches"
            else:
                status = "Check block"
                note = (
                    f"complete={complete}; unique_subjects={unique_subjects}; "
                    f"unique_rooms={unique_rooms}; unique_faculty={unique_faculty}"
                )
            rows.append(
                {
                    "group": group["name"],
                    "day": sessions_sorted[0]["day_name"],
                    "time": sessions_sorted[0]["time"],
                    "status": status,
                    "rooms": rooms,
                    "notes": note,
                    "assignments": [
                        {
                            "batch": session["batch"],
                            "subject": session["subject"],
                            "faculty": session["faculty"],
                            "room": session["room"],
                        }
                        for session in sessions_sorted
                    ],
                }
            )
    return rows


def _backlog_support(
    solution: list[dict[str, Any]],
    backlog_targets: list[Any],
    backlog_warnings: list[str],
) -> dict[str, Any]:
    return {
        "students": [
            {
                "student": target.student_name,
                "current_group": target.current_group,
                "current_batch": target.current_batch,
                "subject": target.subject,
                "target_group": target.target_group,
                "target_batch": target.target_batch,
                "status": _backlog_status(solution, target),
            }
            for target in backlog_targets
        ],
        "warnings": backlog_warnings,
    }


def _backlog_status(solution: list[dict[str, Any]], target: Any) -> str:
    overlap_slots = _backlog_overlap_slots(solution, target)
    if overlap_slots == 0:
        return "Protected"
    slot_label = "slot" if overlap_slots == 1 else "slots"
    return f"Overlap accepted ({overlap_slots} {slot_label})"


def _backlog_overlap_slots(solution: list[dict[str, Any]], target: Any) -> int:
    overlap_slots = 0
    current_entries = [
        entry
        for entry in solution
        if entry["group"] == target.current_group
        and (entry["type"] == "Theory" or not target.current_batch or entry.get("batch") == target.current_batch)
    ]
    backlog_entries = [
        entry
        for entry in solution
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


def _student_comfort_metrics(solution: list[dict[str, Any]], calendar: dict[str, Any]) -> dict[str, int]:
    gap_slots = 0
    isolated_classes = 0
    cohorts: dict[str, list[dict[str, Any]]] = defaultdict(list)
    for entry in solution:
        if entry["type"] == "Theory":
            batches = sorted(
                {
                    item["batch"]
                    for item in solution
                    if item["group"] == entry["group"] and item.get("batch")
                }
            ) or [entry["group"]]
            for batch in batches:
                cohorts[batch].append(entry)
        elif entry.get("batch"):
            cohorts[entry["batch"]].append(entry)

    for entries in cohorts.values():
        for day in range(len(calendar["days"])):
            occupied = set()
            for entry in entries:
                if entry["day"] != day:
                    continue
                for slot in range(entry["start_slot"], entry["end_slot"]):
                    if slot != calendar["lunch_slot"]:
                        occupied.add(slot)
            if not occupied:
                continue
            for slot in range(calendar["slots_per_day"]):
                if slot == calendar["lunch_slot"]:
                    continue
                if slot not in occupied and any(s < slot for s in occupied) and any(s > slot for s in occupied):
                    gap_slots += 1
                if slot in occupied and (slot - 1 not in occupied) and (slot + 1 not in occupied):
                    isolated_classes += 1
    return {"gap_slots": gap_slots, "isolated_classes": isolated_classes}


def _utilization_status(utilization: float) -> str:
    if utilization < 80:
        return "green"
    if utilization <= 95:
        return "amber"
    return "red"
