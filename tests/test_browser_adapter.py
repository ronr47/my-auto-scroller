from pathlib import Path

from src.browser_adapter import BrowserScrollAdapter
from src.main import auto_scroll_simulation, load_history, record_session, save_history
from src.scroll_policy import ScrollPolicy, ScrollTarget


class FakePlaywrightPage:
    def __init__(self) -> None:
        self.calls: list[tuple[str, list[int]]] = []

    def evaluate(self, script: str, arg: list[int]) -> None:
        self.calls.append((script, arg))


class FakeSeleniumDriver:
    def __init__(self) -> None:
        self.scripts: list[tuple[str, tuple[int, ...]]] = []

    def execute_script(self, script: str, *args: int) -> None:
        self.scripts.append((script, args))


def test_playwright_and_selenium_adapters_with_hooks(tmp_path: Path):
    hooks_fired: list[str] = []
    pw_page = FakePlaywrightPage()
    pw_adapter = BrowserScrollAdapter.from_playwright(
        pw_page,
        on_start_hook=lambda: hooks_fired.append("pw_start"),
        on_end_hook=lambda: hooks_fired.append("pw_end"),
    )
    assert isinstance(pw_adapter, ScrollTarget)

    policy = ScrollPolicy(steps=2, step_px=300, interval_s=0.0)
    summary = auto_scroll_simulation(policy=policy, target=pw_adapter, sleep_fn=lambda _: None)

    assert summary == {"steps_completed": 2, "total_distance_px": 600}
    assert pw_adapter.recorded_deltas == [(1, 300, 300), (2, 300, 600)]
    assert [arg for _, arg in pw_page.calls] == [[0, 300], [0, 300]]
    assert hooks_fired == ["pw_start", "pw_end"]

    se_driver = FakeSeleniumDriver()
    se_adapter = BrowserScrollAdapter.from_selenium(se_driver)
    auto_scroll_simulation(policy=ScrollPolicy(steps=1, step_px=500, interval_s=0.0), target=se_adapter)
    assert se_driver.scripts[0][1] == (0, 500)

    hist_path = tmp_path / "history.json"
    history = record_session([], steps_completed=2, total_distance_px=600, now_fn=lambda: 1700000100.0)
    save_history(history, hist_path)
    assert load_history(hist_path)[0]["total_distance_px"] == 600
