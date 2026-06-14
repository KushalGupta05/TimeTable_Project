def calculate_priority_order(faculty_list):
    def get_priority(faculty):
        qualified_subjects = faculty.get("subjects", faculty.get("qualified_subjects", []))
        if isinstance(qualified_subjects, str):
            import json
            try:
                qualified_subjects = json.loads(qualified_subjects)
            except:
                qualified_subjects = []
                
        if len(qualified_subjects) == 1:
            return 1000
            
        max_hours = int(faculty.get("max_hours", 20))
        current_load = int(faculty.get("current_load", 0))
        hours_remaining = max_hours - current_load
        
        if hours_remaining < 8:
            return 500
            
        return hours_remaining * len(qualified_subjects)

    return sorted(faculty_list, key=get_priority, reverse=True)

def check_overflow_risk(faculty_id, current_load, session_hours, max_hours):
    return current_load + session_hours > max_hours * 0.85
