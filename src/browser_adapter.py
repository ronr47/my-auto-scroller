from dataclasses import dataclass
from typing import Any, Callable, Optional

from src.scroll_policy import ScrollPolicy, ScrollTarget

ScrollExecutor = Callable[[int, int, int], None]
SessionHook = Callable[[], None]


def playwright_page_executor(page: Any) -> ScrollExecutor:
    """Adapt a Playwright Page-like object (exposing evaluate(expr, arg)) into a scroll executor."""

    def _scroll(delta_y: int, _step_index: int, _total_distance_px: int) -> None:
        evaluate = getattr(page, "evaluate", None)
        if not callable(evaluate):
            raise TypeError("Playwright target must provide a callable evaluate(script, arg) method")
        evaluate("([dx, dy]) => window.scrollBy(dx, dy)", [0, delta_y])

    return _scroll


def selenium_driver_executor(driver: Any) -> ScrollExecutor:
    """Adapt a Selenium WebDriver-like object (exposing execute_script(script, *args)) into a scroll executor."""

    def _scroll(delta_y: int, _step_index: int, _total_distance_px: int) -> None:
        execute_script = getattr(driver, "execute_script", None)
        if not callable(execute_script):
            raise TypeError("Selenium target must provide a callable execute_script(script, *args) method")
        execute_script("window.scrollBy(arguments[0], arguments[1]);", 0, delta_y)

    return _scroll


@dataclass
class BrowserScrollAdapter(ScrollTarget):
    """ScrollTarget adapter for browser automation engines with optional lifecycle hooks."""

    scroll_fn: Optional[ScrollExecutor] = None
    on_start_hook: Optional[SessionHook] = None
    on_end_hook: Optional[SessionHook] = None
    recorded_deltas: list[tuple[int, int, int]] = None  # type: ignore[assignment]

    def __post_init__(self) -> None:
        if self.recorded_deltas is None:
            self.recorded_deltas = []

    @classmethod
    def from_playwright(
        cls,
        page: Any,
        on_start_hook: Optional[SessionHook] = None,
        on_end_hook: Optional[SessionHook] = None,
    ) -> "BrowserScrollAdapter":
        return cls(
            scroll_fn=playwright_page_executor(page),
            on_start_hook=on_start_hook,
            on_end_hook=on_end_hook,
        )

    @classmethod
    def from_selenium(
        cls,
        driver: Any,
        on_start_hook: Optional[SessionHook] = None,
        on_end_hook: Optional[SessionHook] = None,
    ) -> "BrowserScrollAdapter":
        return cls(
            scroll_fn=selenium_driver_executor(driver),
            on_start_hook=on_start_hook,
            on_end_hook=on_end_hook,
        )

    def on_session_start(self, policy: ScrollPolicy) -> None:
        if self.on_start_hook is not None:
            self.on_start_hook()

    def scroll_by(self, delta_y: int, step_index: int, total_distance_px: int) -> None:
        self.recorded_deltas.append((step_index, delta_y, total_distance_px))
        if self.scroll_fn is not None:
            self.scroll_fn(delta_y, step_index, total_distance_px)

    def on_session_end(self, steps_completed: int, total_distance_px: int) -> None:
        if self.on_end_hook is not None:
            self.on_end_hook()
