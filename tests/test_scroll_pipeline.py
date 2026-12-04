import json
from pathlib import Path

from src.scroll_pipeline import inspect_exported_telemetry, main, run_scroll_and_export_pipeline
from src.scroll_policy import ScrollPolicy


def test_pipeline_end_to_end_and_cli_json(tmp_path: Path, capsys):
    hist_path = tmp_path / "history.json"
    raw_path = tmp_path / "edges.bin"

    res = run_scroll_and_export_pipeline(
        history_path=hist_path,
        raw_out_path=raw_path,
        policy=ScrollPolicy(steps=3, step_px=150, interval_s=0.0, max_distance_px=400),
        now_fn=lambda: 1700000500.0,
    )
    assert res.summary == {"steps_completed": 3, "total_distance_px": 400}
    assert res.edges == [(0, 400, 1700000500.0)]
    assert len(res.raw_bytes) == 16

    inspected = inspect_exported_telemetry(raw_path)
    assert inspected == [{"index": 0, "u": 0, "v": 400, "w": 1700000500.0}]
    _ = capsys.readouterr()

    rc = main([
        "--steps", "1",
        "--step-px", "100",
        "--interval", "0",
        "--history-file", str(hist_path),
        "--export-raw", str(raw_path),
        "--json",
    ])
    assert rc == 0
    out = capsys.readouterr().out
    parsed = json.loads(out)
    assert parsed["edge_count"] == 2
    assert parsed["raw_bytes"] == 32
