"""Insignia A UDD customization preparation and verified read-only acquisition."""
import hashlib
import json
import re
import socket
import time
from datetime import datetime, timezone
from .cluster import identity, DIDS

TARGET = {"model": "Opel Insignia A", "year": 2017, "cluster": "UDD 4.2",
          "engine": "2.0 CDTI 170 PS"}
FEATURES = {
    "oil_temperature": "Öltemperatur",
    "oil_pressure": "Öldruck",
    "boost": "Ladedruck",
    "battery_voltage": "Batteriespannung",
    "transmission_temperature": "Getriebeöltemperatur",
    "performance": "Performance-Menü",
    "eco": "ECO-Menü",
    "lap_timer": "Rundentimer",
    "g_force": "G-Kraft-Anzeige",
}
# Standard identification DIDs only. No configuration writes, security access,
# session changes, resets, or guessed manufacturer-specific identifiers.
READ_DIDS = (0xF187, 0xF188, 0xF189, 0xF191, 0xF192, 0xF193, 0xF194, 0xF195)
HEX = re.compile(r"[0-9A-Fa-f]+")

def can_id(value):
    if not isinstance(value, str) or not re.fullmatch(r"[0-9A-Fa-f]{3}|[0-9A-Fa-f]{8}", value):
        raise ValueError("CAN-ID must have 3 or 8 hex digits")
    n = int(value, 16)
    if len(value) == 3:
        if n > 0x7FF or n == 0x7DF:
            raise ValueError("Use a documented physical, not functional, CAN ID")
        return n
    if n > 0x1FFFFFFF or (n & 0x1FFF0000) == 0x18DB0000:
        raise ValueError("Use a documented physical extended CAN ID")
    return n | 0x80000000

def open_transport(interface, rx, tx, timeout=1.5):
    if not re.fullmatch(r"[A-Za-z0-9_.-]{1,15}", interface):
        raise ValueError("Invalid SocketCAN interface name")
    a,b = can_id(rx),can_id(tx)
    if a == b or (a ^ b) & 0x80000000:
        raise ValueError("Distinct CAN IDs with matching addressing format required")
    if not hasattr(socket,"AF_CAN") or not hasattr(socket,"CAN_ISOTP"):
        raise RuntimeError("Linux SocketCAN/ISO-TP is required")
    s=socket.socket(socket.AF_CAN,socket.SOCK_DGRAM,socket.CAN_ISOTP)
    try:
        s.settimeout(timeout)
        s.bind((interface,a,b))  # Python ISO-TP tuple: interface, rx_id, tx_id
        return s
    except Exception:
        s.close()
        raise

def acquire(transport, dids=READ_DIDS):
    """Send only single-DID ReadDataByIdentifier requests via an explicit transport."""
    dids=tuple(dids)
    if not dids or len(dids)>len(READ_DIDS) or len(set(dids))!=len(dids) or any(d not in READ_DIDS for d in dids):
        raise ValueError("Only allowlisted identification DIDs are permitted")
    results=[]
    for did in dids:
        request=b"\x22"+did.to_bytes(2,"big")
        try:
            if transport.send(request)!=len(request):
                raise OSError("Incomplete request")
            raw=transport.recv(4096)
        except (OSError, TimeoutError) as exc:
            results.append({"did":f"{did:04X}","status":"transport_error","detail":str(exc)})
            break  # do not continue on a potentially disconnected link
        if raw[:2]==b"\x7f\x22" and len(raw)==3:
            results.append({"did":f"{did:04X}","status":"negative_response","nrc":f"{raw[2]:02X}"})
            if raw[2] in (0x21,0x78):
                break  # no retry/session manipulation
        elif raw[:3]==b"\x62"+request[1:]:
            try:
                results.append({**identity(raw),"status":"ok"})
            except ValueError as exc:
                results.append({"did":f"{did:04X}","status":"malformed","detail":str(exc)})
                break
        else:
            results.append({"did":f"{did:04X}","status":"unexpected_response"})
            break
        time.sleep(0.08)
    return results

def _canonical(data):
    return json.dumps(data,ensure_ascii=False,sort_keys=True,separators=(",",":"),allow_nan=False).encode("utf-8")

def snapshot(records, source):
    if not isinstance(records,list) or len(records)>64:
        raise ValueError("Invalid identification records")
    if not isinstance(source,str) or not 1<=len(source)<=128:
        raise ValueError("Invalid snapshot source")
    payload={"schema":"ipc-identification-v1","target":dict(TARGET),
             "captured_utc":datetime.now(timezone.utc).isoformat(),"source":source,
             "records":records,"note":"Identification only; not a restorable configuration backup."}
    return {**payload,"sha256":hashlib.sha256(_canonical(payload)).hexdigest()}

def verify_snapshot(data):
    if not isinstance(data,dict) or data.get("schema")!="ipc-identification-v1" or data.get("target")!=TARGET:
        raise ValueError("Wrong snapshot schema or target")
    p={k:v for k,v in data.items() if k!="sha256"}
    if hashlib.sha256(_canonical(p)).hexdigest()!=data.get("sha256"):
        raise ValueError("Snapshot integrity mismatch")
    records=p.get("records")
    if not isinstance(records,list) or len(records)>64 or any(not isinstance(x,dict) for x in records):
        raise ValueError("Invalid snapshot records")
    return p

def import_payloads(text):
    if len(text)>65536:
        raise ValueError("Input too long")
    records=[]
    for line in text.splitlines():
        if line.strip():
            r=identity(line.strip())
            if int(r["did"],16) not in READ_DIDS:
                raise ValueError("Only non-sensitive hardware/software identification is imported")
            records.append({**r,"status":"ok"})
    if not records or len(records)>64:
        raise ValueError("Provide 1 to 64 recorded identification responses")
    return snapshot(records,"imported UDS responses")

def inventory(data):
    p=verify_snapshot(data)
    fields={}
    for r in p["records"]:
        did=r.get("did")
        if isinstance(did,str) and did in {f"{x:04X}" for x in READ_DIDS} and r.get("status")=="ok":
            val=r.get("hex")
            if isinstance(val,str):
                # Multiple conflicting responses do not establish a reliable match.
                fields.setdefault(did,set()).add(val)
    return {k:sorted(v) for k,v in fields.items()}

def prepare(data, requested):
    if not isinstance(requested,dict) or any(k not in FEATURES or type(v) is not bool for k,v in requested.items()):
        raise ValueError("Only recognized display preferences are accepted")
    fields=inventory(data)
    complete=all(len(fields.get(k,[]))==1 for k in ("F188","F189","F191"))
    return {"schema":"ipc-customization-request-v1","target":dict(TARGET),
            "identification_sha256":data["sha256"],"identity":fields,
            "requested":[{"id":k,"label":FEATURES[k],"desired":v,"support":"unverified"}
                         for k,v in requested.items()],
            "identity_complete":complete,"write_enabled":False,
            "blocking_reasons":(["Missing or conflicting hardware/software identification"] if not complete else [])
              +["No verified UDD firmware-specific configuration definition",
                "No full configuration readback and recovery procedure",
                "No verified adapter/vehicle write path"],
            "note":"Request document only. Not a coding file; no ECU bytes generated."}
