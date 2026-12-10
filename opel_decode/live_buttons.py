"""Read-only live button observations and offline profile-to-gesture bridge."""
import math
from . import button_profiles as p, canlog, gesture_lab as g

def bindings(profiles):
    if not isinstance(profiles,list) or not 1<=len(profiles)<=p.MAX_PROFILES:
        raise ValueError("Select 1–12 profiles")
    for item in profiles:
        p.verify(item)
    if len({x["vehicle_alias"] for x in profiles})!=1:
        raise ValueError("Vehicle aliases differ")
    if len({x["label"].strip().casefold() for x in profiles})!=len(profiles):
        raise ValueError("Button labels must be unique")
    result={}
    used=set()
    for item in profiles:
        c=item["candidate"]
        key=(c["channel"],c["payload_bytes"])
        bit=(*key,c["byte_index"],c["bit_index_lsb0"])
        if bit in used:
            raise ValueError("Profiles share a bit")
        used.add(bit)
        result.setdefault(key,[]).append(item)
    return result

class LiveButtons:
    """Host-arrival freshness only; never use for physical hold timing."""
    def __init__(self,profiles):
        self.bindings=bindings(profiles)
        self.profile_hashes=[x["sha256"] for x in profiles]
        self.states={x["label"]:None for x in profiles}
        self.last={x["label"]:None for x in profiles}
        self.events=[]
        self.count=0
        self.clock=None
        self.closed=False

    def _time(self,now):
        if not math.isfinite(now) or (self.clock is not None and now<self.clock):
            raise ValueError("Invalid host clock")
        self.clock=now

    def _event(self,label,event,now):
        self.count+=1
        if len(self.events)<p.MAX_EVENTS:
            self.events.append({"button":label,"event":event,"host_seconds":round(now,3)})

    def tick(self,now):
        self._time(now)
        if self.closed:
            return
        for label,last in self.last.items():
            if last is not None and now-last>p.FRESH_S:
                self.states[label]=None
                self.last[label]=None
                self._event(label,"signal_stale",now)

    def feed(self,frame,now):
        if self.closed:
            raise ValueError("Monitor closed")
        self.tick(now)
        for item in self.bindings.get((canlog.key(frame),len(frame.data)),[]):
            label=item["label"]
            c=item["candidate"]
            pressed=((frame.data[c["byte_index"]]>>c["bit_index_lsb0"])&1)==c["pressed"]
            old=self.states[label]
            if old is None:
                self._event(label,"observed_pressed" if pressed else "observed_released",now)
            elif pressed!=old:
                self._event(label,"press" if pressed else "release",now)
            self.states[label]=pressed
            self.last[label]=now

    def close(self,now):
        self._time(now)
        if not self.closed:
            for label,state in self.states.items():
                if state is not None:
                    self._event(label,"monitor_closed",now)
                self.states[label]=None
                self.last[label]=None
            self.closed=True

    def report(self):
        return {"schema":"steering-live-observation-v1",
                "states":{k:"unknown" if v is None else "pressed" if v else "released" for k,v in self.states.items()},
                "events":list(self.events),"event_count":self.count,
                "truncated":self.count>p.MAX_EVENTS,"closed":self.closed,
                "clock":"host arrival, not CAN time","profile_sha256":self.profile_hashes,"write_enabled":False}

def gesture_replay(frames,rows,set_profile,res_profile,safety_mapping):
    """Combine observed button profiles and six documented DBC guard signals.
    Only timestamped recordings qualify. Never generates vehicle commands.
    """
    profiles=[set_profile,res_profile]
    groups=bindings(profiles)
    required=set(g.ROLES)-{"set_pressed","res_pressed"}
    if not isinstance(safety_mapping,dict) or set(safety_mapping)!=required:
        raise ValueError("Six documented guard signals required")
    # Keep candidate channels isolated from actual DBC channel names.
    mapping={k:tuple(v) for k,v in safety_mapping.items()}
    mapping.update({"set_pressed":("@observed","profiles","SET"),"res_pressed":("@observed","profiles","RES")})
    keys=set(mapping.values())
    if len(keys)!=8:
        raise ValueError("Distinct guard signals required")
    if not frames or any(f.timestamp is None for f in frames) or any(b.timestamp<a.timestamp for a,b in zip(frames,frames[1:])):
        raise ValueError("Ordered CAN timestamps required")
    frame_index={f.line:f for f in frames}
    bylabel={set_profile["label"]:"SET",res_profile["label"]:"RES"}
    out=[]
    for row in rows:
        k=g.channel(row)
        if k not in keys or k[0]=="@observed":
            continue
        frame=frame_index.get(row["line"])
        if frame is None or row["timestamp"]!=frame.timestamp or row["id"]!=canlog.key(frame):
            raise ValueError("DBC row provenance mismatch")
        out.append(row)
    for frame in frames:
        for item in groups.get((canlog.key(frame),len(frame.data)),[]):
            c=item["candidate"]
            pressed=((frame.data[c["byte_index"]]>>c["bit_index_lsb0"])&1)==c["pressed"]
            out.append({"id":"@observed","message":"profiles","signal":bylabel[item["label"]],
                        "line":frame.line,"timestamp":frame.timestamp,"value":int(pressed),"unit":None})
        if len(out)>g.MAX_ROWS:
            raise ValueError("Gesture signal limit exceeded")
    out.sort(key=lambda r:r["line"])
    report=g.analyze(out,mapping)
    report["button_profile_sha256"]=[x["sha256"] for x in profiles]
    report["note"]="Virtual menu replay only. Button correlations are not OEM mappings. No live hold timing or vehicle control."
    return report
