"""Offline ISO-TP reassembly for classical CAN normal addressing."""
from .canlog import key

def reassemble(frames, timeout_s=2.0, response_ids=None):
    pending, messages, errors = {}, [], []
    def error(f, msg):
        if len(errors) < 200:
            errors.append({"line": f.line, "id": key(f), "error": msg})
    def emit(f, data):
        messages.append({"line": f.line, "timestamp": f.timestamp,
                         "id": key(f), "payload": data.hex(" ").upper()})
    for f in frames:
        accepted = ((f.arbitration_id, f.extended) in response_ids if response_ids is not None else
                    ((not f.extended and 0x7E8 <= f.arbitration_id <= 0x7EF) or
                     (f.extended and f.arbitration_id & 0x1FFFFF00 == 0x18DAF100)))
        if not accepted:
            continue
        k, d = key(f), f.data
        if not d:
            error(f, "Empty frame"); continue
        old = pending.get(k)
        if old and f.timestamp is not None and old[4] is not None:
            delta = f.timestamp - old[4]
            if delta < 0 or delta > timeout_s:
                error(f, "ISO-TP timestamp gap"); pending.pop(k)
        typ = d[0] >> 4
        if typ == 0:
            if pending.pop(k, None):
                error(f, "Interrupted transfer")
            n = d[0] & 15
            if not 1 <= n <= len(d)-1:
                error(f, "Invalid single frame length"); continue
            emit(f, d[1:n+1])
        elif typ == 1:
            if pending.pop(k, None):
                error(f, "Interrupted transfer")
            if len(d) != 8:
                error(f, "Invalid first frame length"); continue
            n = ((d[0] & 15) << 8) | d[1]
            if n <= 7:
                error(f, "Unsupported length"); continue
            pending[k] = (f, n, bytearray(d[2:]), 1, f.timestamp)
        elif typ == 2:
            p = pending.pop(k, None)
            if p is None:
                error(f, "Unexpected consecutive frame"); continue
            origin, n, buf, seq, _ = p
            if (d[0] & 15) != seq or len(d) < 2 or (n-len(buf)>7 and len(d)!=8):
                error(f, "Sequence/length mismatch"); continue
            buf.extend(d[1:])
            if len(buf) >= n:
                emit(origin, bytes(buf[:n]))
            else:
                pending[k] = (origin, n, buf, (seq+1)&15, f.timestamp)
        elif typ != 3:
            error(f, "Unsupported frame type")
    for f, *_ in pending.values():
        error(f, "Incomplete transfer at end")
    return {"messages": messages, "errors": errors}
