import math
import os
import struct
import tempfile
from pathlib import Path
from typing import Any, Dict, Iterable, List, Sequence, Tuple

# Wire format matching tropix RawEdgeRecord: (u: uint32, v: uint32, w: float64) = 16 bytes
EDGE_RECORD_STRUCT = struct.Struct("<IId")
EDGE_RECORD_BYTES = EDGE_RECORD_STRUCT.size
UINT32_MAX = 0xFFFFFFFF

ScrollEdge = Tuple[int, int, float]


def _clamp_u32(value: int) -> int:
    if value < 0:
        return 0
    if value > UINT32_MAX:
        return UINT32_MAX
    return int(value)


def session_to_edge_record(
    session: Dict[str, Any],
    fallback_index: int = 0,
    prev_timestamp: float | None = None,
) -> ScrollEdge:
    """Convert a session record into a (u: u32, v: u32, w: f64) tuple.

    Mapping:
      - u: session_id (0-based if >= 1, else fallback_index) clamped to u32
      - v: total_distance_px (clamped to u32; falls back to steps_completed)
      - w: non-negative dwell/interval weight in seconds (delta from prev_timestamp if available)
    """
    raw_id = session.get("session_id", fallback_index + 1)
    try:
        sid = int(raw_id)
    except (TypeError, ValueError):
        sid = fallback_index + 1
    u = _clamp_u32(max(0, sid - 1))

    raw_dist = session.get("total_distance_px")
    if raw_dist is None:
        raw_dist = session.get("steps_completed", 0)
    try:
        dist_val = int(round(float(raw_dist)))
    except (TypeError, ValueError):
        dist_val = 0
    v = _clamp_u32(dist_val)

    raw_ts = session.get("timestamp", 0.0)
    try:
        ts_val = float(raw_ts)
    except (TypeError, ValueError):
        ts_val = 0.0
    if not math.isfinite(ts_val):
        ts_val = 0.0

    if prev_timestamp is not None and math.isfinite(prev_timestamp):
        w = max(0.0, ts_val - prev_timestamp)
    else:
        w = max(0.0, ts_val)

    return (u, v, float(w))


def sessions_to_edges(sessions: Iterable[Dict[str, Any]]) -> List[ScrollEdge]:
    """Convert an iterable of session dicts into a list of (u: u32, v: u32, w: f64) records."""
    edges: List[ScrollEdge] = []
    prev_ts: float | None = None

    for idx, session in enumerate(sessions):
        if not isinstance(session, dict):
            continue
        edge = session_to_edge_record(session, fallback_index=idx, prev_timestamp=prev_ts)
        edges.append(edge)

        raw_ts = session.get("timestamp")
        try:
            ts_val = float(raw_ts)
            if math.isfinite(ts_val):
                prev_ts = ts_val
        except (TypeError, ValueError):
            pass

    return edges


def pack_edge_records(edges: Sequence[ScrollEdge]) -> bytes:
    """Pack (u: u32, v: u32, w: f64) tuples into contiguous 16-byte little-endian records."""
    buf = bytearray(len(edges) * EDGE_RECORD_BYTES)
    offset = 0
    for u, v, w in edges:
        EDGE_RECORD_STRUCT.pack_into(
            buf,
            offset,
            _clamp_u32(u),
            _clamp_u32(v),
            float(w),
        )
        offset += EDGE_RECORD_BYTES
    return bytes(buf)


def unpack_edge_records(raw_bytes: bytes | bytearray | memoryview) -> List[ScrollEdge]:
    """Unpack 16-byte little-endian (u: u32, v: u32, w: f64) wire records."""
    mv = memoryview(raw_bytes)
    if mv.nbytes % EDGE_RECORD_BYTES != 0:
        raise ValueError(f"Buffer length {mv.nbytes} is not a multiple of {EDGE_RECORD_BYTES} bytes")
    return [
        (int(u), int(v), float(w))
        for u, v, w in EDGE_RECORD_STRUCT.iter_unpack(mv)
    ]


def export_sessions_binary(sessions: Iterable[Dict[str, Any]], out_path: Path) -> bytes:
    """Atomically write packed 16-byte tropix wire records to out_path and return raw bytes."""
    edges = sessions_to_edges(sessions)
    payload = pack_edge_records(edges)

    out_path.parent.mkdir(parents=True, exist_ok=True)
    fd, tmp_name = tempfile.mkstemp(dir=str(out_path.parent), prefix=".tropix_edges_", suffix=".bin.tmp")
    try:
        with os.fdopen(fd, "wb") as f:
            f.write(payload)
            f.flush()
            os.fsync(f.fileno())
        os.replace(tmp_name, out_path)
    except Exception:
        if os.path.exists(tmp_name):
            os.unlink(tmp_name)
        raise

    return payload


def solve_session_graph(
    sessions: Iterable[Dict[str, Any]],
    source_vertex: int = 0,
    max_v: int = 1024,
    max_e: int = 4096,
) -> Dict[str, Any]:
    """Optional bridge into `tropix` if installed in the active Python environment."""
    try:
        import tropix  # type: ignore[import-not-found]
    except ImportError as exc:
        raise RuntimeError("tropix package is not installed in the active Python environment") from exc

    edges = sessions_to_edges(sessions)
    vertex_count = max([source_vertex + 1] + [u + 1 for u, _, _ in edges] + [v + 1 for _, v, _ in edges])
    if vertex_count > max_v or len(edges) > max_e:
        raise ValueError(f"Graph size (v={vertex_count}, e={len(edges)}) exceeds arena bounds ({max_v}, {max_e})")

    arena = tropix.ZeroCopyArena(max_v=max_v, max_e=max_e)
    arena.ingest_edges(edges, vertex_count=vertex_count)
    iters = arena.solve(source_vertex)
    return {
        "iterations": iters,
        "distances": list(arena.dist_view),
        "edges": edges,
    }
