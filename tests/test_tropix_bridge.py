import pytest

tropix = pytest.importorskip("tropix", reason="tropix is not installed in the active Python environment")

from src.telemetry_exporter import sessions_to_edges, solve_session_graph


def test_solve_session_graph_with_tropix():
    sessions = [
        {"session_id": 1, "status": "completed", "timestamp": 10.0, "total_distance_px": 2},
        {"session_id": 2, "status": "completed", "timestamp": 12.5, "total_distance_px": 3},
        {"session_id": 3, "status": "completed", "timestamp": 14.0, "total_distance_px": 4},
    ]

    expected_edges = sessions_to_edges(sessions)
    result = solve_session_graph(sessions, source_vertex=0, max_v=16, max_e=32)

    assert result["edges"] == expected_edges
    assert result["iterations"] >= 1
    assert isinstance(result["distances"], list)
    assert len(result["distances"]) >= 5
    assert result["distances"][0] == 0.0
    assert isinstance(tropix.ZeroCopyArena, type)
