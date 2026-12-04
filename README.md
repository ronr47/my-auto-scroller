# My Auto Scroller

Python auto-scroll simulation engine and session history tracker with pluggable browser/terminal adapters, CLI controls, and a 16-byte binary telemetry bridge for [`tropix`](https://github.com/ronr47/tropix).

## Features

- **Policy-Driven Scroll Engine (`src/scroll_policy.py`, `src/main.py`):** Configure step counts, step distance (`step_px`), base intervals, jitter, and distance caps via `ScrollPolicy`, with atomic history persistence (`data/history.json`).
- **Browser & Terminal Adapters (`src/browser_adapter.py`):** Implement `ScrollTarget` or use `BrowserScrollAdapter` with Playwright/Selenium executors and optional `on_start_hook` / `on_end_hook` lifecycle callbacks without requiring browser packages in the core engine.
- **16-Byte `tropix` Telemetry Export (`src/telemetry_exporter.py`):** Pack session histories into little-endian `<IId` (`uint32 u`, `uint32 v`, `float64 w`) `RawEdgeRecord` tuples and write `.bin` / `.raw` files atomically.

## CLI Usage

Run the module from the repository root (`PYTHONPATH=.` or with the package installed):

```bash
python3 -m src.main --steps 5 --step-px 300 --interval 0.25 --export-raw /tmp/scroll_edges.bin
from src.browser_adapter import BrowserScrollAdapter
from src.main import auto_scroll_simulation
from src.scroll_policy import ScrollPolicy

adapter = BrowserScrollAdapter.from_playwright(
    page,
    on_start_hook=lambda: print("Session started"),
    on_end_hook=lambda: print("Session finished"),
)
auto_scroll_simulation(policy=ScrollPolicy(steps=5, step_px=300, interval_s=0.5), target=adapter)
from pathlib import Path
from src.main import load_history
from src.telemetry_exporter import export_sessions_binary, sessions_to_edges

history = load_history()
edges = sessions_to_edges(history)
export_sessions_binary(history, Path("/tmp/scroll_edges.bin"))
pytest -q
pytest -q && \
git add README.md && \
git commit -m "docs(readme): document CLI flags, browser adapter hooks, and tropix export" && \
git push origin main && \
sleep 5 && \
RUN_ID=$(gh run list -R ronr47/my-auto-scroller --branch main -L 1 --json databaseId --jq '.[0].databaseId') && \
echo "Watching run: $RUN_ID" && \
gh run watch "$RUN_ID" -R ronr47/my-auto-scroller
