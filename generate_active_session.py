import os
import sys
import json
from pathlib import Path

# Add project root to path to import nep_timetable_api
sys.path.append(os.getcwd())

from nep_timetable_api.config import Settings
from nep_timetable_api.repositories import get_active_session, build_engine_snapshot
from nep_timetable_generator import ThreeLayerTimetableGenerator

def run_generation():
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
    
    # Debug: check workloads
    print(f"Loaded {len(snapshot['student_groups'])} student groups.")
    
    generator = ThreeLayerTimetableGenerator()
    
    # Custom Comfort Config for high compactness and 4-day compression
    comfort_config = {
        "late_slot_weight": 0,
        "student_gap_weight": 500,     # High but not impossible
        "isolated_class_weight": 200,
        "faculty_gap_weight": 50,
        "day_compression_weight": 8000, # Very high to force 4-day week
        "max_student_hours_per_day": 8,  # Allow slightly longer days to fit 4-day week
    }

    print("\nStarting generation process...")
    output_xlsx = "timetable_active_session.xlsx"
    output_json = "timetable_active_session.json"
    
    try:
        from nep_timetable_api.orchestrator import run_refinement_loop
        # Make dummy existing_entries for now
        existing_entries = []

        # Make output_dir
        import uuid
        output_dir = Path("outputs") / str(uuid.uuid4())
        output_dir.mkdir(parents=True, exist_ok=True)

        inputs = {
            "subjects": snapshot["subjects"],
            "faculty": snapshot["faculty"],
            "rooms": snapshot["rooms"],
            "student_groups": snapshot["student_groups"],
            "programs": snapshot["programs"]
        }

        solution = run_refinement_loop(
            generator=generator,
            inputs=inputs,
            comfort_config=comfort_config,
            schedule_config=None,
            existing_entries=existing_entries,
            target_dept_id=None,
            layer1_timeout=120,
            output_dir=output_dir,
            ollama_url=settings.ollama_url,
            ollama_model=settings.ollama_model
        )
        
        if solution:
            generator.finalize_report(solution, output_file=output_xlsx)
            print(f"\nSUCCESS: Timetable generated and saved to {output_xlsx}")
            # Ensure JSON is also saved
            with open(output_json, 'w') as f:
                json.dump(solution, f, indent=2)
            print(f"JSON data saved to {output_json}")
        else:
            print("\nFAILURE: Could not find a feasible solution.")
            
    except Exception as e:
        print(f"\nEXCEPTION during generation: {e}")
        import traceback
        traceback.print_exc()

if __name__ == "__main__":
    run_generation()
