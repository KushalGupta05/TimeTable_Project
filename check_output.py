import json

try:
    with open('d:/SIH-DEMO/Demo/output_quick/timetable_enhanced_nep.json', 'r') as f:
        data = json.load(f)
        
    sessions = data if isinstance(data, list) else data.get('sessions', [])
    for item in sessions:
        if item.get("type") == "Lab" and "IT 2-A" in item.get("group", ""):
            print(f"Session: {item.get('session_id', item.get('id', 'N/A'))} | Sub: {item.get('subject')} | Batch: {item.get('batch')} | Day: {item.get('day_name')} | Time: {item.get('time')} | Room: {item.get('room')}")
except Exception as e:
    print(f"Error: {e}")
