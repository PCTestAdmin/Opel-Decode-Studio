"""Bounded OBD measurement and IPC evidence comparisons; no programming."""
import asyncio
import math
import time
from datetime import datetime, timezone
from . import diagnostics, customizer, vgate_ble

PIDS = dict(diagnostics.PIDS)
PIDS.update({
    0x33: ("Barometric pressure", "kPa", 1, lambda a:a[0]),
    0x46: ("Ambient temperature", "°C", 1, lambda a:a[0]-40),
    0x5E: ("Engine fuel rate", "l/h", 2, lambda a:int.from_bytes(a,"big")/20),
})
BLOCKS = (0,32,64)
MAX_SAMPLES = 20

def supported_block(payload, base):
    if base not in BLOCKS or len(payload)!=6 or payload[:2]!=bytes((0x41,base)):
        raise ValueError("Unexpected supported-PID bitmap")
    bits=int.from_bytes(payload[2:],"big")
    return {base+i for i in range(1,33) if bits & (1<<(32-i))}

def measurement(payload,pid):
    if pid not in PIDS:
        raise ValueError("PID is not allowlisted")
    name,unit,length,convert=PIDS[pid]
    if len(payload)!=2+length or payload[:2]!=bytes((0x41,pid)):
        raise ValueError("Measurement response mismatch")
    value=convert(payload[2:])
    if not math.isfinite(value):
        raise ValueError("Invalid measurement")
    return {"pid":f"{pid:02X}","name":name,"value":value,"unit":unit}

def feature_evidence(supported,observed):
    """Engine-side evidence is never proof a DIC page is supported."""
    pids=set(supported)
    seen={r["pid"] for r in observed}
    out=[]
    mapping={"oil_temperature":(0x5C,), "battery_voltage":(0x42,),
             "boost":(0x0B,0x33)}
    for feature,label in customizer.FEATURES.items():
        required=mapping.get(feature,())
        if not required:
            status="No generic PID mapping established"
        elif not all(p in pids for p in required):
            status="Not advertised in queried ECU bitmap"
        elif all(f"{p:02X}" in seen for p in required):
            status="Related engine signals observed"
        else:
            status="Related engine signals advertised only"
        out.append({"feature":feature,"label":label,"engine_evidence":status,
                    "pids":[f"{p:02X}" for p in required],"ipc_page_support":"unknown"})
    return out

async def collect(session, pids, samples=5):
    """Standard physical engine OBD endpoint only, after explicit user approval."""
    pids=tuple(pids)
    if not 1<=len(pids)<=5 or len(set(pids))!=len(pids) or any(p not in PIDS for p in pids):
        raise ValueError("Choose 1–5 unique allowlisted PIDs")
    if type(samples) is not int or not 1<=samples<=MAX_SAMPLES:
        raise ValueError("Sample count must be 1–20")
    for cmd in ("ATD","ATE0","ATL0","ATS1","ATH1","ATD0","ATCAF1","ATCFC1",
                "ATTP6","ATSH7E0","ATCRA7E8"):
        await session._ok(cmd)
    started=time.monotonic()
    report={"schema":"obd-workshop-v1","created_utc":datetime.now(timezone.utc).isoformat(),
            "endpoint":"standard physical engine 7E0/7E8, CAN 500 kbit/s",
            "supported":[],"samples":[],"issues":[],"completed_rounds":0,
            "requested_pids":[f"{p:02X}" for p in pids],"requested_rounds":samples}
    supported=set()
    async def request(pid):
        cmd=f"01{pid:02X}"
        raw=await session._command(cmd,timeout=3)
        return vgate_ble.decode_response(raw,cmd,"7E8")
    try:
        for base in BLOCKS:
            if base and base not in supported:
                break
            payload=await request(base)
            if payload is None:
                report["issues"].append(f"No data for bitmap {base:02X}")
                break
            supported.update(supported_block(payload,base))
        active=[p for p in pids if p in supported]
        if not active:
            report["issues"].append("None of the selected PIDs advertised")
        else:
            for n in range(samples):
                if time.monotonic()-started>=35:
                    report["issues"].append("Recording time budget reached")
                    break
                for pid in active:
                    if time.monotonic()-started>=35:
                        raise TimeoutError("Recording time budget reached")
                    t=time.monotonic()-started
                    payload=await request(pid)
                    if payload is None:
                        raise ValueError(f"No data for advertised PID {pid:02X}")
                    report["samples"].append({"round":n+1,"seconds":round(t,3),**measurement(payload,pid)})
                    await asyncio.sleep(.15)
                report["completed_rounds"]+=1
                await asyncio.sleep(.25)
    except (OSError,ValueError,TimeoutError) as exc:
        report["issues"].append(str(exc))
    report["supported"]=[f"{p:02X}" for p in sorted(supported)]
    report["duration_s"]=round(time.monotonic()-started,3)
    report["feature_evidence"]=feature_evidence(supported,report["samples"])
    return report

def compare_identity(a,b):
    """Compare readback identities; not configuration data or a compatibility guarantee."""
    ia,ib=customizer.inventory(a),customizer.inventory(b)
    rows=[]
    for did in sorted(set(ia)|set(ib)):
        x,y=ia.get(did,[]),ib.get(did,[])
        status=("missing" if not x or not y else "ambiguous" if len(x)!=1 or len(y)!=1
                else "equal" if x==y else "different")
        rows.append({"did":did,"a":x,"b":y,"status":status})
    checks={r["did"]:r["status"] for r in rows}
    return {"schema":"ipc-identity-comparison-v1","a_sha256":a["sha256"],"b_sha256":b["sha256"],
            "records":rows,"key_identity_equal":all(checks.get(d)=="equal" for d in ("F188","F189","F191")),
            "configuration_equal":None,"write_enabled":False,
            "note":"Identity matches do not establish configuration equality or coding compatibility."}
