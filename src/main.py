import json
import os
import tempfile
import time
from pathlib import Path
from typing import Any, Callable, Dict, List, Optional

DATA_FILE = Path(__file__).parent.parent / "data" / "history.json"


def load_history(path: Path = DATA_FILE) -> List[Dict[str, Any]]:
if not path.exists():
    return []
with open(path, "r", encoding="utf-8") as f:
    data = json.load(f)
return data if isinstance(data, list) else []


def save_history(history: List[Dict[str, Any]], path: Path = DATA_FILE) -> None:
path.parent.mkdir(parents=True, exist_ok=True)
fd, tmp_name = tempfile.mkstemp(dir=str(path.parent), prefix=".history_", suffix=".tmp")
try:
    with os.fdopen(fd, "w", encoding="utf-8") as f:
        json.dump(history, f, indent=2)
        f.flush()
        os.fsync(f.fileno())
    os.replace(tmp_name, path)
except Exception:
    if os.path.exists(tmp_name):
        os.unlink(tmp_name)
    raise


def auto_scroll_simulation(
steps: int = 10,
interval_s: float = 1.0,
sleep_fn: Callable[[float], None] = time.sleep,
step_fn: Optional[Callable[[int], None]] = None,
) -> int:
print("Starting Auto-Scroller Engine...")
executed = 0
for i in range(max(0, steps)):
    print(f"Scrolling step {i + 1}...")
    if step_fn is not None:
        step_fn(i + 1)
    if interval_s > 0:
        sleep_fn(interval_s)
    executed += 1
print("Finished scrolling session.")
return executed


def record_session(
history: List[Dict[str, Any]],
steps_completed: Optional[int] = None,
status: str = "completed",
now_fn: Callable[[], float] = time.time,
) -> List[Dict[str, Any]]:
session: Dict[str, Any] = {
    "session_id": len(history) + 1,
    "status": status,
    "timestamp": now_fn(),
}
if steps_completed is not None:
    session["steps_completed"] = steps_completed
history.append(session)
return history


def main(path: Path = DATA_FILE, steps: int = 10, interval_s: float = 1.0) -> None:
history = load_history(path)
completed = auto_scroll_simulation(steps=steps, interval_s=interval_s)
history = record_session(history, steps_completed=completed)
save_history(history, path)
print("Session saved to history.")


if __name__ == "__main__":
main()
