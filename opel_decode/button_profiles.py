"""Evidence-backed button profiles and read-only capture replay.

Profiles describe observed bit patterns, not verified OEM signals. No CAN
transmission, DBC generation, or vehicle control is performed.
"""
import hashlib
import json
import re
from . import button_learner as learner, canlog

SCHEMA="steering-button-profile-v1"
LIMIT=1024*1024
MAX_PROFILES=12
MAX_EVENTS=5000
FRESH_S=0.5
HEX=re.compile(r"[0-9a-f]{64}")
FIELDS=("channel","payload_bytes","byte_index","bit_index_lsb0","rest","pressed")

def digest(value):
    return hashlib.sha256(json.dumps(value,ensure_ascii=False,sort_keys=True,
        separators=(",",":"),allow_nan=False).encode()).hexdigest()

def capture_hash(text):
    return hashlib.sha256(text.encode("utf-8")).hexdigest()

def candidate_fields(candidate):
    if not isinstance(candidate,dict) or any(k not in candidate for k in FIELDS):
        raise ValueError("Invalid candidate fields")
    c={k:candidate[k] for k in FIELDS}
    channel=c["channel"]
    size,byte,bit=c["payload_bytes"],c["byte_index"],c["bit_index_lsb0"]
    rest,press=c["rest"],c["pressed"]
    if not isinstance(channel,str) or not re.fullmatch(r"(?:-|[A-Za-z][\w.-]*):(?:[0-9A-F]{3}|[0-9A-F]{8})",channel):
        raise ValueError("Invalid CAN channel")
    ident=channel.rsplit(":",1)[1]
    if int(ident,16)>(0x7ff if len(ident)==3 else 0x1fffffff):
        raise ValueError("CAN ID out of range")
    if any(type(x) is not int for x in (size,byte,bit,rest,press)) or not 1<=size<=8 or not 0<=byte<size or not 0<=bit<8 or rest not in (0,1) or press!=1-rest:
        raise ValueError("Invalid candidate fields")
    return c

def make_profile(label,alias,candidate,captures,control_rest,control_press,other_button):
    """Recompute training evidence, then require three separate controls."""
    if not isinstance(captures,dict):
        raise ValueError("Training captures required")
    c=candidate_fields(candidate)
    report=learner.analyze(captures)
    if not any(candidate_fields(row)==c for row in report["candidates"]):
        raise ValueError("Candidate not reproduced in training captures")
    hashes={p:capture_hash(captures[p]) for p in learner.PHASES}
    checks={}
    for role,raw,expected in (("rest",control_rest,"rest_pattern"),
                              ("press",control_press,"press_pattern"),
                              ("other_button",other_button,"rest_pattern")):
        sha=capture_hash(raw)
        if sha in hashes.values() or any(x["sha256"]==sha for x in checks.values()):
            raise ValueError("Control captures must differ from training and each other")
        r=learner.check_candidate(raw,c)
        if r["result"]!=expected:
            raise ValueError("Control did not match expected pattern: "+role)
        checks[role]={"sha256":sha,"samples":r["samples"],"result":r["result"]}
    body={"schema":SCHEMA,"label":label,"vehicle_alias":alias,"candidate":c,
          "training_sha256":hashes,"controls":checks,
          "verified_oem":False,"write_enabled":False}
    profile={**body,"sha256":digest(body)}
    verify(profile)
    return profile

def verify(profile):
    fields={"schema","label","vehicle_alias","candidate","training_sha256","controls","verified_oem","write_enabled","sha256"}
    if not isinstance(profile,dict) or set(profile)!=fields or profile["schema"]!=SCHEMA:
        raise ValueError("Invalid profile schema")
    body={k:v for k,v in profile.items() if k!="sha256"}
    if profile["sha256"]!=digest(body):
        raise ValueError("Profile integrity mismatch")
    if profile["verified_oem"] is not False or profile["write_enabled"] is not False:
        raise ValueError("Profile must remain observational")
    for key in ("label","vehicle_alias"):
        x=profile[key]
        if not isinstance(x,str) or not 1<=len(x.strip())<=64 or len(x)>64 or any(ord(ch)<32 for ch in x):
            raise ValueError("Invalid label or private vehicle alias")
    c=candidate_fields(profile["candidate"])
    if c!=profile["candidate"]:
        raise ValueError("Unexpected candidate fields")
    training=profile["training_sha256"]
    if not isinstance(training,dict) or set(training)!=set(learner.PHASES) or any(not isinstance(x,str) or not HEX.fullmatch(x) for x in training.values()):
        raise ValueError("Invalid training hashes")
    checks=profile["controls"]
    if not isinstance(checks,dict) or set(checks)!={"rest","press","other_button"}:
        raise ValueError("Missing controls")
    used=set(training.values())
    for name,r in checks.items():
        expected="press_pattern" if name=="press" else "rest_pattern"
        if not isinstance(r,dict) or set(r)!={"sha256","samples","result"} or r["result"]!=expected or type(r["samples"]) is not int or r["samples"]<learner.MIN_FRAMES or not isinstance(r["sha256"],str) or not HEX.fullmatch(r["sha256"]) or r["sha256"] in used:
            raise ValueError("Invalid control evidence")
        used.add(r["sha256"])
    return profile

def loads(raw):
    if not isinstance(raw,bytes) or not 1<=len(raw)<=LIMIT:
        raise ValueError("Profile file size invalid")
    def pairs(items):
        d={}
        for k,v in items:
            if k in d:
                raise ValueError("Duplicate JSON key")
            d[k]=v
        return d
    return verify(json.loads(raw,object_pairs_hook=pairs))

def replay(text,profiles):
    if not isinstance(profiles,list) or not 1<=len(profiles)<=MAX_PROFILES:
        raise ValueError("Select 1–12 profiles")
    profiles=[verify(p) for p in profiles]
    if len({p["vehicle_alias"] for p in profiles})!=1:
        raise ValueError("Vehicle aliases differ")
    labels=[p["label"] for p in profiles]
    if len({x.strip().casefold() for x in labels})!=len(labels):
        raise ValueError("Button labels must be unique")
    bindings={}
    bits=set()
    for p in profiles:
        c=p["candidate"]
        k=(c["channel"],c["payload_bytes"])
        bit_key=(*k,c["byte_index"],c["bit_index_lsb0"])
        if bit_key in bits:
            raise ValueError("Profiles share a bit; ambiguous button mapping")
        bits.add(bit_key)
        bindings.setdefault(k,[]).append(p)
    frames,errors,total=canlog.parse(text)
    if total or not frames:
        raise ValueError("Empty or invalid replay capture")
    ts=[f.timestamp for f in frames]
    timed=all(x is not None for x in ts) and all(b>=a for a,b in zip(ts,ts[1:]))
    origin=ts[0] if timed else None
    state={label:None for label in labels}
    last={label:None for label in labels}
    count={label:0 for label in labels}
    pressed_since={label:None for label in labels}
    events=[]
    event_count=0
    def add(f,label,event,duration=None):
        nonlocal event_count
        event_count+=1
        if len(events)<MAX_EVENTS:
            events.append({"line":f.line,"seconds":f.timestamp-origin if timed else None,
                           "button":label,"event":event,"observed_hold_s":duration})
    for f in frames:
        if timed:
            for label in labels:
                if last[label] is not None and f.timestamp-last[label]>FRESH_S+1e-8:
                    add(f,label,"signal_stale")
                    state[label]=None
                    last[label]=None
                    pressed_since[label]=None
        for p in bindings.get((canlog.key(f),len(f.data)),[]):
            label=p["label"]
            c=p["candidate"]
            now=(f.data[c["byte_index"]]>>c["bit_index_lsb0"])&1==c["pressed"]
            old=state[label]
            count[label]+=1
            if old is None:
                add(f,label,"observed_pressed" if now else "observed_released")
            elif now!=old:
                if now:
                    add(f,label,"press")
                    pressed_since[label]=f.timestamp if timed else None
                else:
                    duration=f.timestamp-pressed_since[label] if timed and pressed_since[label] is not None else None
                    add(f,label,"release",duration)
                    pressed_since[label]=None
            state[label]=now
            last[label]=f.timestamp if timed else None
    return {"schema":"steering-button-replay-v1","capture_sha256":capture_hash(text),
            "profile_sha256":[p["sha256"] for p in profiles],"timestamped":timed,
            "freshness_seconds":FRESH_S if timed else None,"events":events,
            "event_count":event_count,"truncated":event_count>MAX_EVENTS,
            "buttons":[{"label":k,"samples":count[k],
                        "last_observed":"unknown" if state[k] is None else "pressed" if state[k] else "released"} for k in labels],
            "write_enabled":False,
            "note":"Observed patterns only; no real-time state, physical hold guarantee, or OEM verification."}
