"""Offset-based binary forensics, not a calibration editor."""
from collections import Counter
import hashlib
import math
import re
import zlib

LIMIT = 32 * 1024 * 1024

def validate(data: bytes):
    if not 0 < len(data) <= LIMIT:
        raise ValueError("Binary must contain 1 byte to 32 MiB")

def entropy(data: bytes) -> float:
    if not data:
        return 0.0
    return -sum((n / len(data)) * math.log2(n / len(data))
                for n in Counter(data).values())

def analyze(data: bytes, block_size: int = 4096) -> dict:
    validate(data)
    if not 256 <= block_size <= 1024 * 1024:
        raise ValueError("Block size must be 256 to 1048576")
    counts = Counter(data)
    return {
        "size": len(data), "sha256": hashlib.sha256(data).hexdigest(),
        "crc32": f"{zlib.crc32(data):08X}", "entropy": entropy(data),
        "zero_percent": counts[0] / len(data) * 100,
        "ff_percent": counts[255] / len(data) * 100,
        "histogram": [counts[i] for i in range(256)],
        "blocks": [{"offset": i, "size": len(data[i:i+block_size]),
                    "entropy": entropy(data[i:i+block_size])}
                   for i in range(0, len(data), block_size)]
    }

def compare(a: bytes, b: bytes, max_regions: int = 10000) -> dict:
    validate(a); validate(b)
    if not 1 <= max_regions <= 100000:
        raise ValueError("Invalid region limit")
    regions, count, changed, start = [], 0, 0, None
    size = max(len(a), len(b))
    def close(end):
        nonlocal count, start
        if start is not None:
            count += 1
            if len(regions) < max_regions:
                regions.append({"start": start, "end_exclusive": end,
                                "length": end-start})
            start = None
    for i in range(size):
        different = i >= len(a) or i >= len(b) or a[i] != b[i]
        if different:
            changed += 1
            if start is None:
                start = i
        else:
            close(i)
    close(size)
    return {"size_a": len(a), "size_b": len(b), "changed_bytes": changed,
            "changed_percent": changed / size * 100, "region_count": count,
            "regions": regions, "truncated": count > len(regions)}

def strings(data: bytes, min_length: int = 6, limit: int = 500) -> list:
    validate(data)
    if not 4 <= min_length <= 128 or not 1 <= limit <= 5000:
        raise ValueError("Invalid string scan settings")
    rx = re.compile(rb"[\x20-\x7e]{" + str(min_length).encode() + rb",}")
    result = []
    for m in rx.finditer(data):
        result.append({"offset": m.start(), "length": m.end()-m.start(),
                       "text": m.group()[:512].decode("ascii")})
        if len(result) >= limit:
            break
    return result

def hexdump(data: bytes, offset: int = 0, length: int = 256) -> str:
    validate(data)
    if not 0 <= offset < len(data) or not 1 <= length <= 4096:
        raise ValueError("Invalid hex view range")
    lines = []
    for i in range(offset, min(len(data), offset+length), 16):
        d = data[i:min(i+16, offset+length)]
        ascii_part = "".join(chr(x) if 32 <= x <= 126 else "." for x in d)
        lines.append(f"{i:08X}  {d.hex(' ').upper():47}  {ascii_part}")
    return "\n".join(lines)
