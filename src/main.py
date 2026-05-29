import time
import json
from pathlib import Path

DATA_FILE = Path(__file__).parent.parent / "data" / "history.json"


def load_history():
    if DATA_FILE.exists():
        with open(DATA_FILE, "r") as f:
            return json.load(f)
    return []


def save_history(history):
    with open(DATA_FILE, "w") as f:
        json.dump(history, f, indent=2)


def auto_scroll_simulation():
    print("Starting Auto-Scroller Engine...")
    
    for i in range(10):
        print(f"Scrolling step {i+1}...")
        time.sleep(1)

    print("Finished scrolling session.")


def record_session(history):
    session = {
        "session_id": len(history) + 1,
        "status": "completed",
        "timestamp": time.time()
    }
    history.append(session)
    return history


def main():
    history = load_history()

    auto_scroll_simulation()

    history = record_session(history)
    save_history(history)

    print("Session saved to history.")


if __name__ == "__main__":
    main()
