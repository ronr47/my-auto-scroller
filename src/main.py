import json
import time
from pathlib import Path

HISTORY_FILE = Path(__file__).parent.parent / "data" / "history.json"

def load_history():
    if HISTORY_FILE.exists():
        with open(HISTORY_FILE, "r") as f:
            return json.load(f)
    return []

def save_history(history):
    with open(HISTORY_FILE, "w") as f:
        json.dump(history, f, indent=2)

def main():
    history = load_history()
    print("History loaded:", history)
    
    # Dummy autopilot loop
    for i in range(5):
        print(f"Auto-scrolling step {i+1}...")
        time.sleep(1)
    
    # Example: update history
    history.append(f"Video {len(history)+1}")
    save_history(history)
    print("History saved.")

if __name__ == "__main__":
    main()
