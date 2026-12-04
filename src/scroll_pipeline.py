import argparse
import json
import math
import tempfile
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any, Callable, Dict, List, Optional, Sequence, Tuple

from src.main import (
    DATA_FILE,
    auto_scroll_simulation,
    load_history,
    record_session,
    save_history,
)
from src.scroll_policy import ConsoleScrollTarget, ScrollPolicy, ScrollTarget
from src.telemetry_exporter import (
    ScrollEdge,
    export_sessions_binary,
    sessions_to_edges,
    solve_session_graph,
    unpack_edge_records,
)


@dataclass
class QuietScrollTarget(ScrollTarget):
    events: List[Tuple[int, int, int]] = field(default_factory=list)
    completed_summary: Optional[Tuple[int, int]] = None

    def on_session_start(self, policy: ScrollPolicy) -> None:
        return None

    def scroll_by(self, delta_y: int, step_index: int, total_distance_px: int) -> None:
        self.events.append((step_index, delta_y, total_distance_px))

    def on_session_end(self, steps_completed: int, total_distance_px: int) -> None:
        self.completed_summary = (steps_completed, total_distance_px)


@dataclass(frozen=True)
class PipelineResult:
    summary: Dict[str, int]
    session: Dict[str, Any]
    edges: List[ScrollEdge]
    raw_bytes: bytes
    graph_solution: Optional[Dict[str, Any]]


def run_scroll_and_export_pipeline(
    history_path: Path = DATA_FILE,
    raw_out_path: Optional[Path] = None,
    policy: Optional[ScrollPolicy] = None,
    target: Optional[ScrollTarget] = None,
    sleep_fn: Callable[[float], None] = lambda _: None,
    step_fn: Optional[Callable[[int], None]] = None,
    jitter_fn: Optional[Callable[[float, float], float]] = None,
    now_fn: Optional[Callable[[], float]] = None,
    solve_with_tropix: bool = False,
    source_vertex: int = 0,
    max_v: int = 1024,
    max_e: int = 4096,
) -> PipelineResult:
    active_policy = policy or ScrollPolicy()
    active_target = target or ConsoleScrollTarget()

    history = load_history(history_path)
    summary = auto_scroll_simulation(
        policy=active_policy,
        target=active_target,
        sleep_fn=sleep_fn,
        step_fn=step_fn,
        jitter_fn=jitter_fn,
    )

    if now_fn is not None:
        history = record_session(
            history,
            steps_completed=summary["steps_completed"],
            total_distance_px=summary["total_distance_px"],
            now_fn=now_fn,
        )
    else:
        history = record_session(
            history,
            steps_completed=summary["steps_completed"],
            total_distance_px=summary["total_distance_px"],
        )

    save_history(history, history_path)
    edges = sessions_to_edges(history)

    raw_bytes = b""
    if raw_out_path is not None:
        raw_bytes = export_sessions_binary(history, raw_out_path)

    graph_solution: Optional[Dict[str, Any]] = None
    if solve_with_tropix:
        graph_solution = solve_session_graph(
            history,
            source_vertex=source_vertex,
            max_v=max_v,
            max_e=max_e,
        )

    return PipelineResult(
        summary=summary,
        session=history[-1],
        edges=edges,
        raw_bytes=raw_bytes,
        graph_solution=graph_solution,
    )


def inspect_exported_telemetry(raw_path: Path) -> List[Dict[str, Any]]:
    raw = raw_path.read_bytes()
    edges = unpack_edge_records(raw)
    records: List[Dict[str, Any]] = []
    for idx, (u, v, w) in enumerate(edges):
        records.append({
            "index": idx,
            "u": u,
            "v": v,
            "w": w if math.isfinite(w) else None,
        })
    return records


def format_pipeline_json(result: PipelineResult, raw_path: Optional[Path] = None) -> str:
    payload: Dict[str, Any] = {
        "summary": result.summary,
        "session": result.session,
        "edge_count": len(result.edges),
        "edges": [{"u": u, "v": v, "w": w} for u, v, w in result.edges],
        "raw_bytes": len(result.raw_bytes),
        "raw_path": str(raw_path) if raw_path is not None else None,
        "graph_solution": result.graph_solution,
    }
    return json.dumps(payload, indent=2)


def main(argv: Optional[Sequence[str]] = None) -> int:
    parser = argparse.ArgumentParser(
        prog="scroll_pipeline",
        description="Execute a scroll policy, persist history, export 16B tropix raw edges, and optionally solve.",
    )
    parser.add_argument("--steps", type=int, default=5, help="Scroll steps to execute (default: 5)")
    parser.add_argument("--step-px", type=int, default=300, help="Pixels per scroll step (default: 300)")
    parser.add_argument("--interval", type=float, default=0.0, help="Interval seconds between steps (default: 0.0)")
    parser.add_argument("--max-distance", type=int, default=None, help="Optional maximum scroll distance in px")
    parser.add_argument(
        "--history-file",
        type=Path,
        default=DATA_FILE,
        help=f"Path to session history JSON file (default: {DATA_FILE})",
    )
    parser.add_argument("--export-raw", type=Path, default=None, help="Optional output path for 16B binary records")
    parser.add_argument("--solve-tropix", action="store_true", help="Solve session graph via tropix ZeroCopyArena")
    parser.add_argument("--source", type=int, default=0, help="Source vertex for tropix solver (default: 0)")
    parser.add_argument("--max-v", type=int, default=1024, help="Max arena vertices (default: 1024)")
    parser.add_argument("--max-e", type=int, default=4096, help="Max arena edges (default: 4096)")
    parser.add_argument("--dry-run", action="store_true", help="Print planned policy and exit without writing files")
    parser.add_argument("--json", action="store_true", help="Emit JSON output")
    parser.add_argument("--selftest", action="store_true", help="Run built-in pipeline self-test and exit 0")

    args = parser.parse_args(list(argv) if argv is not None else None)

    if args.selftest:
        with tempfile.TemporaryDirectory() as tmp:
            tpath = Path(tmp)
            res = run_scroll_and_export_pipeline(
                history_path=tpath / "history.json",
                raw_out_path=tpath / "edges.bin",
                policy=ScrollPolicy(steps=2, step_px=200, interval_s=0.0),
                target=QuietScrollTarget(),
                now_fn=lambda: 1700000000.0,
            )
            assert res.summary == {"steps_completed": 2, "total_distance_px": 400}
            assert len(res.raw_bytes) == 16
            assert unpack_edge_records((tpath / "edges.bin").read_bytes()) == [(0, 400, 1700000000.0)]
        print("SELFTEST_OK")
        return 0

    try:
        policy = ScrollPolicy(
            steps=args.steps,
            step_px=args.step_px,
            interval_s=args.interval,
            max_distance_px=args.max_distance,
        )
    except ValueError as exc:
        print(f"error [src/scroll_pipeline.py]: invalid policy: {exc}")
        return 2

    if args.dry_run:
        plan = {
            "dry_run": True,
            "policy": {
                "steps": policy.steps,
                "step_px": policy.step_px,
                "interval_s": policy.interval_s,
                "max_distance_px": policy.max_distance_px,
            },
            "history_file": str(args.history_file),
            "export_raw": str(args.export_raw) if args.export_raw else None,
            "solve_tropix": bool(args.solve_tropix),
        }
        print(json.dumps(plan, indent=2) if args.json else f"DRY_RUN: {plan}")
        return 0

    selected_target: ScrollTarget = QuietScrollTarget() if args.json else ConsoleScrollTarget()

    try:
        result = run_scroll_and_export_pipeline(
            history_path=args.history_file,
            raw_out_path=args.export_raw,
            policy=policy,
            target=selected_target,
            solve_with_tropix=args.solve_tropix,
            source_vertex=args.source,
            max_v=args.max_v,
            max_e=args.max_e,
        )
    except (RuntimeError, ValueError, OSError) as exc:
        print(f"error [src/scroll_pipeline.py]: {exc}")
        return 1

    if args.json:
        print(format_pipeline_json(result, raw_path=args.export_raw))
    else:
        print(
            f"Pipeline completed: steps={result.summary['steps_completed']} "
            f"distance_px={result.summary['total_distance_px']} edges={len(result.edges)}"
        )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
