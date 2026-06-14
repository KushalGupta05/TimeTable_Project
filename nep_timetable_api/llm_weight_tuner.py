import json
import asyncio
import httpx
import os
from typing import Dict, Any, List
from pathlib import Path
from nep_timetable_generator import ThreeLayerTimetableGenerator, DEFAULT_COMFORT_CONFIG
from collections import defaultdict

class QualityAnalyzer:
    def __init__(self, solution: List[Dict[str, Any]], faculty_data: List[Dict[str, Any]]):
        self.solution = solution
        self.faculty_data = {f['name']: f for f in faculty_data}
        self.groups = defaultdict(list)
        for s in solution:
            self.groups[s['group']].append(s)

    def analyze(self) -> Dict[str, Any]:
        metrics = {
            "total_gap_hours": 0,
            "late_slot_count": 0,
            "faculty_overload_count": 0,
            "max_daily_span": 0,
            "consecutive_subject_violations": 0
        }

        # 1. Total Gaps & Daily Span
        for group_name, sessions in self.groups.items():
            # Handle batches if necessary, but group-level is a good proxy for general quality
            # Actually, to be precise, we should look at cohorts (Theory + specific Batch)
            # For simplicity in tuner, we'll use group sessions
            days_sess = defaultdict(list)
            for s in sessions:
                days_sess[s['day']].append(s)
            
            for d, d_sess in days_sess.items():
                sorted_s = sorted(d_sess, key=lambda x: x['start_slot'])
                if not sorted_s: continue
                
                # Daily Span
                span = sorted_s[-1]['end_slot'] - sorted_s[0]['start_slot']
                metrics["max_daily_span"] = max(metrics["max_daily_span"], span)
                
                # Gaps
                last_e = sorted_s[0]['end_slot']
                for s in sorted_s[1:]:
                    if s['start_slot'] > last_e:
                        metrics["total_gap_hours"] += (s['start_slot'] - last_e)
                    
                    # Consecutive subject violations (same subject twice in a row)
                    # Note: OR-Tools already has some constraints but let's count for tuner
                    if s['start_slot'] == last_e and s['subject'] == sorted_s[sorted_s.index(s)-1]['subject']:
                        metrics["consecutive_subject_violations"] += 1
                    
                    last_e = max(last_e, s['end_slot'])

        # 2. Late Slots (Slot 6 and 7)
        for s in self.solution:
            if s['start_slot'] >= 6:
                metrics["late_slot_count"] += 1

        # 3. Faculty Overload
        fac_loads = defaultdict(int)
        for s in self.solution:
            fac_loads[s['faculty']] += s['workload']
        
        for name, load in fac_loads.items():
            fac = self.faculty_data.get(name)
            if fac:
                # Use raw_max if available, else default from designation
                from nep_timetable_generator import FACULTY_TYPE_LIMITS
                limit = fac.get('max_hours') or FACULTY_TYPE_LIMITS.get(fac.get('type'), 20)
                if load > limit:
                    metrics["faculty_overload_count"] += 1
        
        return metrics

async def tune_weights(session_id: str, tenant_id: str, inputs: Dict[str, Any]):
    ollama_url = os.getenv("OLLAMA_URL", "http://localhost:11434")
    model = os.getenv("OLLAMA_MODEL", "phi3.5:latest")
    
    current_weights = {
        "gap_penalty": 800,
        "late_slot_penalty": 200,
        "faculty_overload_penalty": 1000,
        "room_preference_weight": 500,
        "consecutive_subject_penalty": 300,
        "lab_sync_penalty": 6000
    }
    
    best_score = float('inf')
    best_weights = current_weights.copy()
    logs = []

    for i in range(5):
        print(f"\n--- Iteration {i+1} ---")
        # Run Solver
        generator = ThreeLayerTimetableGenerator()
        comfort_config = {
            "student_gap_weight": current_weights["gap_penalty"],
            "late_slot_weight": current_weights["late_slot_penalty"],
            "lab_sync_weight": current_weights["lab_sync_penalty"],
            "faculty_overload_penalty": current_weights["faculty_overload_penalty"], # Map to our new weight
            "room_preference_weight": current_weights["room_preference_weight"],
            "consecutive_subject_penalty": current_weights["consecutive_subject_penalty"]
        }
        
        # We need to ensure the generator uses these weights. 
        # I'll need to patch nep_timetable_generator.py to respect these names if they differ.
        
        candidates = generator.generate_candidates(
            **inputs,
            comfort_config=comfort_config,
            num_candidates=1,
            layer1_timeout=60, # Quick run for tuning
            active_session_id=session_id
        )
        
        if not candidates:
            print("No solution found in this iteration.")
            continue
            
        solution = candidates[0]
        analyzer = QualityAnalyzer(solution, inputs['faculty'])
        metrics = analyzer.analyze()
        
        # Calculate a aggregate "badness" score (lower is better)
        # We can weight the metrics based on their importance
        score = (metrics["total_gap_hours"] * 10 + 
                 metrics["late_slot_count"] * 5 + 
                 metrics["faculty_overload_count"] * 100 + 
                 metrics["max_daily_span"] * 20 + 
                 metrics["consecutive_subject_violations"] * 15)
        
        logs.append({
            "iteration": i+1,
            "weights": current_weights.copy(),
            "metrics": metrics,
            "score": score
        })
        
        print(f"Weights: {current_weights}")
        print(f"Metrics: {metrics}")
        print(f"Aggregate Score: {score}")

        # Check targets
        if (metrics["total_gap_hours"] < 40 and 
            metrics["late_slot_count"] < 20 and 
            metrics["faculty_overload_count"] == 0 and 
            metrics["max_daily_span"] < 5 and 
            metrics["consecutive_subject_violations"] < 10):
            print("All targets met!")
            best_weights = current_weights.copy()
            break

        if score < best_score:
            best_score = score
            best_weights = current_weights.copy()
        else:
            # Revert if worse
            current_weights = best_weights.copy()

        # Ask LLM for new weights
        prompt = f"""
        You are an optimization expert for school timetables. 
        Current metrics: {json.dumps(metrics)}
        Current weights: {json.dumps(current_weights)}
        Target: total_gap_hours < 40, late_slot_count < 20, faculty_overload_count = 0, max_daily_span < 5, consecutive_subject_violations < 10.
        
        Suggest new weights to improve the score. Higher weights mean more penalty for that violation.
        Respond ONLY in JSON:
        {{
            "gap_penalty": int,
            "late_slot_penalty": int,
            "faculty_overload_penalty": int,
            "room_preference_weight": int,
            "consecutive_subject_penalty": int,
            "reasoning": "short explanation"
        }}
        """
        
        async with httpx.AsyncClient(timeout=60.0) as client:
            try:
                resp = await client.post(f"{ollama_url}/api/generate", json={
                    "model": model,
                    "prompt": prompt,
                    "stream": False,
                    "format": "json",
                    "options": {"temperature": 0}
                })
                resp.raise_for_status()
                result = json.loads(resp.json()["response"])
                
                # Validation
                valid = True
                for key in ["gap_penalty", "late_slot_penalty", "faculty_overload_penalty", "room_preference_weight", "consecutive_subject_penalty"]:
                    val = result.get(key)
                    if not isinstance(val, int) or val < 100 or val > 10000:
                        valid = False
                        break
                
                if valid:
                    current_weights = {k: result[k] for k in current_weights.keys()}
                    print(f"LLM Reasoning: {result.get('reasoning')}")
                else:
                    print("LLM returned invalid weights. Skipping update.")
            except Exception as e:
                print(f"LLM Error: {e}")

    # Save best weights
    output_path = Path("output_quick/best_weights.json")
    output_path.parent.mkdir(parents=True, exist_ok=True)
    with open(output_path, "w") as f:
        json.dump(best_weights, f, indent=2)
    
    print(f"\nBest weights saved to {output_path}")
    return logs
