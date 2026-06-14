import json
import httpx
from typing import Dict, Any, Optional, List

class ConstraintParser:
    def __init__(self, ollama_url: str = "http://localhost:11434", model: str = "phi3.5:latest"):
        self.url = f"{ollama_url}/api/generate"
        self.model = model

    async def parse(self, text: str) -> Optional[Dict[str, Any]]:
        prompt = f"""
Convert this teacher preference to structured constraints. 
Today's date context: slots are numbered 0-7 (09:30=0, 10:30=1, 11:30=2, 12:30=3, 13:30=4, 14:30=5, 15:30=6, 16:30=7). 
Days: 0=Monday, 1=Tuesday, 2=Wednesday, 3=Thursday, 4=Friday.

Teacher said: '{text}'

Respond ONLY in JSON:
{{
  "blocked_slots": [
    {{"day": int, "slot": int}}
  ],
  "max_consecutive_hours": int or null,
  "preferred_end_slot": int or null,
  "max_hours_per_day": int or null,
  "confidence": 0.0-1.0,
  "plain_english_summary": "what was understood"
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
                
                # Validation
                if result.get("confidence", 0) < 0.7:
                    return None
                
                # Hard rules validation
                blocked = result.get("blocked_slots", [])
                if not isinstance(blocked, list): return None
                for b in blocked:
                    if not (0 <= b.get("day", -1) <= 4): return None
                    if not (0 <= b.get("slot", -1) <= 7): return None
                
                max_c = result.get("max_consecutive_hours")
                if max_c is not None and not (1 <= max_c <= 6):
                    result["max_consecutive_hours"] = None
                
                return result
            except Exception as e:
                print(f"Constraint Parser Error: {e}")
                return None
