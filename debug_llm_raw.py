import asyncio
import sys
import json
from pathlib import Path

sys.path.append(str(Path.cwd()))

from nep_timetable_api.config import Settings
from nep_timetable_api.repositories import build_engine_snapshot, get_unique_active_session
from nep_timetable_generator import ThreeLayerTimetableGenerator
from nep_timetable_api.llm_evaluator import LLMEvaluator

async def main():
    settings = Settings.from_env()
    tenant_id = "demo-tenant"
    
    active_session = get_unique_active_session(settings, tenant_id)
    print(f"Loading data for session: {active_session['name']}")
    
    snapshot = build_engine_snapshot(settings, tenant_id, active_session["id"])
    
    generator = ThreeLayerTimetableGenerator()
    # Generate candidates (limiting to 2 for speed, or 3 as requested)
    num_candidates = 3
    print(f"Generating {num_candidates} candidates...")
    candidates = generator.generate_candidates(
        subjects=snapshot["subjects"],
        faculty=snapshot["faculty"],
        rooms=snapshot["rooms"],
        student_groups=snapshot["student_groups"],
        programs=snapshot["programs"],
        layer1_timeout=60,
        num_candidates=num_candidates,
        active_session_id=active_session["id"]
    )
    
    if not candidates:
        print("Failed to generate candidates.")
        return

    # Evaluate ALL groups
    groups_data = {}
    for group in snapshot["student_groups"]:
        name = group["name"]
        groups_data[name] = [
            [e for e in cand if e["group"] == name]
            for cand in candidates
        ]
    
    evaluator = LLMEvaluator(ollama_url=settings.ollama_url, model=settings.ollama_model)
    print(f"\n--- EVALUATING ALL GROUPS ---")
    votes = await evaluator.evaluate_all_groups(groups_data, active_session_id=active_session["id"])
    
    print("\n--- FINAL VOTE SUMMARY ---")
    for group_name, vote in votes.items():
        print(f"Group: {group_name} | Winner: {vote.best_candidate_index} | Confidence: {vote.confidence_score}")
        print(f"Reason: {vote.reason}\n")

if __name__ == "__main__":
    asyncio.run(main())
