from pathlib import Path

from src.main import load_history, run_cli
from src.telemetry_exporter import unpack_edge_records


def test_cli_flags_and_raw_export(tmp_path: Path):
    hist_path = tmp_path / "history.json"
    raw_path = tmp_path / "edges.bin"

    run_cli([
        "--steps", "2",
        "--step-px", "250",
        "--interval", "0",
        "--history-file", str(hist_path),
        "--export-raw", str(raw_path),
    ])

    history = load_history(hist_path)
    assert len(history) == 1
    assert history[0]["steps_completed"] == 2
    assert history[0]["total_distance_px"] == 500

    assert raw_path.exists()
    edges = unpack_edge_records(raw_path.read_bytes())
    assert len(edges) == 1
    assert edges[0][0] == 0
    assert edges[0][1] == 500
