from pathlib import Path
from src.main import auto_scroll_simulation, load_history, record_session, save_history


def test_history_roundtrip_and_simulation(tmp_path: Path):
hist_path = tmp_path / "data" / "history.json"
assert load_history(hist_path) == []

ticks: list[int] = []
sleeps: list[float] = []
done = auto_scroll_simulation(
    steps=3,
    interval_s=0.25,
    sleep_fn=sleeps.append,
    step_fn=ticks.append,
)
assert done == 3
assert ticks == [1, 2, 3]
assert sleeps == [0.25, 0.25, 0.25]

history = record_session([], steps_completed=done, now_fn=lambda: 1700000000.0)
save_history(history, hist_path)

loaded = load_history(hist_path)
assert loaded == [
    {
        "session_id": 1,
        "status": "completed",
        "timestamp": 1700000000.0,
        "steps_completed": 3,
    }
]
