"""Generic response decoding. No OEM guessing or vehicle writes."""
from .canlog import parse
from .isotp import reassemble

PIDS = {
    0x04: ("Engine load", "%", 1, lambda a: a[0]*100/255),
    0x05: ("Coolant temperature", "°C", 1, lambda a: a[0]-40),
    0x0B: ("Manifold pressure", "kPa", 1, lambda a: a[0]),
    0x0C: ("Engine RPM", "rpm", 2, lambda a: int.from_bytes(a,"big")/4),
    0x0D: ("Speed", "km/h", 1, lambda a: a[0]),
    0x0F: ("Intake air temperature", "°C", 1, lambda a: a[0]-40),
    0x10: ("Mass air flow", "g/s", 2, lambda a: int.from_bytes(a,"big")/100),
    0x11: ("Throttle", "%", 1, lambda a: a[0]*100/255),
    0x2F: ("Fuel level", "%", 1, lambda a: a[0]*100/255),
    0x42: ("Control module voltage", "V", 2, lambda a: int.from_bytes(a,"big")/1000),
    0x5C: ("Engine oil temperature", "°C", 1, lambda a: a[0]-40)
}
STATUS = ["test_failed","failed_this_cycle","pending","confirmed",
          "not_completed_since_clear","failed_since_clear",
          "not_completed_this_cycle","warning_requested"]

def dtc(a,b):
    return f'{"PCBU"[a>>6]}{(a>>4)&3}{a&15:X}{b:02X}'

def decode(payload):
    a = bytes.fromhex(payload) if isinstance(payload,str) else payload
    if not a:
        raise ValueError("Empty payload")
    mode = a[0]
    if mode == 0x41 and len(a) >= 2 and a[1] in PIDS:
        name, unit, length, fn = PIDS[a[1]]
        if len(a) != length+2:
            raise ValueError("PID length mismatch")
        return {"type":"signal","pid":f"{a[1]:02X}","name":name,
                "value":fn(a[2:]),"unit":unit}
    if mode in (0x43,0x47,0x4A):
        if len(a)<2 or len(a)!=2+2*a[1]:
            raise ValueError("DTC count mismatch (CAN format)")
        return {"type":"dtc","mode":f"{mode:02X}",
                "codes":[dtc(a[i],a[i+1]) for i in range(2,len(a),2)
                         if a[i] or a[i+1]]}
    if mode == 0x59 and a[1:2]==b"\x02":
        if len(a)<3 or (len(a)-3)%4:
            raise ValueError("Malformed UDS DTC record")
        return {"type":"uds_dtc","availability":f"{a[2]:02X}",
                "records":[{"raw_dtc":a[i:i+3].hex().upper(),
                            "status":f"{a[i+3]:02X}",
                            "flags":[name for j,name in enumerate(STATUS)
                                     if a[i+3] & a[2] & (1<<j)]}
                           for i in range(3,len(a),4)]}
    if mode==0x7F and len(a)==3:
        return {"type":"negative_response","service":f"{a[1]:02X}","nrc":f"{a[2]:02X}"}
    return {"type":"raw","hex":a.hex(" ").upper()}

def analyze_log(text):
    frames, errors, total = parse(text)
    result = reassemble(frames)
    out = []
    for m in result["messages"]:
        try:
            out.append({**m, **decode(m["payload"])})
        except ValueError as exc:
            out.append({**m,"type":"error","error":str(exc)})
    return {"parse_errors":errors,"parse_error_count":total,
            "transport_errors":result["errors"],"responses":out}
