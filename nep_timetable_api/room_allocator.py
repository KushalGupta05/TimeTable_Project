"""Room eligibility and occupancy constraints used by every generation entry point."""

from collections import defaultdict
from ortools.sat.python import cp_model


def assign_room_variables(solver):
    model = solver.model
    occupied = defaultdict(list)
    room_ids = {room["name"]: index for index, room in enumerate(solver.rooms)}
    has_oe_room = any(room.get("is_oe_room") for room in solver.rooms)

    for entry in solver.existing_entries:
        rid = room_ids.get(entry.get("room"))
        if rid is not None:
            start = entry["day"] * solver.slots_per_day + entry["start_slot"]
            duration = entry["end_slot"] - entry["start_slot"]
            occupied[rid].append(model.NewFixedSizeIntervalVar(start, duration, "published_room"))

    for session in solver.class_sessions:
        sid = session["id"]
        groups = set(session["groups"])
        departments = {solver.group_dept_map.get(group) for group in groups}
        allowed = []
        for rid, room in enumerate(solver.rooms):
            if room["type"] not in (session["type"], "Both") or room["capacity"] < session["group_size"]:
                continue
            if room.get("departments") and not departments.issubset(room["departments"]):
                continue
            if room.get("assigned_groups") and not groups.issubset(room["assigned_groups"]):
                continue
            if session["type"] == "Lab" and room.get("assigned_subjects") and session["subject"] not in room["assigned_subjects"]:
                continue
            if session.get("is_shared_oe") and has_oe_room and not room.get("is_oe_room"):
                continue
            allowed.append(rid)
        if not allowed:
            raise ValueError(f"No eligible {session['type'].lower()} room for {session['subject']} "
                             f"({', '.join(sorted(groups))}, {session['group_size']} students).")
        variables = solver.variables[sid]
        selected = model.NewIntVarFromDomain(cp_model.Domain.FromValues(allowed), f"room_{sid}")
        variables["room"] = selected
        for rid in allowed:
            present = model.NewBoolVar(f"uses_room_{sid}_{rid}")
            model.Add(selected == rid).OnlyEnforceIf(present)
            model.Add(selected != rid).OnlyEnforceIf(present.Not())
            occupied[rid].append(model.NewOptionalFixedSizeIntervalVar(
                variables["abs_start"], session["duration"], present, f"room_interval_{sid}_{rid}"
            ))

    for intervals in occupied.values():
        model.AddNoOverlap(intervals)
