import os
import sys
import json
import asyncio
from pathlib import Path

# Add project root to path
sys.path.append(os.getcwd())

from nep_timetable_api.config import Settings
from nep_timetable_api.repositories import get_active_session, build_engine_snapshot
from nep_timetable_generator import ThreeLayerTimetableGenerator, Layer1HardConstraintSolver
from nep_timetable_api.orchestrator import run_refinement_loop
from nep_timetable_api.llm_evaluator import LLMEvaluator

async def test_pipeline():
    settings = Settings.from_env()
    tenant_id = settings.demo_tenant_id
    
    print(f"Targeting Tenant: {tenant_id}")
    active_session = get_active_session(settings, tenant_id)
    
    if not active_session:
        print("Error: No active session found.")
        return

    session_id = active_session["id"]
    print(f"Active Session: {active_session['name']} (ID: {session_id})")

    print("Fetching engine snapshot from database...")
    snapshot = build_engine_snapshot(settings, tenant_id, session_id)
    
    output_dir = Path("test_runs/orchestrator_test")
    output_dir.mkdir(parents=True, exist_ok=True)
    
    generator = ThreeLayerTimetableGenerator()
    
    comfort_config = {
        "late_slot_weight": 0,
        "student_gap_weight": 500,
        "isolated_class_weight": 200,
        "faculty_gap_weight": 50,
        "max_student_hours_per_day": 8,
    }
    
    timeout_seconds = 180
    
    print(f"\n[TEST] Running full orchestrator loop with {timeout_seconds}s timeout...")
    
    # --- STEP 1: MATHEMATICAL REFINEMENT LOOP ---
    print("\n--- STEP 1: MATHEMATICAL REFINEMENT LOOP ---")
    best_refined_solution = run_refinement_loop(
        generator=generator,
        inputs=snapshot,
        comfort_config=comfort_config,
        schedule_config=None,
        existing_entries=[],
        target_dept_id=None,
        layer1_timeout=timeout_seconds,
        output_dir=output_dir
    )

    if not best_refined_solution:
        print("FAILURE: Initial refinement failed.")
        return

    # --- STEP 2: GENERATING STRUCTURAL CANDIDATES ---
    print("\n--- STEP 2: GENERATING STRUCTURAL CANDIDATES ---")
    best_rules = getattr(generator.last_solver, 'feedback_rules', []) if generator.last_solver else []
    print(f"Using {len(best_rules)} refined rules for variants.")

    # Use predefined seeds for reproducibility
    seeds = [7, 13, 21, 31, 43]
    candidates = []
    for seed in seeds:
        print(f"\nGenerating Variant for Seed {seed}...")
        l1 = Layer1HardConstraintSolver(
            subjects=snapshot["subjects"],
            faculty=snapshot["faculty"],
            rooms=snapshot["rooms"],
            student_groups=snapshot["student_groups"],
            programs=snapshot["programs"],
            backlog_students=snapshot.get("backlog_students", []),
            comfort_config=comfort_config,
            schedule_config=None,
            existing_entries=[],
            target_department_id=None,
            use_hard_faculty_limits=True,
            feedback_rules=best_rules
        )
        l1.create_sessions()
        l1.create_variables()
        l1.add_hard_constraints()
        l1.add_soft_constraints_for_compactness()

        cand_sol = l1.solve(time_limit=120, random_seed=seed)

        if not cand_sol:
            print(f"[WARNING] Hard limits failed for seed {seed}. Retrying with soft limits.")
            l1_soft = Layer1HardConstraintSolver(
                subjects=snapshot["subjects"],
                faculty=snapshot["faculty"],
                rooms=snapshot["rooms"],
                student_groups=snapshot["student_groups"],
                programs=snapshot["programs"],
                backlog_students=snapshot.get("backlog_students", []),
                comfort_config=comfort_config,
                schedule_config=None,
                existing_entries=[],
                target_department_id=None,
                use_hard_faculty_limits=False,
                feedback_rules=best_rules
            )
            l1_soft.create_sessions()
            l1_soft.create_variables()
            l1_soft.add_hard_constraints()
            l1_soft.add_soft_constraints_for_compactness()
            cand_sol = l1_soft.solve(time_limit=120, random_seed=seed)
            l1 = l1_soft

        if cand_sol:
            candidates.append(cand_sol)
            generator.last_solver = l1            
    if not candidates:
        print("FAILURE: Variant generation failed.")
        return

    # --- STEP 3: LLM SUBJECTIVE EVALUATION ---
    print(f"\n--- STEP 3: LLM SUBJECTIVE EVALUATION ---")
    print(f"Asking LLM to evaluate {len(candidates)} variants for {len(snapshot['student_groups'])} groups...")
    evaluator = LLMEvaluator(
        ollama_url=settings.ollama_url,
        model=settings.ollama_model
    )
    
    groups_data = {}
    for group in snapshot["student_groups"]:
        name = group["name"]
        groups_data[name] = [
            [e for e in cand if e["group"] == name]
            for cand in candidates
        ]
    
    votes = await evaluator.evaluate_all_groups(groups_data, active_session_id=session_id)
    
    vote_counts = [0] * len(candidates)
    for group_name, vote in votes.items():
        vote_counts[vote.best] += 1
        print(f"  - {group_name} prefers Variant {vote.best} (Reason: {vote.reason})")

    winner_idx = vote_counts.index(max(vote_counts))
    solution = candidates[winner_idx]
    print(f"\nFinal Winner: Variant {winner_idx} with {max(vote_counts)} votes.")
    
    # --- STEP 4: WORKLOAD FIDELITY ASSERTION ---
    declared_faculty = {f["name"] for f in snapshot["faculty"]}
    assigned_faculty = {s["faculty"] for s in solution if s["faculty"] != "Institutional"}
    
    missing_faculty = declared_faculty - assigned_faculty
    if missing_faculty:
        print(f"\n[WARNING] FIDELITY ALERT: The generated timetable completely dropped the following declared faculty members: {', '.join(missing_faculty)}")
        print("This usually means the mathematical solver was forced to reduce scope (or faculty lacks qualified subjects) to find a feasible solution.")
    else:
        print("\n[SUCCESS] Workload Fidelity Check Passed: All declared faculty were assigned at least one class.")

    # Save final
    xlsx_path = output_dir / "final_timetable.xlsx"
    generator.finalize_report(solution, output_file=str(xlsx_path))
    print(f"\nSUCCESS: Final timetable saved to {xlsx_path}")

if __name__ == "__main__":
    asyncio.run(test_pipeline())
