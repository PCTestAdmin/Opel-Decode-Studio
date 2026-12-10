"""Configurable virtual IPC shortcuts, evaluated on timestamped captures only."""
import math
from . import gesture_lab as g, live_buttons as live, button_profiles as bp, canlog
from itertools import groupby

GUARDS=("light_off","ignition_on","cruise_active","parking_brake","speed","rpm")
SCHEMA="opel-shortcut-profile-v1"

def make_config(profiles,opening,closing,open_seconds=2.0,close_seconds=2.0):
    live.bindings(profiles)
    labels={x["label"]:x["sha256"] for x in profiles}
    if not isinstance(opening,list) or not isinstance(closing,list):
        raise ValueError("Select button combinations")
    for chord in (opening,closing):
        if not 1<=len(chord)<=3 or len(set(chord))!=len(chord) or any(x not in labels for x in chord):
            raise ValueError("Choose 1–3 distinct learned buttons per shortcut")
    if set(opening)<=set(closing) or set(closing)<=set(opening):
        raise ValueError("Opening and closing combinations overlap completely or are subsets")
    if any(type(x) not in (int,float) or not math.isfinite(x) or not 1<=x<=5 for x in (open_seconds,close_seconds)):
        raise ValueError("Hold duration must be 1–5 seconds")
    body={"schema":SCHEMA,"alias":profiles[0]["vehicle_alias"],"profiles":labels,
          "opening":sorted(opening),"closing":sorted(closing),"open_seconds":open_seconds,
          "close_seconds":close_seconds,"write_enabled":False}
    return {**body,"sha256":bp.digest(body)}

def verify_config(config,profiles):
    if not isinstance(config,dict) or config.get("schema")!=SCHEMA:
        raise ValueError("Invalid shortcut configuration")
    expected=make_config(profiles,config["opening"],config["closing"],config["open_seconds"],config["close_seconds"])
    if expected!=config:
        raise ValueError("Shortcut configuration or profile integrity mismatch")
    return config

def analyze(frames,rows,profiles,config,guard_mapping):
    verify_config(config,profiles)
    if not isinstance(guard_mapping,dict) or set(guard_mapping)!=set(GUARDS):
        raise ValueError("All six documented safety signals required")
    if any(not isinstance(x,(tuple,list)) or len(x)!=3 or any(not isinstance(v,str) for v in x) for x in guard_mapping.values()):
        raise ValueError("Invalid guard mapping")
    inverse={tuple(v):k for k,v in guard_mapping.items()}
    if len(inverse)!=6 or not frames or len(frames)>canlog.MAX_FRAMES or len(rows)>g.MAX_ROWS:
        raise ValueError("Invalid signal mapping or capture size")
    # Use distinct typed roles so a button label cannot collide with a guard name.
    roles={("guard",k) for k in GUARDS}|{("button",p["label"]) for p in profiles}
    if any(type(f.timestamp) not in (int,float) or not math.isfinite(f.timestamp) or f.timestamp<0 for f in frames) or any(b.timestamp<a.timestamp or b.line<=a.line for a,b in zip(frames,frames[1:])):
        raise ValueError("Strictly ordered lines and monotonic finite CAN timestamps required")
    index={f.line:f for f in frames}
    groups=live.bindings(profiles)
    selected=[]
    for row in rows:
        role=inverse.get(g.channel(row))
        if role is None:
            continue
        f=index.get(row["line"])
        if f is None or f.timestamp!=row["timestamp"] or canlog.key(f)!=row["id"]:
            raise ValueError("DBC row provenance mismatch")
        val=row["value"]
        if type(val) not in (int,float) or not math.isfinite(val):
            raise ValueError("Invalid signal")
        if role=="speed" and (row.get("unit")!="km/h" or val<0):
            raise ValueError("Speed must be in km/h")
        if role=="rpm" and (row.get("unit") not in ("rpm","1/min") or val<0):
            raise ValueError("RPM unit mismatch")
        if role not in ("rpm","speed") and val not in (0,1):
            raise ValueError("Documented binary guards required")
        selected.append((f.timestamp,f.line,("guard",role),val))
    for f in frames:
        for p in groups.get((canlog.key(f),len(f.data)),[]):
            c=p["candidate"]
            val=int(((f.data[c["byte_index"]]>>c["bit_index_lsb0"])&1)==c["pressed"])
            selected.append((f.timestamp,f.line,("button",p["label"]),val))
        if len(selected)>g.MAX_ROWS:
            raise ValueError("Gesture signal limit exceeded")
    if {r[2] for r in selected}!=roles:
        raise ValueError("All learned buttons and guards must be observed")
    selected.sort(key=lambda r:(r[0],r[1]))
    latest={}
    events=[]
    count={}
    event_count=0
    armed=False
    opened=False
    candidate=None
    start=None
    previous=None
    def record(ts,line,event,reason):
        nonlocal event_count
        event_count+=1
        count[reason]=count.get(reason,0)+1
        if len(events)<bp.MAX_EVENTS:
            events.append({"timestamp":ts,"line":line,"event":event,"reason":reason})
    def reset(ts,line,reason):
        nonlocal opened,armed,candidate,start
        if opened:
            record(ts,line,"close",reason)
        else:
            count[reason]=count.get(reason,0)+1
        opened=armed=False
        candidate=start=None
    for ts,group in groupby(selected,key=lambda x:x[0]):
        batch=list(group)
        line=max(r[1] for r in batch)
        if previous is not None and (ts-previous>g.FRESH_S+g.EPS or any(ts-t>g.FRESH_S+g.EPS for _,t in latest.values())):
            reset(ts,line,"stale_or_gap")
            latest.clear()
        previous=ts
        changes={}
        conflict=False
        for _,_,role,value in batch:
            if role in changes and changes[role]!=value:
                conflict=True
            changes[role]=value
        if conflict:
            reset(ts,line,"conflicting_samples")
            latest.clear()
            continue
        latest.update({k:(v,ts) for k,v in changes.items()})
        if set(latest)!=roles:
            reset(ts,line,"missing_signal")
            continue
        s={k:v for k,(v,_) in latest.items()}
        guard=all(s[("guard",k)]==v for k,v in {"light_off":1,"ignition_on":1,"cruise_active":0,"parking_brake":1,"speed":0,"rpm":0}.items())
        if not guard:
            reset(ts,line,"safety_condition_lost")
            continue
        pressed={k for (kind,k),v in s.items() if kind=="button" and v}
        if not pressed:
            armed=True
            candidate=start=None
            continue
        target="open" if pressed==set(config["opening"]) else "close" if pressed==set(config["closing"]) else None
        # A partial chord is allowed before first complete chord, but an
        # incompatible/extra press or a changed held chord requires release.
        if target is None:
            partial=pressed<set(config["opening"]) or pressed<set(config["closing"])
            if candidate is not None or not partial:
                reset(ts,line,"button_collision")
            continue
        if not armed:
            continue
        if candidate is not None and candidate!=target:
            reset(ts,line,"button_collision")
            continue
        if candidate is None:
            candidate=target
            start=ts
        duration=config["open_seconds"] if target=="open" else config["close_seconds"]
        if ts-start+g.EPS>=duration:
            if (target=="open" and not opened) or (target=="close" and opened):
                opened=target=="open"
                record(ts,line,target,"configured_hold")
            armed=False
            candidate=start=None
    final="open" if opened else "closed"
    if opened:
        record(selected[-1][0],selected[-1][1],"close","capture_ended")
    return {"schema":"opel-shortcut-replay-v1","config_sha256":config["sha256"],"events":events,
            "reason_counts":count,"event_limit":bp.MAX_EVENTS,
            "event_count":event_count,"events_truncated":event_count>len(events),"virtual_menu_at_last_sample":final,
            "virtual_menu_after_capture":"closed","write_enabled":False,
            "note":"Offline interpretation only. Collision checks cover loaded buttons, not all original vehicle functions."}
