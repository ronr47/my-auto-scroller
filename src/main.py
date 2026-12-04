import argparse
import json
import os
import random
import tempfile
import time
from pathlib import Path
from typing import Any, Callable, Dict, List, Optional, Sequence

from src.scroll_policy import ConsoleScrollTarget, ScrollPolicy, ScrollTarget
from src.telemetry_exporter import export_sessions_binary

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
    policy: Optional[ScrollPolicy] = None,
    target: Optional[ScrollTarget] = None,
    sleep_fn: Callable[[float], None] = time.sleep,
    step_fn: Optional[Callable[[int], None]] = None,
    jitter_fn: Optional[Callable[[float, float], float]] = None,
) -> Dict[str, int]:
    active_policy = policy or ScrollPolicy(steps=steps, interval_s=interval_s)
    active_target = target or ConsoleScrollTarget()
    jitter_callback = jitter_fn or random.uniform

    active_target.on_session_start(active_policy)
    executed = 0
    total_distance_px = 0

    for idx in range(active_policy.steps):
        if active_policy.max_distance_px is not None:
            remaining_px = active_policy.max_distance_px - total_distance_px
            if remaining_px <= 0:
                break
            delta_y = min(active_policy.step_px, remaining_px)
        else:
            delta_y = active_policy.step_px

        total_distance_px += delta_y
        step_num = idx + 1
        active_target.scroll_by(delta_y, step_num, total_distance_px)
        if step_fn is not None:
            step_fn(step_num)

        executed += 1
        if idx + 1 < active_policy.steps:
            delay = active_policy.interval_s
            if active_policy.jitter_s > 0:
                delay = max(0.0, delay + jitter_callback(-active_policy.jitter_s, active_policy.jitter_s))
            if delay > 0:
                sleep_fn(delay)

    active_target.on_session_end(executed, total_distance_px)
    return {"steps_completed": executed, "total_distance_px": total_distance_px}


def record_session(
    history: List[Dict[str, Any]],
    steps_completed: Optional[int] = None,
    total_distance_px: Optional[int] = None,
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
    if total_distance_px is not None:
        session["total_distance_px"] = total_distance_px
    history.append(session)
    return history


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(description="Auto-scroller simulation engine and session history tracker")
    parser.add_argument("--steps", type=int, default=10, help="Number of scroll steps to execute (default: 10)")
    parser.add_argument("--step-px", type=int, default=400, help="Vertical pixels per scroll step (default: 400)")
    parser.add_argument("--interval", type=float, default=1.0, help="Base delay in seconds between steps (default: 1.0)")
    parser.add_argument("--export-raw", type=Path, default=None, help="Optional output path for 16B RawEdgeRecord binary dump")
    parser.add_argument("--history-file", type=Path, default=DATA_FILE, help="Path to session history JSON file")
    return parser


def run_cli(argv: Optional[Sequence[str]] = None) -> None:
    parser = build_parser()
    args = parser.parse_args(list(argv) if argv is not None else None)
    policy = ScrollPolicy(steps=args.steps, step_px=args.step_px, interval_s=args.interval)
    main(path=args.history_file, policy=policy, export_raw_path=args.export_raw)


def main(
    path: Path = DATA_FILE,
    policy: Optional[ScrollPolicy] = None,
    target: Optional[ScrollTarget] = None,
    export_raw_path: Optional[Path] = None,
) -> None:
    active_policy = policy or ScrollPolicy()
    history = load_history(path)
    summary = auto_scroll_simulation(policy=active_policy, target=target)
    history = record_session(
        history,
        steps_completed=summary["steps_completed"],
        total_distance_px=summary["total_distance_px"],
    )
    save_history(history, path)
    if export_raw_path is not None:
        export_sessions_binary(history, export_raw_path)
    print("Session saved to history.")


if __name__ == "__main__":
    run_cli()
