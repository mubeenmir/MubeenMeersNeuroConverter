import json
import os

STARTUP_DIR = r"C:\Users\Mubeen Meer\AppData\Roaming\Microsoft\Windows\Start Menu\Programs\Startup"
HISTORY_FILE = os.path.join(STARTUP_DIR, "history.json")

def clean():
    if not os.path.exists(HISTORY_FILE):
        return

    with open(HISTORY_FILE, "r") as f:
        history = json.load(f)

    # Filter out entries where ID is 'manual_scan' AND title ends with .temp
    # Or just title ends with .temp
    original_count = len(history)
    new_history = [
        entry for entry in history 
        if not (entry.get('title', '').lower().endswith('.temp'))
    ]

    if len(new_history) < original_count:
        with open(HISTORY_FILE, "w") as f:
            json.dump(new_history, f, indent=4)
        print(f"Removed {original_count - len(new_history)} temp entries.")
    else:
        print("No temp entries found.")

if __name__ == "__main__":
    clean()
