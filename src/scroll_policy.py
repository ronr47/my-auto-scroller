from dataclasses import dataclass
from typing import Protocol, runtime_checkable


@dataclass(frozen=True)
class ScrollPolicy:
    """Pacing and boundary policy for a scroll session."""

    steps: int = 10
    step_px: int = 400
    interval_s: float = 1.0
    jitter_s: float = 0.0
    max_distance_px: int | None = None

    def __post_init__(self) -> None:
        if self.steps < 0:
            raise ValueError("steps must be non-negative")
        if self.step_px < 0:
            raise ValueError("step_px must be non-negative")
        if self.interval_s < 0:
            raise ValueError("interval_s must be non-negative")
        if self.jitter_s < 0:
            raise ValueError("jitter_s must be non-negative")
        if self.max_distance_px is not None and self.max_distance_px < 0:
            raise ValueError("max_distance_px must be non-negative")


@runtime_checkable
class ScrollTarget(Protocol):
    """Target interface implemented by browser (Playwright/Selenium), TUI, or test adapters."""

    def on_session_start(self, policy: ScrollPolicy) -> None:
        ...

    def scroll_by(self, delta_y: int, step_index: int, total_distance_px: int) -> None:
        ...

    def on_session_end(self, steps_completed: int, total_distance_px: int) -> None:
        ...


class ConsoleScrollTarget:
    """Default stdout target adapter for terminal dry-runs and local sessions."""

    def __init__(self) -> None:
        self.events: list[tuple[int, int, int]] = []

    def on_session_start(self, policy: ScrollPolicy) -> None:
        print(f"Starting Auto-Scroller Engine (steps={policy.steps}, step_px={policy.step_px})...")

    def scroll_by(self, delta_y: int, step_index: int, total_distance_px: int) -> None:
        print(f"Scrolling step {step_index} (delta_y={delta_y}, total_px={total_distance_px})...")
        self.events.append((step_index, delta_y, total_distance_px))

    def on_session_end(self, steps_completed: int, total_distance_px: int) -> None:
        print(f"Finished scrolling session ({steps_completed} steps, {total_distance_px} px).")
