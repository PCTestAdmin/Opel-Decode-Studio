"""Instrument cluster analysis of recorded data only."""
import re
from collections import defaultdict
from . import canlog, isotp, binary

DIDS = {
    0xF187: "Vehicle manufacturer spare part number",
    0xF188: "Vehicle manufacturer ECU software number",
    0xF189: "Vehicle manufacturer ECU software version",
    0xF18A: "System supplier identifier",
    0xF18C: "ECU serial number",
    0xF190: "Vehicle identification number",
    0xF191: "Vehicle manufacturer ECU hardware number",
    0xF192: "System supplier ECU hardware number",
    0xF193: "System supplier ECU hardware version",
    0xF194: "System supplier ECU software number",
    0xF195: "System supplier ECU software version",
}
VIN = re.compile(r"[A-HJ-NPR-Z0-9]{17}\Z")

def identity(payload):
    """One already captured UDS 0x62 response with a single DID."""
    raw = bytes.fromhex(payload) if isinstance(payload, str) else bytes(payload)
    if not 4 <= len(raw) <= 4095 or raw[0] != 0x62:
        raise ValueError("Expected a complete single-DID 62 xx xx response")
    did = int.from_bytes(raw[1:3], "big")
    body = raw[3:]
    result = {"did": f"{did:04X}", "name": DIDS.get(did, "Unknown DID"),
              "length": len(body), "hex": body.hex(" ").upper(),
              "text": None, "interpretation": "raw"}
    if did == 0xF190:
        text = body.decode("ascii", errors="replace")
        result["text"] = text if VIN.fullmatch(text) else None
        result["interpretation"] = "VIN syntax valid" if result["text"] else "VIN format not validated"
    elif did in DIDS and did != 0xF18A:
        text = body.rstrip(b"\x00\xff")
        if text and all(32 <= x <= 126 for x in text):
            result["text"] = text.decode("ascii")
            result["interpretation"] = "printable ASCII candidate; OEM format unverified"
    return result

def capture_identity(text, response_id, interface=None):
    """Decode selected recorded CAN response ID; no assumed Opel addresses."""
    if not re.fullmatch(r"[0-9A-Fa-f]{3}|[0-9A-Fa-f]{8}", response_id):
        raise ValueError("Specify a three- or eight-digit CAN ID")
    extended = len(response_id) == 8
    arb = int(response_id, 16)
    if arb > (0x1FFFFFFF if extended else 0x7FF):
        raise ValueError("CAN ID out of range")
    frames, errors, count = canlog.parse(text)
    selected = [f for f in frames if f.arbitration_id == arb and
                f.extended == extended and (interface is None or f.interface == interface)]
    transport = isotp.reassemble(selected, response_ids={(arb, extended)})
    records, other = [], 0
    for m in transport["messages"]:
        if m["payload"].startswith("62 "):
            try:
                records.append({**m, **identity(m["payload"])})
            except ValueError as exc:
                records.append({**m, "error": str(exc)})
        else:
            other += 1
    return {"selected_frames": len(selected), "records": records,
            "other_responses": other, "parse_errors": errors,
            "parse_error_count": count, "transport_errors": transport["errors"],
            "note": "The selected CAN ID is user supplied; module identity not inferred."}

def channels(rows):
    """Group decoded DBC values without merging different buses or signals."""
    groups = defaultdict(list)
    for r in rows:
        key = (r["id"], r["message"], r["signal"])
        groups[key].append(r)
    return dict(groups)

def summarize(rows):
    result = []
    for (ident, msg, sig), data in channels(rows).items():
        values = [r["value"] for r in data]
        result.append({"id": ident, "message": msg, "signal": sig,
                       "unit": data[0]["unit"], "samples": len(data),
                       "min": min(values), "max": max(values),
                       "mean": sum(values)/len(values), "last": values[-1]})
    return result

def replay(rows, mapping, position):
    """Select sample by capture line, never extrapolate or send CAN traffic."""
    if position < 1:
        raise ValueError("Position must be a positive capture line")
    grouped = channels(rows)
    out = {}
    for label, key in mapping.items():
        samples = [r for r in grouped.get(tuple(key), []) if r["line"] <= position]
        if samples:
            r = max(samples, key=lambda x: x["line"])
            out[label] = {"value": r["value"], "unit": r["unit"],
                          "source_line": r["line"], "timestamp": r["timestamp"],
                          "signal": r["signal"]}
        else:
            out[label] = None
    return out

def dump_report(data, block_size=256):
    """Fingerprint a provided dump, without inferring proprietary layouts."""
    r = binary.analyze(data, block_size)
    # Whole-file fingerprints and text candidates only. No mileage offsets,
    # security credentials, write operations, or calibration reconstruction.
    r["strings"] = binary.strings(data, min_length=8, limit=200)
    r["note"] = "Generic fingerprint, not verified cluster model or EEPROM layout."
    return r
