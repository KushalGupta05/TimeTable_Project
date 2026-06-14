import json
import re
import asyncio
import httpx
from typing import List, Dict, Any, Optional
from collections import defaultdict
from pydantic import BaseModel, Field

class LLMVote(BaseModel):
    best: int = Field(ge=0)
    reason: str
    problems: list[str] = Field(default_factory=list)

class LLMEvaluator:
    def __init__(self, ollama_url: str = "http://localhost:11434", model: str = "phi3.5:latest"):
        self.url = f"{ollama_url}/api/generate"
        self.model = model

    def _build_batch_schedule(self, batch_name: str, group_name: str, entries: list) -> dict:
        """Build a clean per-day schedule for a specific batch."""
        days = ["Monday", "Tuesday", "Wednesday", "Thursday", "Friday"]
        schedule = {d: [] for d in days}
        
        for entry in entries:
            # Include theory (belongs to whole group) + labs for this batch
            if entry["type"] == "Theory" or entry.get("batch") == batch_name:
                day_name = days[entry["day"]] if entry["day"] < len(days) else f"Day {entry['day']}"
                schedule[day_name].append({
                    "time": entry["time"],
                    "subject": entry["subject"],
                    "type": entry["type"],
                    "start_slot": entry["start_slot"],
                    "duration": entry["duration"]
                })
                
        # Sort each day by start_slot
        for day in schedule:
            schedule[day].sort(key=lambda x: x["start_slot"])
            
        return schedule

    def _prepare_prompt(self, batch_name: str, candidates: List[List[Dict[str, Any]]], global_overloads: List[str] = None) -> str:
        prompt = f"""You are a college timetable reviewer. Look at candidate weekly schedules for student batch '{batch_name}' and pick the best one.
Rules:
- A student should NOT come to college for just one 2-hour lab and nothing else. That wastes their entire day.
- Classes should be packed together without big empty gaps.
- Students should start at a consistent time each day (no 9:30 AM one day and 2:30 PM the next).
- Teachers should not be assigned more hours than their limit.

"""
        if global_overloads is None:
            global_overloads = []

        for i, entries in enumerate(candidates):
            prompt += f"Candidate {i}:\n"
            
            if i < len(global_overloads) and global_overloads[i]:
                prompt += f"  System-wide Overloaded Faculty: {global_overloads[i]}\n"
            
            # Identify group name from entries (if any exist)
            group_name = "Unknown"
            if entries:
                group_name = entries[0].get("group", "Unknown")
            
            schedule = self._build_batch_schedule(batch_name, group_name, entries)
            
            for day, day_entries in schedule.items():
                if not day_entries:
                    prompt += f"  {day}: [EMPTY - no classes]\n"
                else:
                    # Detect wasted day specifically for the prompt
                    theory_count = sum(1 for e in day_entries if e["type"] == "Theory")
                    lab_hours = sum(e["duration"] for e in day_entries if e["type"] == "Lab")
                    
                    is_wasted = theory_count == 0 and 0 < lab_hours <= 2
                    
                    classes_str = " -> ".join([f"{e['time']} {e['subject']} ({e['type']})" for e in day_entries])
                    if is_wasted:
                        prompt += f"  {day}: {classes_str} <- WASTED DAY! Only one lab, nothing else.\n"
                    else:
                        prompt += f"  {day}: {classes_str}\n"
            prompt += "\n"

        prompt += """Reply ONLY with this JSON:
{"best": 0, "reason": "short explanation", "problems": ["Thursday is wasted for Candidate 0"]}"""
        return prompt

    async def evaluate_batch(self, batch_name: str, candidates: List[List[Dict[str, Any]]], active_session_id: str = "unknown", global_overloads: List[str] = None) -> LLMVote:
        prompt = self._prepare_prompt(batch_name, candidates, global_overloads)
        print(f"   [LLM] Evaluating batch {batch_name} for session {active_session_id}...")
        payload = {
            "model": self.model,
            "prompt": prompt,
            "stream": False,
            "format": "json"
        }
        
        import asyncio
        max_retries = 3
        for attempt in range(max_retries):
            try:
                # Increased timeout to 180s to let Ollama finish
                async with httpx.AsyncClient(timeout=180.0) as client:
                    resp = await client.post(self.url, json=payload)
                    resp.raise_for_status()
                    result = resp.json()
                    text = result.get("response", "")
                    
                    # [DEBUG] Print raw response for verification
                    print(f"\n--- RAW OLLAMA RESPONSE FOR {batch_name} ---")
                    print(text)
                    print("-------------------------------------------\n")
                    
                    # Robust JSON parsing
                    try:
                        clean_text = re.sub(r'```(?:json)?\n?(.*?)\n?```', r'\1', text, flags=re.DOTALL).strip()
                        start = clean_text.find('{')
                        end = clean_text.rfind('}')
                        if start != -1 and end != -1 and end >= start:
                            clean_text = clean_text[start:end+1]
                        data = json.loads(clean_text)
                        
                        if "best_candidate_index" in data and "best" not in data:
                            data["best"] = data["best_candidate_index"]
                        if "confidence_score" in data and "problems" not in data:
                            data["problems"] = []
                        
                        best_idx = int(data.get("best", 0))
                        if best_idx < 0 or best_idx >= len(candidates):
                            best_idx = 0
                        data["best"] = best_idx
                        
                        return LLMVote(**data)
                    except Exception as parse_e:
                        raise ValueError(f"JSON parsing failed. Raw text: {text}. Error: {parse_e}")
            except Exception as e:
                print(f"LLM Error for batch {batch_name} on attempt {attempt+1}/{max_retries}: {e}")
                if attempt < max_retries - 1:
                    await asyncio.sleep(2 ** attempt) # Exponential backoff
                else:
                    return LLMVote(
                        best=0, 
                        reason=f"Fallback due to persistent error: {str(e)}", 
                        problems=[]
                    )

    async def evaluate_all_groups(self, groups_data: Dict[str, List[List[Dict[str, Any]]]], active_session_id: str = "unknown", global_overloads: List[str] = None) -> Dict[str, LLMVote]:
        """
        Evaluate per batch. We extract all unique batches from the candidate data.
        Returns a dict mapping batch_name to LLMVote.
        """
        # Find all unique batches across all candidates in all groups
        batch_candidates = defaultdict(list) # batch_name -> list of candidates
        
        tasks = []
        batch_names = []
        
        for group_name, group_candidates in groups_data.items():
            # Find batches for this group
            batches_in_group = set()
            for cand in group_candidates:
                for e in cand:
                    if e.get("batch"):
                        batches_in_group.add(e["batch"])
            
            # If no batches (e.g. only theory group without sub-batches), evaluate as a single batch
            if not batches_in_group:
                batches_in_group.add(group_name)
                
            for batch_name in batches_in_group:
                batch_names.append(batch_name)
                tasks.append(self.evaluate_batch(batch_name, group_candidates, active_session_id=active_session_id, global_overloads=global_overloads))
        
        results = await asyncio.gather(*tasks)
        return dict(zip(batch_names, results))
