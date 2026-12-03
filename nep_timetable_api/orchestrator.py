from __future__ import annotations

import json
from pathlib import Path
from typing import Any
import copy

from nep_timetable_generator import ThreeLayerTimetableGenerator, Layer1HardConstraintSolver
from timetable_critic import analyze_timetable

def filter_top_rules(rules: list[dict[str, Any]]) -> list[dict[str, Any]]:
    """
    Select the most impactful rules for the solver to avoid thrashing.
    CAP: top 3 CRITICAL_GAP + top 2 LATE_DAY + top 2 GROUP_SPAN.
    """
    # Sort by priority descending
    sorted_rules = sorted(rules, key=lambda x: x.get('priority', 0), reverse=True)
    
    selected = []
    gap_count = 0
    late_count = 0
    span_count = 0
    overload_count = 0
    wasted_count = 0
    
    for rule in sorted_rules:
        r_type = rule.get('type')
        subtype = rule.get('subtype')
        
        if r_type == "WASTED_DAY":
            if wasted_count < 3:
                selected.append(rule)
                wasted_count += 1
        elif r_type == "FACULTY_OVERLOAD":
            if overload_count < 2:
                selected.append(rule)
                overload_count += 1
        elif r_type == "CRITICAL_GAP" and subtype == "GROUP_SPAN":
            if span_count < 2:
                selected.append(rule)
                span_count += 1
        elif r_type == "CRITICAL_GAP":
            if gap_count < 3:
                selected.append(rule)
                gap_count += 1
        elif r_type == "LATE_DAY":
            if late_count < 2:
                selected.append(rule)
                late_count += 1
                
    return selected

def score_timetable(solution: list[dict[str, Any]], faculty_capacities: dict[str, int] = None, lunch_slot: int = 3) -> float:
    """
    Simple heuristic score: higher is better.
    Base 1000 - penalties.
    """
    if not solution:
        return 0
    
    score = 10000
    # We use a temp file to run the critic logic for scoring
    # (Or we could refactor critic to take list directly, but for now we follow pattern)
    import tempfile
    import os
    
    with tempfile.NamedTemporaryFile(mode='w', suffix='.json', delete=False) as f:
        json.dump(solution, f)
        temp_path = f.name
        
    try:
        rules = analyze_timetable(temp_path, faculty_capacities=faculty_capacities, lunch_slot=lunch_slot)
        for rule in rules:
            priority = rule.get('priority', 0)
            # Penalize based on critic priority
            score -= priority * 10
    finally:
        if os.path.exists(temp_path):
            os.remove(temp_path)
            
    return score

def run_refinement_loop(
    generator: ThreeLayerTimetableGenerator,
    inputs: dict[str, Any],
    comfort_config: dict[str, Any] | None,
    schedule_config: dict[str, Any] | None,
    existing_entries: list[dict[str, Any]],
    target_dept_id: str | None,
    layer1_timeout: int,
    output_dir: Path,
    ollama_url: str = "http://localhost:11434",
    ollama_model: str = "phi3.5:latest"
) -> list[dict[str, Any]] | None:
    """
    Iterative refinement loop:
    1. Generate base
    2. Criticize
    3. Inject top rules + Warm start
    4. Repeat max 3 times
    """
    
    print("\n[ORCHESTRATOR] Starting refinement loop...")
    
    # Iteration 0: Base Run
    candidates = generator.generate_candidates(
        subjects=inputs["subjects"],
        faculty=inputs["faculty"],
        rooms=inputs["rooms"],
        student_groups=inputs["student_groups"],
        programs=inputs["programs"],
        departments=inputs.get("departments", []),
        backlog_students=inputs.get("backlog_students", []),
        comfort_config=comfort_config,
        schedule_config=schedule_config,
        existing_entries=existing_entries,
        target_department_id=target_dept_id,
        layer1_timeout=layer1_timeout,
        num_candidates=1 # Start with 1 for speed in loop
    )
    
    if not candidates:
        print("[ORCHESTRATOR] Initial generation failed.")
        return None
        
    current_solution = candidates[0]

    faculty_capacities = {f["name"]: int(f.get("max_hours") or 20) for f in inputs.get("faculty", [])}
    lunch_slot = (schedule_config or {}).get("lunch_slot", 3)
    current_score = score_timetable(current_solution, faculty_capacities=faculty_capacities, lunch_slot=lunch_slot)
    
    # Save Iter 0
    iter_0_path = output_dir / "iter_0.json"
    with open(iter_0_path, "w") as f:
        json.dump(current_solution, f, indent=2)
        
    print(f"[ITER 0] Base Score: {current_score}")
    
    best_solver = generator.last_solver
    previous_solution = current_solution
    previous_score = current_score
    
    accumulated_rules = []
    
    for iteration in range(1, 4):
        # 1. Run Critic on previous result
        prev_path = output_dir / f"iter_{iteration-1}.json"
        rules = analyze_timetable(str(prev_path), faculty_capacities=faculty_capacities, lunch_slot=lunch_slot)
        
        critical = [r for r in rules if r.get('priority', 0) >= 50]
        print(f"[ITER {iteration}] {len(critical)} critical issues found")
        
        if not critical:
            print(f"[ITER {iteration}] No critical issues. Stopping refinement.")
            break
            
        # 2. Select top rules
        top_rules = filter_top_rules(critical)
        
        # 2.5 LLM Advisor step
        from .llm_advisor import LLMAdvisor
        advisor = LLMAdvisor(ollama_url=ollama_url, model=ollama_model)
        issue_summary = advisor.summarize_issues(critical, previous_solution)
        llm_fixes = advisor.suggest_fixes(issue_summary)
            
        advisor_rules = advisor.to_feedback_rules(llm_fixes, critical)
        merged_rules = filter_top_rules(top_rules + advisor_rules)
        
        accumulated_rules.extend(merged_rules)
        # Cap rules to prevent death spiral
        MAX_RULES = 5
        if len(accumulated_rules) > MAX_RULES:
            # Keep the newest rules (which address the current iteration's critical issues)
            accumulated_rules = accumulated_rules[-MAX_RULES:]

        print(f"[ITER {iteration}] Injecting {len(accumulated_rules)} accumulated rules")
        
        # 3. Generate with feedback
        new_candidates = generator.generate_candidates(
            subjects=inputs["subjects"],
            faculty=inputs["faculty"],
            rooms=inputs["rooms"],
            student_groups=inputs["student_groups"],
            programs=inputs["programs"],
            departments=inputs.get("departments", []),
            backlog_students=inputs.get("backlog_students", []),
            comfort_config=comfort_config,
            schedule_config=schedule_config,
            existing_entries=existing_entries,
            target_department_id=target_dept_id,
            layer1_timeout=120,
            num_candidates=1,
            feedback_rules=accumulated_rules
        )
        
        if not new_candidates:
            print(f"[ITER {iteration}] Solver failed completely with feedback. Reverting.")
            break
            
        new_sol = new_candidates[0]
        
        new_score = score_timetable(new_sol, faculty_capacities=faculty_capacities, lunch_slot=lunch_slot)
        print(f"[ITER {iteration}] Score: {previous_score} -> {new_score} ({'+' if new_score >= previous_score else ''}{new_score - previous_score})")
        
        if new_score < previous_score:
            print(f"[ITER {iteration}] Score got worse. [NO] Reverting.")
            # Keep previous as the result
            break
        else:
            print(f"[ITER {iteration}] Improved! [YES]")
            best_solver = generator.last_solver
            previous_solution = new_sol
            previous_score = new_score
            
            # Save progress
            iter_path = output_dir / f"iter_{iteration}.json"
            with open(iter_path, "w") as f:
                json.dump(new_sol, f, indent=2)
                
    generator.last_solver = best_solver
    return previous_solution
