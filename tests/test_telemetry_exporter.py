from pathlib import Path

from src.telemetry_exporter import (
    EDGE_RECORD_BYTES,
    export_sessions_binary,
    pack_edge_records,
    sessions_to_edges,
    unpack_edge_records,
)


def test_16byte_record_packing_and_binary_export(tmp_path: Path):
    assert EDGE_RECORD_BYTES == 16

    sessions = [
        {"session_id": 1, "status": "completed", "timestamp": 100.0, "total_distance_px": 800},
        {"session_id": 2, "status": "completed", "timestamp": 104.5, "total_distance_px": 1600},
    ]

    edges = sessions_to_edges(sessions)
    assert edges == [
        (0, 800, 100.0),
        (1, 1600, 4.5),
    ]

    raw = pack_edge_records(edges)
    assert len(raw) == 2 * 16
    assert unpack_edge_records(raw) == edges

    out_file = tmp_path / "telemetry" / "sessions.raw"
    written = export_sessions_binary(sessions, out_file)
    assert out_file.exists()
    assert out_file.read_bytes() == written
    assert unpack_edge_records(out_file.read_bytes()) == edges
