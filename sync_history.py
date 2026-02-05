import os
import json
import datetime

STARTUP_DIR = r"C:\Users\Mubeen Meer\AppData\Roaming\Microsoft\Windows\Start Menu\Programs\Startup"
SETTINGS_FILE = os.path.join(STARTUP_DIR, "settings.json")
HISTORY_FILE = os.path.join(STARTUP_DIR, "history.json")

def load_settings():
    if os.path.exists(SETTINGS_FILE):
        with open(SETTINGS_FILE, "r") as f:
            return json.load(f)
    return {}

def load_history():
    if os.path.exists(HISTORY_FILE):
        with open(HISTORY_FILE, "r") as f:
            return json.load(f)
    return []

def save_history(history):
    with open(HISTORY_FILE, "w") as f:
        json.dump(history, f, indent=4)

def sync():
    settings = load_settings()
    path = settings.get("download_path")
    
    if not path or not os.path.exists(path):
        print(f"Error: Download path not found: {path}")
        return

    history = load_history()
    # Create set of normalized titles for existing history
    existing_titles = set()
    for entry in history:
        t = entry.get('title', '').lower().strip()
        existing_titles.add(t)

    print(f"Scanning {path}...")
    added_count = 0
    
    for filename in os.listdir(path):
        if filename.endswith(('.mp3', '.mp4', '.m4a', '.wav')):
            # Remove extension
            title = os.path.splitext(filename)[0]
            clean_title = title.lower().strip()
            
            if clean_title not in existing_titles:
                new_entry = {
                    "id": "manual_scan",
                    "title": title,
                    "timestamp": datetime.datetime.now().isoformat()
                }
                history.append(new_entry)
                existing_titles.add(clean_title)
                try:
                    print(f"Added: {title}")
                except:
                    print(f"Added: {title.encode('ascii', 'ignore')}")
                added_count += 1

    if added_count > 0:
        save_history(history)
        print(f"Successfully added {added_count} songs to history.")
    else:
        print("No new songs found to add.")

if __name__ == "__main__":
    sync()
