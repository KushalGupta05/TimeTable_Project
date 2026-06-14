import json
import httpx
from typing import Dict, Any, Optional

class InfeasibilityExplainer:
    def __init__(self, ollama_url: str = "http://localhost:11434", model: str = "phi3.5:latest"):
        self.url = f"{ollama_url}/api/generate"
        self.model = model

    async def explain(self, context: Dict[str, Any]) -> Optional[Dict[str, Any]]:
        prompt = f"""
You are a constraint programming expert. The timetable solver returned INFEASIBLE with this context:
- Total faculty: {context.get('faculty_count')}
- Faculty capacities: {json.dumps(context.get('faculty_capacities'))}
- Total rooms: {context.get('room_count')}
- Room types: {json.dumps(context.get('room_types'))}
- Sessions to schedule: {context.get('session_count')}
- Hard constraints active: {json.dumps(context.get('constraints'))}
- Last added constraint: {context.get('last_constraint')}

Identify the most likely cause and suggest exactly ONE constraint to relax. 
Respond only in JSON:
{{
  "likely_cause": "explanation in plain English",
  "constraint_to_relax": "constraint name",
  "suggested_change": "specific change to make",
  "confidence": 0.0-1.0
}}
"""
        async with httpx.AsyncClient(timeout=30.0) as client:
            try:
                resp = await client.post(self.url, json={
                    "model": self.model,
                    "prompt": prompt,
                    "stream": False,
                    "format": "json"
                })
                resp.raise_for_status()
                result = json.loads(resp.json()["response"])
                return result
            except Exception as e:
                print(f"Infeasibility Explainer Error: {e}")
                return None
