import math
import os
import struct
import tempfile
from pathlib import Path
from typing import Any, Dict, Iterable, List, Sequence, Tuple

WIRE_EDGE_FORMAT = struct.Struct("<IId")
WIRE_EDGE_SIZE = WIRE_EDGE_FORMAT.size
UINT32_CEILING = 0xFFFFFFFF

SessionEdge = Tuple[int, int, float]


def clamp_unsigned_32(raw_number: int) -> int:
    if raw_number < 0:
        return 0
    if raw_number > UINT32_CEILING:
        return UINT32_CEILING
    return int(raw_number)


def project_session_to_edge(
    session_entry: Dict[str, Any],
    sequence_index: int = 0,
    previous_timestamp: float | None = None,
) -> SessionEdge:
    raw_identifier = session_entry.get("session_id", sequence_index + 1)
    try:
        parsed_identifier = int(raw_identifier)
    except (TypeError, ValueError):
        parsed_identifier = sequence_index + 1
    origin_vertex = clamp_unsigned_32(max(0, parsed_identifier - 1))

    raw_distance = session_entry.get("total_distance_px")
    if raw_distance is None:
        raw_distance = session_entry.get("steps_completed", 0)
    try:
        rounded_distance = int(round(float(raw_distance)))
    except (TypeError, ValueError):
        rounded_distance = 0
    distance_pixels = clamp_unsigned_32(rounded_distance)

    raw_stamp = session_entry.get("timestamp", 0.0)
    try:
        numeric_stamp = float(raw_stamp)
    except (TypeError, ValueError):
        numeric_stamp = 0.0
    if not math.isfinite(numeric_stamp):
        numeric_stamp = 0.0

    if previous_timestamp is not None and math.isfinite(previous_timestamp):
        interval_seconds = max(0.0, numeric_stamp - previous_timestamp)
    else:
        interval_seconds = max(0.0, numeric_stamp)

    return (origin_vertex, distance_pixels, float(interval_seconds))


def collect_session_edges(session_records: Iterable[Dict[str, Any]]) -> List[SessionEdge]:
    projected_edges: List[SessionEdge] = []
    last_valid_timestamp: float | None = None

    for index, entry in enumerate(session_records):
        if not isinstance(entry, dict):
            continue
        edge = project_session_to_edge(
            entry,
            sequence_index=index,
            previous_timestamp=last_valid_timestamp,
        )
        projected_edges.append(edge)

        raw_stamp = entry.get("timestamp")
        try:
            numeric_stamp = float(raw_stamp)
            if math.isfinite(numeric_stamp):
                last_valid_timestamp = numeric_stamp
        except (TypeError, ValueError):
            pass

    return projected_edges


def pack_session_edges(edges: Sequence[SessionEdge]) -> bytes:
    staging_buffer = bytearray(len(edges) * WIRE_EDGE_SIZE)
    byte_offset = 0
    for origin_vertex, distance_pixels, interval_seconds in edges:
        WIRE_EDGE_FORMAT.pack_into(
            staging_buffer,
            byte_offset,
            clamp_unsigned_32(origin_vertex),
            clamp_unsigned_32(distance_pixels),
            float(interval_seconds),
        )
        byte_offset += WIRE_EDGE_SIZE
    return bytes(staging_buffer)


def unpack_session_edges(encoded_bytes: bytes | bytearray | memoryview) -> List[SessionEdge]:
    view = memoryview(encoded_bytes)
    if view.nbytes % WIRE_EDGE_SIZE != 0:
        raise ValueError(
            f"Encoded telemetry size {view.nbytes} is not a multiple of {WIRE_EDGE_SIZE} bytes"
        )
    return [
        (int(u), int(v), float(w))
        for u, v, w in WIRE_EDGE_FORMAT.iter_unpack(view)
    ]


def write_edges_atomically(session_records: Iterable[Dict[str, Any]], output_file: Path) -> bytes:
    edges = collect_session_edges(session_records)
    encoded = pack_session_edges(edges)

    output_file.parent.mkdir(parents=True, exist_ok=True)
    temp_fd, temp_path = tempfile.mkstemp(
        dir=str(output_file.parent),
        prefix=".scroll_edges_",
        suffix=".bin.tmp",
    )
    try:
        with os.fdopen(temp_fd, "wb") as handle:
            handle.write(encoded)
            handle.flush()
            os.fsync(handle.fileno())
        os.replace(temp_path, output_file)
    except Exception:
        if os.path.exists(temp_path):
            os.unlink(temp_path)
        raise

    return encoded


# Compatibility aliases for existing callers and tests
EDGE_RECORD_STRUCT = WIRE_EDGE_FORMAT
EDGE_RECORD_BYTES = WIRE_EDGE_SIZE
UINT32_MAX = UINT32_CEILING
ScrollEdge = SessionEdge
session_to_edge_record = project_session_to_edge
sessions_to_edges = collect_session_edges
pack_edge_records = pack_session_edges
unpack_edge_records = unpack_session_edges
export_sessions_binary = write_edges_atomically


def solve_session_graph(
    sessions: Iterable[Dict[str, Any]],
    source_vertex: int = 0,
    max_v: int = 1024,
    max_e: int = 4096,
) -> Dict[str, Any]:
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
