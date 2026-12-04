from pathlib import Path
import pytest

from src.main import auto_scroll_simulation, load_history, record_session, save_history
from src.scroll_policy import ConsoleScrollTarget, ScrollPolicy


class RecordingTarget:
    def __init__(self) -> None:
        self.started = False
        self.ended = False
        self.moves: list[tuple[int, int, int]] = []
        self.summary: tuple[int, int] | None = None

    def on_session_start(self, policy: ScrollPolicy) -> None:
        self.started = True

    def scroll_by(self, delta_y: int, step_index: int, total_distance_px: int) -> None:
        self.moves.append((step_index, delta_y, total_distance_px))

    def on_session_end(self, steps_completed: int, total_distance_px: int) -> None:
        self.ended = True
        self.summary = (steps_completed, total_distance_px)


def test_history_roundtrip_and_policy_target(tmp_path: Path):
    hist_path = tmp_path / "data" / "history.json"
    assert load_history(hist_path) == []

    policy = ScrollPolicy(steps=3, step_px=250, interval_s=0.25, jitter_s=0.05, max_distance_px=600)
    target = RecordingTarget()
    sleeps: list[float] = []
    ticks: list[int] = []

    summary = auto_scroll_simulation(
        policy=policy,
        target=target,
        sleep_fn=sleeps.append,
        step_fn=ticks.append,
        jitter_fn=lambda lo, hi: hi,
    )

    assert summary == {"steps_completed": 3, "total_distance_px": 600}
    assert target.started and target.ended
    assert target.moves == [(1, 250, 250), (2, 250, 500), (3, 100, 600)]
    assert ticks == [1, 2, 3]
    assert sleeps == pytest.approx([0.30, 0.30])

    history = record_session(
        [],
        steps_completed=summary["steps_completed"],
        total_distance_px=summary["total_distance_px"],
        now_fn=lambda: 1700000000.0,
    )
    save_history(history, hist_path)

    loaded = load_history(hist_path)
    assert loaded == [
        {
            "session_id": 1,
            "status": "completed",
            "timestamp": 1700000000.0,
            "steps_completed": 3,
            "total_distance_px": 600,
        }
    ]
    assert isinstance(ConsoleScrollTarget(), RecordingTarget) is False
