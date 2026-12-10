"""Read the documented configuration blocks on an explicitly selected IPC endpoint.

This is an experimental acquisition path, not a coding engine. No bus discovery,
session switching, security access, reset, programming or arbitrary commands.
"""
import hashlib
import time
from datetime import datetime, timezone
from . import customizer as c, ipc_research as r, multibrand as v

IDENTITY=(0xF188,0xF189,0xF191)
CONFIG=(0x00A1,0x00A3,0x00A5)
SEQUENCE=IDENTITY+CONFIG+CONFIG+IDENTITY
SCHEMA="ipc-live-baseline-v1"

def _receive(transport,did):
    req=b"\x22"+did.to_bytes(2,"big")
    if transport.send(req)!=3:
        raise OSError("Incomplete read request")
    data=transport.recv(4096)
    if not isinstance(data,bytes) or not 4<=len(data)<=4095 or data[:3]!=b"\x62"+req[1:]:
        raise ValueError(f"Unexpected or negative response for {did:04X}; acquisition stopped")
    return data[3:]

def acquire(transport,alias,endpoint):
    """Two reads of each config block, bracketed by matching identity reads.
    Caller must independently document support for every requested DID and endpoint.
    No successful baseline returned on any mismatch or missing response.
    """
    r._text(alias)
    if not isinstance(endpoint,dict) or set(endpoint)!={"interface","rx","tx"}:
        raise ValueError("Invalid endpoint description")
    a,b=c.can_id(endpoint["rx"]),c.can_id(endpoint["tx"])
    if a==b or (a^b)&0x80000000:
        raise ValueError("Distinct documented physical CAN IDs required")
    r._text(endpoint["interface"])
    first={}
    for did in SEQUENCE:
        data=_receive(transport,did)
        if did in first and first[did]!=data:
            raise ValueError(f"Repeated read differs for {did:04X}; baseline rejected")
        first[did]=data
        time.sleep(.1)
    body={"schema":SCHEMA,"target":dict(c.TARGET),"alias":alias,
          "endpoint":dict(endpoint),"captured_utc":datetime.now(timezone.utc).isoformat(),
          "identity":{f"{d:04X}":first[d].hex().upper() for d in IDENTITY},
          "blocks":{f"{d:04X}":{"hex":first[d].hex().upper(),"length":len(first[d]),
                     "sha256":hashlib.sha256(first[d]).hexdigest()} for d in CONFIG},
          "repeated_reads_match":True,"physical_identity_verified":False,
          "firmware_layout_verified":False,"write_enabled":False,
          "note":"Two matching reads are not a full ECU backup, proof of firmware support or verified recovery."}
    return {**body,"sha256":v.digest(body)}

def verify(data):
    keys={"schema","target","alias","endpoint","captured_utc","identity","blocks",
          "repeated_reads_match","physical_identity_verified","firmware_layout_verified","write_enabled","note","sha256"}
    if not isinstance(data,dict) or set(data)!=keys or data["schema"]!=SCHEMA or data["target"]!=c.TARGET:
        raise ValueError("Invalid live baseline schema")
    if v.digest({k:x for k,x in data.items() if k!="sha256"})!=data["sha256"]:
        raise ValueError("Live baseline integrity mismatch")
    if data["repeated_reads_match"] is not True or any(data[k] is not False for k in ("physical_identity_verified","firmware_layout_verified","write_enabled")):
        raise ValueError("Invalid evidence flags")
    r._text(data["alias"])
    if datetime.fromisoformat(data["captured_utc"]).tzinfo is None:
        raise ValueError("Missing timezone")
    ep=data["endpoint"]
    if not isinstance(ep,dict) or set(ep)!={"interface","rx","tx"}:
        raise ValueError("Invalid endpoint")
    r._text(ep["interface"])
    a,b=c.can_id(ep["rx"]),c.can_id(ep["tx"])
    if a==b or (a^b)&0x80000000:
        raise ValueError("Invalid endpoint IDs")
    if set(data["identity"])!={f"{d:04X}" for d in IDENTITY} or set(data["blocks"])!=set(r.DIDS):
        raise ValueError("Incomplete identity or block inventory")
    for x in data["identity"].values():
        _hex(x)
    for x in data["blocks"].values():
        if not isinstance(x,dict) or set(x)!={"hex","length","sha256"}:
            raise ValueError("Invalid block")
        raw=_hex(x["hex"])
        if type(x["length"]) is not int or len(raw)!=x["length"] or hashlib.sha256(raw).hexdigest()!=x["sha256"]:
            raise ValueError("Block integrity mismatch")
    return data

def _hex(value):
    if not isinstance(value,str) or not 2<=len(value)<=8184:
        raise ValueError("Invalid data length")
    raw=bytes.fromhex(value)
    if raw.hex().upper()!=value:
        raise ValueError("Invalid canonical data")
    return raw

def compare(before,after):
    a,b=verify(before),verify(after)
    if any(a[k]!=b[k] for k in ("target","alias","endpoint","identity")):
        raise ValueError("Baseline identity or endpoint mismatch")
    if datetime.fromisoformat(b["captured_utc"])<=datetime.fromisoformat(a["captured_utc"]):
        raise ValueError("After baseline must be newer")
    return {"schema":"ipc-live-baseline-diff-v1","before_sha256":a["sha256"],"after_sha256":b["sha256"],
            "rows":r._diff(*({k:bytes.fromhex(x["hex"]) for k,x in d["blocks"].items()} for d in (a,b))),
            "write_enabled":False,"note":"Observed block differences only. Not a verified restoration procedure."}
