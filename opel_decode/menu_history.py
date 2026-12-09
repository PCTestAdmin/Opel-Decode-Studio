"""Immutable-by-convention, hash-checked menu evidence and reversal work orders.

No coding operations. Manual evidence is not an ECU readback or a backup.
Raw values are preserved verbatim, not converted to coding bytes.
"""
import hashlib
import json
from datetime import datetime, timezone
from . import menu_studio, customizer

SCHEMA="udd-menu-snapshot-v1"
LIMIT=1024*1024
STATES=set(menu_studio.STATES)
SOURCES={"manual_observation","documented_readback"}

def digest(payload):
    raw=json.dumps(payload,ensure_ascii=False,sort_keys=True,separators=(",",":"),allow_nan=False).encode("utf-8")
    return hashlib.sha256(raw).hexdigest()

def validate_records(records):
    if not isinstance(records,dict) or not records or len(records)>len(menu_studio.CATALOG):
        raise ValueError("Provide 1 to 21 menu records")
    for feature,r in records.items():
        if feature not in menu_studio.CATALOG or not isinstance(r,dict) or set(r)!={"state","parameter","raw_value"}:
            raise ValueError("Invalid menu record")
        if not isinstance(r["state"],str) or r["state"] not in STATES:
            raise ValueError("Invalid menu state")
        for field in ("parameter","raw_value"):
            v=r[field]
            if v is not None and (not isinstance(v,str) or not v.strip() or len(v)>256 or any(ord(x)<32 for x in v)):
                raise ValueError("Invalid parameter name or raw value")
        if (r["parameter"] is None)!=(r["raw_value"] is None):
            raise ValueError("Parameter and raw value must be supplied together")

def snapshot(records,vehicle_alias,source,identity=None):
    validate_records(records)
    if not isinstance(vehicle_alias,str) or not 1<=len(vehicle_alias.strip())<=64 or any(ord(x)<32 for x in vehicle_alias):
        raise ValueError("Use a short private vehicle alias")
    if not isinstance(source,str) or source not in SOURCES:
        raise ValueError("Invalid evidence source")
    inventory=customizer.inventory(identity) if identity is not None else {}
    p={"schema":SCHEMA,"target":dict(customizer.TARGET),"vehicle_alias":vehicle_alias.strip(),
       "captured_utc":datetime.now(timezone.utc).isoformat(),"source":source,
       "identity":inventory,"identification_sha256":identity.get("sha256") if identity else None,
       "records":json.loads(json.dumps(records))}
    return {**p,"sha256":digest(p)}

def verify(data):
    if not isinstance(data,dict) or data.get("schema")!=SCHEMA or data.get("target")!=customizer.TARGET:
        raise ValueError("Wrong snapshot type or target")
    p={k:v for k,v in data.items() if k!="sha256"}
    if data.get("sha256")!=digest(p):
        raise ValueError("Snapshot integrity mismatch")
    if not isinstance(p.get("source"),str) or p["source"] not in SOURCES:
        raise ValueError("Invalid source")
    alias=p.get("vehicle_alias")
    if not isinstance(alias,str) or not 1<=len(alias.strip())<=64 or any(ord(x)<32 for x in alias):
        raise ValueError("Invalid vehicle alias")
    try:
        dt=datetime.fromisoformat(p["captured_utc"])
        if dt.tzinfo is None:
            raise ValueError("Missing timezone")
    except (KeyError,TypeError,ValueError) as exc:
        raise ValueError("Invalid snapshot timestamp") from exc
    inventory=p.get("identity")
    if not isinstance(inventory,dict) or any(not isinstance(k,str) or not isinstance(v,list)
        or any(not isinstance(x,str) for x in v) for k,v in inventory.items()):
        raise ValueError("Invalid identification inventory")
    validate_records(p.get("records"))
    return p

def loads(raw):
    if not isinstance(raw,bytes) or not 1<=len(raw)<=LIMIT:
        raise ValueError("Snapshot must contain 1 byte to 1 MiB")
    obj=json.loads(raw)
    verify(obj)
    return obj

def compare(before,after,requested=None):
    a,b=verify(before),verify(after)
    if a["vehicle_alias"]!=b["vehicle_alias"]:
        raise ValueError("Vehicle alias mismatch")
    if before["sha256"]==after["sha256"] or datetime.fromisoformat(b["captured_utc"])<=datetime.fromisoformat(a["captured_utc"]):
        raise ValueError("After snapshot must be newer than the original")
    requested={} if requested is None else requested
    if not isinstance(requested,dict) or any(k not in menu_studio.CATALOG or type(v) is not bool for k,v in requested.items()):
        raise ValueError("Invalid requested states")
    keys=("F188","F189","F191")
    ia,ib=a["identity"],b["identity"]
    # Hardware/software differences block reversal recommendations.
    identity_conflict=any(ia.get(k) and ib.get(k) and ia[k]!=ib[k] for k in set(ia)&set(ib))
    identity_match=all(len(ia.get(k,[]))==1 and ia[k]==ib.get(k) for k in keys)
    rows=[]
    reverse=[]
    for feature in menu_studio.CATALOG:
        x=a["records"].get(feature,{"state":"unknown","parameter":None,"raw_value":None})
        y=b["records"].get(feature,{"state":"unknown","parameter":None,"raw_value":None})
        desired=("enabled" if requested[feature] else "disabled") if feature in requested else None
        known=x["state"] in ("enabled","disabled") and y["state"] in ("enabled","disabled")
        same_parameter=bool(x["parameter"] and x["parameter"]==y["parameter"])
        raw_comparable=same_parameter and x["raw_value"] is not None and y["raw_value"] is not None
        raw_changed=raw_comparable and x["raw_value"]!=y["raw_value"]
        state_changed=known and x["state"]!=y["state"]
        change="changed" if state_changed or raw_changed else "unchanged" if known and (raw_comparable or (x["parameter"] is None and y["parameter"] is None)) else "unknown"
        outcome=("not_requested" if desired is None else "unknown" if y["state"] not in ("enabled","disabled") else
                 "observed_as_requested" if y["state"]==desired else "not_as_requested")
        row={"feature":feature,"label":menu_studio.CATALOG[feature][0],
             "before":x["state"],"desired":desired,"after":y["state"],
             "before_parameter":x["parameter"],"after_parameter":y["parameter"],
             "before_raw":x["raw_value"],"after_raw":y["raw_value"],
             "change":change,"raw_comparable":raw_comparable,"outcome":outcome,"unrequested_change":bool(requested) and change=="changed" and desired is None}
        rows.append(row)
        if change=="changed" and known and not identity_conflict:
            reverse.append({"feature":feature,"label":row["label"],"restore_state":x["state"],
                            "parameter":x["parameter"] if raw_comparable else None,
                            "original_raw_value":x["raw_value"] if raw_comparable else None,
                            "basis":"recorded original; manual review required",
                            "automatic":False})
    p={"schema":"udd-menu-comparison-v1","vehicle_alias":a["vehicle_alias"],
       "before_sha256":before["sha256"],"after_sha256":after["sha256"],
       "before_utc":a["captured_utc"],"after_utc":b["captured_utc"],
       "before_source":a["source"],"after_source":b["source"],
       "identity_match":identity_match,"identity_conflict":identity_conflict,
       "rows":rows,"reversal_work_order":reverse,"write_enabled":False,
       "note":"Not an ECU backup or coding file. Source claims and vehicle identity require independent verification. Never restore unknown or incompatible values."}
    return {**p,"sha256":digest(p)}
