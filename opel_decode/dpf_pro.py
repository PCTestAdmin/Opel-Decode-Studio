"""Bounded BLE DPF recording and replay; no forced regeneration or ECU writes."""
import asyncio
import math
import time
from datetime import datetime, timezone
from . import monitor as m, multibrand as v, vgate_ble as ble, workshop

SCHEMA="opel-dpf-pro-recording-v1"
FORUM="https://insignia-club.pl/viewtopic.php?p=206043"
# Community reports conflict on support and soot scaling. Never label raw soot as percent.
CANDIDATES={"3039":("distance_since_regeneration_candidate","km",2),
            "336A":("soot_raw_candidate","raw",1)}
EXTRA=(0x05,0x0C,0x42,0x5C)
MAX_SECONDS=300
MAX_ROUNDS=150

def decode_candidate(payload):
    if not isinstance(payload,bytes) or len(payload)<4 or payload[0]!=0x62:
        raise ValueError("Expected complete positive candidate response")
    did=payload[1:3].hex().upper()
    if did not in CANDIDATES:
        raise ValueError("Not a listed DPF candidate")
    name,unit,length=CANDIDATES[did]
    if len(payload)!=3+length:
        raise ValueError("Candidate response length differs from community definition")
    return {"signal":name,"value":int.from_bytes(payload[3:],"big"),"unit":unit,
            "supported":True,"evidence":"community_unverified","source":FORUM}

def decode(raw):
    if not isinstance(raw,bytes):
        raise ValueError("Expected bytes")
    if len(raw)>=2 and raw[0]==0x41 and raw[1] in m.DPF_PIDS:
        return [{**x,"evidence":"standard_obd"} for x in m.decode_dpf(raw)["signals"]]
    if len(raw)>=2 and raw[0]==0x41 and raw[1] in EXTRA:
        r=workshop.measurement(raw,raw[1])
        return [{"signal":r["name"],"value":r["value"],"unit":r["unit"],"supported":True,"evidence":"standard_obd"}]
    return [decode_candidate(raw)]

def _settings(seconds,interval,candidates):
    if type(seconds) is not int or not 15<=seconds<=MAX_SECONDS or type(interval) is not int or not 2<=interval<=15 or type(candidates) is not bool:
        raise ValueError("Choose 15–300 seconds, 2–15 second interval, optional candidates")

def _profile(profile,candidates):
    v.verify_profile(profile)
    if profile["powertrain"]!="diesel" or profile["endpoint"]!=0x7E0 or profile["rate"]!=500:
        raise ValueError("Diesel standard 7E0 engine endpoint at 500 kbit/s required")
    if candidates and (profile["model"]!="Insignia A" or profile["year"] not in (2016,2017)):
        raise ValueError("Candidate experiment limited to declared Insignia A MY2016/2017")

def analyze(samples):
    """Only direct standard status changes; gaps never imply regeneration ended."""
    if not isinstance(samples,list) or len(samples)>1500:
        raise ValueError("Invalid sample count")
    rows=[]; events=[]; episodes=[]; prev=None; start=None; last_active=None; known_start=False; previous_time=-1
    def close(reason,end=None):
        nonlocal start,last_active,known_start
        if start is not None:
            episodes.append({"first_active_s":start,"last_active_s":last_active,"observed_active_span_s":round(last_active-start,3),
                             "start_transition_observed":known_start,"end_transition_observed":end is not None,
                             "first_inactive_s":end,"status":reason})
        start=last_active=None;known_start=False
    for s in samples:
        if not isinstance(s,dict) or set(s)!={"seconds","raw"} or type(s["seconds"]) not in (int,float) or not math.isfinite(s["seconds"]) or not previous_time<=s["seconds"]<=MAX_SECONDS+30 or s["seconds"]<0:
            raise ValueError("Invalid or unordered sample")
        now=s["seconds"];previous_time=now
        raw=m._raw(s["raw"])
        if raw.hex().upper()!=s["raw"]:
            raise ValueError("Use canonical hexadecimal samples")
        for r in decode(raw):
            rows.append({"seconds":now,**r})
            if r["signal"]!="regeneration_in_progress":continue
            val=r["value"]
            if prev is not None and (now<=prev[0] or now-prev[0]>30):
                close("observation_gap");prev=None
                events.append({"seconds":now,"event":"observation_gap"})
            if val is None:
                close("status_unknown");prev=None
                events.append({"seconds":now,"event":"status_unknown"})
                continue
            if val is True:
                if start is None:
                    start=now;known_start=bool(prev is not None and prev[1] is False)
                    events.append({"seconds":now,"event":"regeneration_started" if known_start else "already_active"})
                last_active=now
            elif start is not None:
                close("observed_end",now)
                events.append({"seconds":now,"event":"regeneration_ended"})
            prev=(now,val)
    close("recording_ended_while_active")
    latest=rows[-1]["seconds"] if rows else None
    status=prev[1] if prev is not None and latest-prev[0]<=30 else None
    return {"signals":rows,"events":events,"episodes":episodes,"last_observed_regeneration":status,
            "live_status":None,"write_enabled":False}

async def collect(session,profile,seconds=60,interval=5,candidates=False,on_sample=None):
    """Use existing ELM transport, fixed requests and bounded duration."""
    _settings(seconds,interval,candidates);_profile(profile,candidates)
    for cmd in ("ATD","ATE0","ATL0","ATS1","ATH1","ATD0","ATCAF1","ATCFC1","ATTP6","ATSH7E0","ATCRA7E8"):
        await session._ok(cmd)
    started=time.monotonic(); utc=datetime.now(timezone.utc).isoformat()
    samples=[]; issues=[]; supported=set(); queried=[]; active=[]; optional=[]
    async def request(cmd):
        if time.monotonic()-started>=seconds:
            raise TimeoutError("Recording duration reached")
        raw=await session._command(cmd,timeout=3)
        return ble.decode_response(raw,cmd,"7E8")
    def append(data):
        decode(data)
        samples.append({"seconds":round(time.monotonic()-started,3),"raw":data.hex().upper()})
        if on_sample is not None:on_sample(analyze(samples))
    try:
        for base in m.BITMAPS:
            if base and base not in supported:break
            data=await request(f"01{base:02X}")
            if data is None:raise ValueError("Missing supported-PID bitmap")
            supported.update(m.bitmap(data,base));queried.append(f"{base:02X}")
        active=[pid for pid in (0x8B,0x7A,0x7B,0x7C,*EXTRA) if pid in supported]
        if candidates:optional=list(CANDIDATES)
        if not active and not optional:issues.append("No advertised monitoring PIDs")
        for _ in range(MAX_ROUNDS):
            if not active and not optional:break
            if time.monotonic()-started>=seconds:break
            for pid in active:
                data=await request(f"01{pid:02X}")
                if data is None or data[:2]!=bytes((0x41,pid)):
                    raise ValueError("Missing or unexpected standard response; recording stopped")
                append(data)
                await asyncio.sleep(.1)
            for did in optional[:]:
                data=await request("22"+did)
                if data is None or data in (b"\x7f\x22\x31",b"\x7f\x22\x11",b"\x7f\x22\x12"):
                    optional.remove(did);issues.append("Candidate "+did+" unsupported");continue
                if data[:3]!=b"\x62"+bytes.fromhex(did):
                    raise ValueError("Unexpected candidate response; recording stopped")
                append(data)
                await asyncio.sleep(.1)
            await asyncio.sleep(min(interval,max(0,seconds-(time.monotonic()-started))))
    except (OSError,ValueError,TimeoutError) as exc:
        issues.append(str(exc))
    body={"schema":SCHEMA,"profile":profile,"source":"ble_standard_engine","captured_utc":utc,
          "seconds_requested":seconds,"interval":interval,"candidates_requested":candidates,"queried_bitmaps":queried,
          "advertised_pids":[f"{x:02X}" for x in active],"samples":samples,"issues":issues,"write_enabled":False}
    return {**body,"sha256":v.digest(body)}

def verify(report):
    if not isinstance(report,dict) or set(report)!={"schema","profile","source","captured_utc","seconds_requested","interval","candidates_requested","queried_bitmaps","advertised_pids","samples","issues","write_enabled","sha256"} or report["schema"]!=SCHEMA or report["source"]!="ble_standard_engine" or report["write_enabled"] is not False:
        raise ValueError("Invalid DPF recording")
    if report["sha256"]!=v.digest({k:x for k,x in report.items() if k!="sha256"}):
        raise ValueError("DPF recording hash mismatch")
    _settings(report["seconds_requested"],report["interval"],report["candidates_requested"])
    _profile(report["profile"],report["candidates_requested"])
    if datetime.fromisoformat(report["captured_utc"]).tzinfo is None:
        raise ValueError("Missing recording timezone")
    if not isinstance(report["queried_bitmaps"],list) or report["queried_bitmaps"]!=[f"{b:02X}" for b in m.BITMAPS[:len(report["queried_bitmaps"])]]:
        raise ValueError("Invalid bitmap inventory")
    allowed={f"{x:02X}" for x in (*m.DPF_PIDS,*EXTRA)}
    if not isinstance(report["advertised_pids"],list) or not set(report["advertised_pids"])<=allowed:
        raise ValueError("Invalid PID inventory")
    if not isinstance(report["issues"],list) or len(report["issues"])>10 or any(not isinstance(x,str) or len(x)>1000 for x in report["issues"]):
        raise ValueError("Invalid issue inventory")
    analyze(report["samples"])
    for s in report["samples"]:
        raw=bytes.fromhex(s["raw"])
        if s["seconds"]>report["seconds_requested"]+10 or (raw[0]==0x41 and f"{raw[1]:02X}" not in report["advertised_pids"]) or (raw[0]==0x62 and not report["candidates_requested"]):
            raise ValueError("Sample outside declared acquisition")
    return report

def history(profile,reports):
    v.verify_profile(profile)
    if not isinstance(reports,list) or len(reports)>50:
        raise ValueError("At most 50 recordings")
    unique={}
    for report in reports:
        r=verify(report)
        if r["profile"]["sha256"]!=profile["sha256"]:
            raise ValueError("Different vehicle profile")
        unique[r["sha256"]]=r
    ordered=sorted(unique.values(),key=lambda x:datetime.fromisoformat(x["captured_utc"]))
    episodes=[];events=[]
    for r in ordered:
        result=analyze(r["samples"])
        episodes.extend({"recording_utc":r["captured_utc"],"recording_sha256":r["sha256"],**x} for x in result["episodes"])
        events.extend({"recording_utc":r["captured_utc"],"recording_sha256":r["sha256"],**x} for x in result["events"])
    return {"schema":"opel-dpf-pro-history-v1","profile":profile,"recordings":ordered,"episodes":episodes,"events":events,
            "note":"No cross-recording episode merge; gaps are unknown. Hashes are integrity checks only.","write_enabled":False}

async def record_ble(address,profile,seconds=60,interval=5,candidates=False,confirmed=False,on_sample=None):
    if confirmed is not True:
        raise PermissionError("Confirm standard engine endpoint and safely parked vehicle in suitable ventilation")
    _settings(seconds,interval,candidates);_profile(profile,candidates)
    result=await ble.run(address,dpf_recording=(profile,seconds,interval,candidates,on_sample))
    return result["dpf"]
