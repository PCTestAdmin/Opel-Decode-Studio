"""Offline recognition of a SET/RES menu gesture from documented DBC signals.

No live CAN access, no IPC navigation/coding, no simulated or real control output.
Events refer only to a virtual menu in the recorded trace.
"""
import math
from itertools import groupby

ROLES=("light_off","set_pressed","res_pressed","ignition_on","cruise_active",
       "parking_brake","speed","rpm")
HOLD_S=2.0
FRESH_S=0.5
MAX_ROWS=200000
EPS=1e-8

def channel(row):
    return (row["id"],row["message"],row["signal"])

def analyze(rows,mapping):
    if not isinstance(rows,list) or not 1<=len(rows)<=MAX_ROWS:
        raise ValueError("Invalid decoded signal count")
    if set(mapping)!=set(ROLES):
        raise ValueError("All eight documented signals are required")
    if any(not isinstance(x,(tuple,list)) or len(x)!=3 or any(not isinstance(v,str) for v in x) for x in mapping.values()):
        raise ValueError("Invalid channel mapping")
    inverse={tuple(v):k for k,v in mapping.items()}
    if len(inverse)!=len(ROLES):
        raise ValueError("Each role must use a distinct channel")
    selected=[]
    last=None
    for row in rows:
        role=inverse.get(channel(row))
        if role is None:
            continue
        ts=row["timestamp"]
        value=row["value"]
        if type(ts) not in (int,float) or not math.isfinite(ts) or ts<0 or (last is not None and ts<last):
            raise ValueError("Selected signals require monotonic finite timestamps")
        last=ts
        if type(value) not in (int,float) or not math.isfinite(value):
            raise ValueError("Invalid signal value")
        if role=="speed" and (row.get("unit")!="km/h" or value<0):
            raise ValueError("Speed must be in km/h and nonnegative")
        if role=="rpm" and (row.get("unit") not in ("rpm","1/min") or value<0):
            raise ValueError("Engine speed must be in rpm and nonnegative")
        if role not in ("speed","rpm") and value not in (0,1):
            raise ValueError("Switch signals must be documented as 0/1")
        selected.append((ts,role,value,row["line"]))
    if not selected or set(r[1] for r in selected)!=set(ROLES):
        raise ValueError("All mapped channels must be present in the capture")
    latest={}
    events=[]
    opened=False
    armed=False
    candidate=None
    start=None
    previous=None
    rejected=0
    valid_batches=0
    def close(ts,reason,line):
        nonlocal opened
        if opened:
            events.append({"timestamp":ts,"line":line,"event":"close","reason":reason})
            opened=False
    for ts,group in groupby(selected,key=lambda x:x[0]):
        batch=list(group)
        line=max(r[3] for r in batch)
        # A trace gap invalidates prior held-button evidence, even if a fresh
        # complete frame arrives on the far side of the gap.
        if previous is not None and ts-previous>FRESH_S+EPS:
            close(ts,"trace_gap",line)
            latest.clear()
            armed=False
            candidate=start=None
        previous=ts
        changes={}
        conflicting=False
        for _,role,val,_ in batch:
            if role in changes and changes[role]!=val:
                conflicting=True
            changes[role]=val
        if conflicting:
            close(ts,"conflicting_samples",line)
            latest.clear()
            armed=False
            candidate=start=None
            rejected+=1
            continue
        # Check expiry before replacing old samples, so a newly refreshed
        # signal cannot bridge an unobserved interval.
        if any(ts-old_ts>FRESH_S+EPS for _,old_ts in latest.values()):
            close(ts,"stale_signal",line)
            latest.clear()
            armed=False
            candidate=start=None
        latest.update({k:(v,ts) for k,v in changes.items()})
        if len(latest)!=len(ROLES):
            close(ts,"missing_signal",line)
            armed=False
            candidate=start=None
            rejected+=1
            continue
        s={k:v for k,(v,_) in latest.items()}
        guard=(s["ignition_on"]==1 and s["light_off"]==1 and s["cruise_active"]==0
               and s["parking_brake"]==1 and s["speed"]==0 and s["rpm"]==0)
        if not guard:
            close(ts,"safety_condition_lost",line)
            armed=False
            candidate=start=None
            rejected+=1
            continue
        valid_batches+=1
        if s["set_pressed"] and s["res_pressed"]:
            close(ts,"conflicting_buttons",line)
            armed=False
            candidate=start=None
            rejected+=1
            continue
        if not s["set_pressed"] and not s["res_pressed"]:
            armed=True
            candidate=start=None
            continue
        if not armed:
            continue
        button="set" if s["set_pressed"] else "res"
        if candidate is not None and button!=candidate:
            armed=False
            candidate=start=None
            continue
        if candidate is None:
            candidate=button
            start=ts
        if ts-start+EPS>=HOLD_S:
            if button=="set" and not opened:
                events.append({"timestamp":ts,"line":line,"event":"open","reason":"set_hold"})
                opened=True
            elif button=="res" and opened:
                close(ts,"res_hold",line)
            # One action per press. A new complete release is mandatory.
            armed=False
            candidate=start=None
    return {"schema":"ipc-gesture-analysis-v1","hold_seconds":HOLD_S,
            "freshness_seconds":FRESH_S,"selected_samples":len(selected),
            "valid_batches":valid_batches,"rejected_batches":rejected,
            "events":events,"virtual_menu_at_last_sample":"open" if opened else "closed",
            "mapping":{k:list(v) for k,v in mapping.items()},
            "write_enabled":False,
            "note":"Recorded-signal interpretation only. No physical menu command, validated OEM mapping or real-time safety guarantee."}
