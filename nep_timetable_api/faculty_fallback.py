import json
from .database import connect, utc_now
from .config import Settings

def find_substitute(subject_id, faculty_id, slot, day, session_id, db=None):
    """
    Query DB for qualified substitutes
    Filter: free at slot+day, under 85% capacity
    Sort by hours_remaining DESC
    Return best substitute or None
    Log every substitution to faculty_swaps table
    """
    settings = Settings.from_env()
    with connect(settings) as conn:
        rows = conn.execute(
            "SELECT * FROM faculty WHERE session_id = ?", 
            (session_id,)
        ).fetchall()
        
        substitutes = []
        for row in rows:
            fac = dict(row)
            if fac['id'] == faculty_id:
                continue
                
            try:
                subjects = json.loads(fac.get('qualified_subjects_json', '[]'))
            except:
                subjects = []
                
            if subject_id not in subjects:
                continue
                
            try:
                blocked = json.loads(fac.get('blocked_slots_json', '[]'))
            except:
                blocked = []
            
            is_free = True
            for b in blocked:
                if b.get('day') == day and b.get('slot') == slot:
                    is_free = False
                    break
            if not is_free:
                continue
                
            max_hours = fac.get('max_hours') or 20
            current_load = fac.get('current_load', 0)
            
            if current_load + 1 > max_hours * 0.85:
                continue
                
            fac['hours_remaining'] = max_hours - current_load
            substitutes.append(fac)
            
        substitutes.sort(key=lambda x: x['hours_remaining'], reverse=True)
        
        best_substitute = substitutes[0] if substitutes else None
        
        if best_substitute:
            # Need group_name, so we use a placeholder or add parameter if it was in function sig.
            # Function sig: find_substitute(subject_id, faculty_id, slot, day, session_id, db)
            conn.execute(
                """
                INSERT INTO faculty_swaps 
                (job_id, original_faculty, substitute_faculty, subject, group_name, day, slot, reason, created_at)
                VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)
                """,
                (None, faculty_id, best_substitute['id'], subject_id, None, day, slot, 'Capacity overflow fallback', utc_now())
            )
            
        return best_substitute
