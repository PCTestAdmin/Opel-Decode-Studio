"""Offline steering-button correlation from five independently labeled captures.
No OEM mappings, transmission, control injection or automatic gesture bindings.
"""
from collections import defaultdict
from . import canlog

PHASES=("rest_a","press_a","rest_b","press_b","rest_c")
MAX_CHANNELS=10000
MAX_CANDIDATES=500
MIN_FRAMES=3

def analyze(captures):
    if set(captures)!=set(PHASES):
        raise ValueError("Five capture phases required")
    # Keep arbitration width, interface and payload length separate.
    grouped={}
    for phase in PHASES:
        frames,errors,total=canlog.parse(captures[phase])
        if total or not frames:
            raise ValueError("Empty or invalid capture: "+phase)
        stats={}
        for frame in frames:
            key=(canlog.key(frame),len(frame.data))
            value=int.from_bytes(frame.data,"little")
            if key not in stats:
                stats[key]=[0,value,value]
            rec=stats[key]
            rec[0]+=1
            rec[1]&=value
            rec[2]|=value
        if len(stats)>MAX_CHANNELS:
            raise ValueError("Too many channels")
        grouped[phase]=stats
    common=set.intersection(*(set(grouped[p]) for p in PHASES))
    candidates=[]
    count=0
    eligible=0
    for key in sorted(common):
        recs=[grouped[p][key] for p in PHASES]
        if min(r[0] for r in recs)<MIN_FRAMES:
            continue
        eligible+=1
        # A bit is stable only if AND and OR agree within every phase.
        unstable=0
        for n,lo,hi in recs:
            unstable|=lo^hi
        rest=recs[0][1]
        pressed=recs[1][1]
        # Both repeated presses must agree; all three rests must agree.
        difference=(rest^pressed)&~unstable&~(rest^recs[2][1])&~(pressed^recs[3][1])&~(rest^recs[4][1])
        for offset in range(key[1]*8):
            if difference&(1<<offset):
                count+=1
                if len(candidates)<MAX_CANDIDATES:
                    candidates.append({"channel":key[0],"payload_bytes":key[1],
                        "byte_index":offset//8,"bit_index_lsb0":offset%8,
                        "rest":(rest>>offset)&1,"pressed":(pressed>>offset)&1,
                        "frames_per_phase":{p:r[0] for p,r in zip(PHASES,recs)},
                        "status":"correlated_not_verified"})
    return {"schema":"steering-button-correlation-v1","phase_frames":{p:sum(r[0] for r in grouped[p].values()) for p in PHASES},
            "common_channels":len(common),"eligible_channels":eligible,
            "candidate_count":count,"candidates":candidates,"truncated":count>MAX_CANDIDATES,
            "write_enabled":False,"note":"Correlation only. Multiple candidates may reflect other changing signals. No verified OEM meaning or gesture binding."}

def check_candidate(capture,candidate):
    """Check a third independent press/rest recording against one candidate."""
    if not isinstance(candidate,dict):
        raise ValueError("Invalid candidate")
    channel=candidate["channel"]
    size=candidate["payload_bytes"]
    byte,bit=candidate["byte_index"],candidate["bit_index_lsb0"]
    rest,press=candidate["rest"],candidate["pressed"]
    if type(size) is not int or not 1<=size<=8 or type(byte) is not int or not 0<=byte<size or type(bit) is not int or not 0<=bit<8 or rest not in (0,1) or press!=1-rest:
        raise ValueError("Invalid candidate fields")
    frames,errors,total=canlog.parse(capture)
    if total:
        raise ValueError("Invalid capture")
    vals=[(f.data[byte]>>bit)&1 for f in frames if canlog.key(f)==channel and len(f.data)==size]
    result="insufficient" if len(vals)<MIN_FRAMES else "mixed" if len(set(vals))!=1 else "press_pattern" if vals[0]==press else "rest_pattern"
    return {"samples":len(vals),"result":result,"verified_oem":False}
