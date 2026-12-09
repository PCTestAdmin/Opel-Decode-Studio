"""Offline CAN flight recorder analysis. No capture, transmit, or vehicle control."""
import math
from collections import defaultdict, Counter
from statistics import median, mean
from . import canlog, cluster

MAX_EVENTS=500
MAX_CHANNELS=10000

def timing(frames):
    """Per interface/ID timing; no bus utilization or fault inference."""
    if not frames:
        raise ValueError("No CAN frames")
    groups=defaultdict(list)
    for f in frames:
        groups[canlog.key(f)].append(f)
    if len(groups)>MAX_CHANNELS:
        raise ValueError("Too many distinct CAN channels")
    rows=[]
    for key,items in sorted(groups.items()):
        ts=[f.timestamp for f in items]
        complete=all(t is not None and math.isfinite(t) for t in ts)
        ordered=complete and all(b>=a for a,b in zip(ts,ts[1:]))
        gaps=[b-a for a,b in zip(ts,ts[1:])] if ordered else []
        duration=ts[-1]-ts[0] if ordered and len(ts)>1 else None
        typical=median(gaps) if gaps else None
        lengths=Counter(len(f.data) for f in items)
        rows.append({"channel":key,"frames":len(items),"payload_lengths":dict(sorted(lengths.items())),
                     "timing_valid":bool(ordered and len(ts)>1),
                     "rate_hz":(len(ts)-1)/duration if duration and duration>0 else None,
                     "median_interval_ms":typical*1000 if typical is not None else None,
                     "max_interval_ms":max(gaps)*1000 if gaps else None,
                     "long_intervals":sum(g>3*typical for g in gaps) if typical and typical>0 else None})
    return rows

def compare_sessions(a,b):
    """Compare descriptive statistics, never claim a fault or matched test conditions."""
    def index(rows):
        if len(rows)>MAX_CHANNELS:
            raise ValueError("Too many channels")
        return {r["channel"]:r for r in rows}
    x,y=index(a),index(b)
    rows=[]
    for key in sorted(set(x)|set(y)):
        old,new=x.get(key),y.get(key)
        ar=old["rate_hz"] if old else None
        br=new["rate_hz"] if new else None
        rows.append({"channel":key,"status":"shared" if old and new else "only_a" if old else "only_b",
                     "frames_a":old["frames"] if old else 0,"frames_b":new["frames"] if new else 0,
                     "rate_a_hz":ar,"rate_b_hz":br,
                     "rate_delta_hz":br-ar if ar is not None and br is not None else None,
                     "payload_lengths_changed":old["payload_lengths"].keys()!=new["payload_lengths"].keys() if old and new else None})
    return rows

def signal_series(rows,key):
    """Use one explicitly selected DBC channel, retaining provenance."""
    data=cluster.channels(rows).get(tuple(key),[])
    if not data:
        raise ValueError("Selected signal missing")
    if len({r.get("unit") for r in data})!=1:
        raise ValueError("Signal unit changed")
    ts=[r["timestamp"] for r in data]
    if any(type(t) not in (int,float) or not math.isfinite(t) for t in ts) or any(b<a for a,b in zip(ts,ts[1:])):
        raise ValueError("Signal needs finite nondecreasing timestamps")
    if any(type(r["value"]) not in (int,float) or not math.isfinite(r["value"]) for r in data):
        raise ValueError("Invalid signal value")
    return [{"seconds":r["timestamp"]-ts[0],"timestamp":r["timestamp"],"line":r["line"],
             "value":r["value"],"unit":r.get("unit")} for r in data]

def threshold_events(series,threshold,direction="above",max_gap=1.0):
    """Observed threshold entries/exits. A gap invalidates continuity."""
    if not math.isfinite(threshold) or direction not in ("above","below") or not math.isfinite(max_gap) or not 0<max_gap<=60:
        raise ValueError("Invalid event settings")
    if not series:
        raise ValueError("No samples")
    events=[]
    count=0
    active=None
    last=None
    def add(row,kind):
        nonlocal count
        count+=1
        if len(events)<MAX_EVENTS:
            events.append({"seconds":row["seconds"],"line":row["line"],"value":row["value"],"event":kind})
    for row in series:
        t=row["seconds"]
        val=row["value"]
        if not math.isfinite(t) or not math.isfinite(val) or (last is not None and t<last):
            raise ValueError("Invalid ordered series")
        if last is not None and t-last>max_gap:
            add(row,"gap")
            active=None
        now=val>=threshold if direction=="above" else val<=threshold
        if active is None:
            if now:
                add(row,"observed_active")
        elif now!=active:
            add(row,"enter" if now else "exit")
        active=now
        last=t
    return {"threshold":threshold,"direction":direction,"max_gap_s":max_gap,
            "event_count":count,"events":events,"truncated":count>MAX_EVENTS,
            "note":"Sample observations only; no interpolation, continuous duration or fault diagnosis."}

def signal_summary(series):
    vals=[r["value"] for r in series]
    if not vals:
        raise ValueError("No samples")
    return {"samples":len(vals),"min":min(vals),"max":max(vals),"mean":mean(vals),
            "unit":series[0]["unit"],"observed_span_s":series[-1]["seconds"]}
