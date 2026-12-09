"""Classical CAN log parser and user-supplied DBC signal decoder."""
from dataclasses import dataclass
from collections import Counter
import math
import re

MAX_LOG = 4 * 1024 * 1024
MAX_FRAMES = 100000
PATTERN = re.compile(r"^(?:\((\d+(?:\.\d+)?)\)\s+)?(?:([A-Za-z][\w.-]*)\s+)?([0-9A-Fa-f]{3}|[0-9A-Fa-f]{8})#([0-9A-Fa-f]{0,16})$")

@dataclass(frozen=True)
class Frame:
    line: int
    timestamp: float | None
    interface: str
    arbitration_id: int
    extended: bool
    data: bytes

def parse(text: str):
    if len(text) > MAX_LOG:
        raise ValueError("Log limit: 4 million characters")
    frames, errors = [], []
    total_errors = 0
    for line, raw in enumerate(text.splitlines(), 1):
        s = raw.strip()
        if not s or s.startswith(("//", ";")):
            continue
        try:
            m = PATTERN.fullmatch(s)
            if not m:
                raise ValueError("Unsupported candump line")
            ts, iface, ident, payload = m.groups()
            extended = len(ident) == 8
            arb = int(ident, 16)
            if arb > (0x1FFFFFFF if extended else 0x7FF):
                raise ValueError("CAN ID out of range")
            stamp = float(ts) if ts else None
            if stamp is not None and not math.isfinite(stamp):
                raise ValueError("Non-finite timestamp")
            frame = Frame(line, stamp, iface or "", arb, extended, bytes.fromhex(payload))
        except ValueError as exc:
            total_errors += 1
            if len(errors) < 200:
                errors.append({"line": line, "error": str(exc)})
            continue
        frames.append(frame)
        if len(frames) > MAX_FRAMES:
            raise ValueError("Frame limit: 100000")
    return frames, errors, total_errors

def key(frame):
    return f"{frame.interface or '-'}:{frame.arbitration_id:0{8 if frame.extended else 3}X}"

def statistics(frames):
    count = Counter(key(f) for f in frames)
    times = [f.timestamp for f in frames if f.timestamp is not None]
    duration = max(times)-min(times) if len(times) > 1 else None
    return {"frames": len(frames), "unique_ids": len(count),
            "duration_s": duration, "frames_by_id": dict(count.most_common()),
            "capture_rate_hz": len(times)/duration if duration else None}

def load_dbc(text):
    import cantools
    if len(text) > 2 * 1024 * 1024:
        raise ValueError("DBC limit: 2 million characters")
    return cantools.database.load_string(text, database_format="dbc", strict=True)

def decode(frames, database, max_signals=200000):
    """Match both ID and addressing width; preserve interface and units."""
    if not 1 <= max_signals <= 200000:
        raise ValueError("Invalid signal limit")
    messages = {(m.frame_id, m.is_extended_frame): m for m in database.messages}
    rows, errors, unknown, decoded = [], [], 0, 0
    total_errors = 0
    for f in frames:
        message = messages.get((f.arbitration_id, f.extended))
        if message is None:
            unknown += 1
            continue
        try:
            if len(f.data) != message.length:
                raise ValueError(f"Expected {message.length} bytes")
            values = message.decode(f.data, decode_choices=False, scaling=True)
            units = {s.name: s.unit for s in message.signals}
            batch = []
            for name, value in values.items():
                if isinstance(value, float) and not math.isfinite(value):
                    raise ValueError("Non-finite decoded signal")
                batch.append({"line": f.line, "timestamp": f.timestamp,
                             "id": key(f), "message": message.name, "signal": name,
                             "value": value, "unit": units.get(name)})
        except Exception as exc:
            total_errors += 1
            if len(errors) < 200:
                errors.append({"line": f.line, "error": str(exc)})
            continue
        if len(rows)+len(batch) > max_signals:
            raise ValueError("Decoded signal limit exceeded; shorten log")
        rows.extend(batch)
        decoded += 1
    return {"decoded_frames": decoded, "unknown_frames": unknown,
            "error_count": total_errors, "errors": errors, "signals": rows}
