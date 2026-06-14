import json
import requests
from typing import Dict, Any, List

class LLMAdvisor:
    def __init__(self, ollama_url: str = "http://localhost:11434", model: str = "phi3.5:latest"):
        self.url = f"{ollama_url}/api/generate"
        self.model = model

    def summarize_issues(self, critical_issues: List[Dict[str, Any]], previous_solution: List[Dict[str, Any]]) -> str:
        """
        Builds a human-readable summary of the top critic issues for the LLM.
        """
        summary = ""
        for i, issue in enumerate(critical_issues[:5]):  # Only ask about top 5 to keep context small
            r_type = issue.get("type")
            group = issue.get("group")
            day_idx = issue.get("day")
            days = ["Monday", "Tuesday", "Wednesday", "Thursday", "Friday"]
            day = days[day_idx] if 0 <= day_idx < 5 else f"Day {day_idx}"
            
            if r_type == "WASTED_DAY":
                summary += f"{i+1}. WASTED DAY: {group} on {day} — students come only for a short lab block. No other classes that day.\n"
            elif r_type == "CRITICAL_GAP":
                slots = issue.get("slots", [])
                summary += f"{i+1}. CRITICAL GAP: {group} on {day} — empty time between classes at slots {slots}.\n"
            elif r_type == "LATE_DAY":
                slots = issue.get("slots", [])
                summary += f"{i+1}. LATE DAY: {group} on {day} — first class starts late at slot {slots[0] if slots else 'unknown'}.\n"
            elif r_type == "FACULTY_OVERLOAD":
                summary += f"{i+1}. FACULTY OVERLOAD: Teacher {group} is assigned too many hours.\n"
        
        return summary

    def suggest_fixes(self, issue_summary: str) -> List[Dict[str, Any]]:
        if not issue_summary.strip():
            return []
            
        prompt = f"""You are reviewing a college timetable that has problems. Here are the issues found:

{issue_summary}

For each issue, suggest ONE fix from this list:
- "MOVE_LAB_TO_THEORY_DAY": Move the lonely lab to a day that already has theory classes for that batch.
- "ADD_THEORY_TO_LAB_DAY": Schedule a theory class on the same day as the lab.
- "COMPRESS_GAPS": Push classes closer together on that day.
- "SHIFT_TO_MORNING": Move classes to start before 11:30.
- "NO_FIX_NEEDED": The issue is acceptable.

Reply ONLY with a JSON array in this exact format:
[
  {{"issue": 1, "fix": "MOVE_LAB_TO_THEORY_DAY", "reason": "Batch already has theory on another day"}},
  {{"issue": 2, "fix": "COMPRESS_GAPS", "reason": "Push classes together"}}
]
"""
        import time
        max_retries = 3
        for attempt in range(max_retries):
            try:
                # Increased timeout to 180s to prevent premature failure, and added retries
                resp = requests.post(self.url, json={
                    "model": self.model,
                    "prompt": prompt,
                    "stream": False,
                    "format": "json"
                }, timeout=180.0)
                resp.raise_for_status()
                text = resp.json().get("response", "[]")
                
                # Robust parse
                import re
                clean_text = re.sub(r'```(?:json)?\n?(.*?)\n?```', r'\1', text, flags=re.DOTALL).strip()
                start = clean_text.find('[')
                end = clean_text.rfind(']')
                if start != -1 and end != -1 and end >= start:
                    clean_text = clean_text[start:end+1]
                return json.loads(clean_text)
            except Exception as e:
                print(f"LLM Advisor Error on attempt {attempt+1}/{max_retries}: {e}")
                if attempt < max_retries - 1:
                    time.sleep(2 ** attempt) # Exponential backoff
                else:
                    print("[WARNING] LLM offline or unresponsive after retries - skipping advisory layer cleanly.")
        return []

    def to_feedback_rules(self, llm_fixes: List[Dict[str, Any]], critical_issues: List[Dict[str, Any]]) -> List[Dict[str, Any]]:
        rules = []
        for fix_data in llm_fixes:
            issue_idx = fix_data.get("issue", 0) - 1
            if 0 <= issue_idx < len(critical_issues):
                original_issue = critical_issues[issue_idx]
                fix_action = fix_data.get("fix")
                
                # Map the LLM's plain English fix back to a solver rule with boosted priority
                if fix_action == "MOVE_LAB_TO_THEORY_DAY":
                    rule = original_issue.copy()
                    rule["priority"] = 120 # High boost to force moving the lab
                    rules.append(rule)
                elif fix_action == "ADD_THEORY_TO_LAB_DAY":
                    rule = original_issue.copy()
                    rule["priority"] = 100
                    rules.append(rule)
                elif fix_action == "COMPRESS_GAPS":
                    rule = original_issue.copy()
                    rule["priority"] = 110
                    rules.append(rule)
                elif fix_action == "SHIFT_TO_MORNING":
                    rule = original_issue.copy()
                    rule["priority"] = 90
                    rules.append(rule)
                    
        return rules
