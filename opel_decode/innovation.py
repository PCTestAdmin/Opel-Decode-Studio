"""Three offline research tools. Identity evidence, A/B/A/B/A comparison,
and simulated experience triggers. No actuator commands or writes."""
from datetime import datetime
import re
from . import multibrand as v, personalization as p, ipc_live_baseline as ipc, customizer, experience as e, light_sequences as lights

def _report(body):
    return {**body,"write_enabled":False,"sha256":v.digest({**body,"write_enabled":False})}

def _bcm(report):
    keys={"schema","module_label","endpoint","identity","fingerprint","captured_utc","physical_identity_verified","write_enabled","sha256"}
    if not isinstance(report,dict) or set(report)!=keys or report["schema"]!="opel-bcm-identity-v1" or report["module_label"]!="BCM":
        raise ValueError("Invalid BCM identity report")
    if report["physical_identity_verified"] is not False or report["write_enabled"] is not False or report["sha256"]!=v.digest({k:x for k,x in report.items() if k!="sha256"}):
        raise ValueError("Invalid BCM evidence")
    fields=report["identity"]
    if not isinstance(fields,dict) or set(fields)!={"F188","F189","F191"} or any(not isinstance(x,str) or not re.fullmatch(r"(?:[0-9A-F]{2}){1,4092}",x) for x in fields.values()) or report["fingerprint"]!=v.digest(fields):
        raise ValueError("Invalid BCM fingerprint")
    ep=report["endpoint"]
    if not isinstance(ep,dict) or set(ep)!={"interface","rx","tx"} or not isinstance(ep["interface"],str) or not re.fullmatch(r"[A-Za-z0-9_.-]{1,15}",ep["interface"]):
        raise ValueError("Invalid BCM endpoint")
    a,b=customizer.can_id(ep["rx"]),customizer.can_id(ep["tx"])
    if a==b or (a^b)&0x80000000 or datetime.fromisoformat(report["captured_utc"]).tzinfo is None:
        raise ValueError("Invalid BCM addressing or timestamp")
    return report

def passport(profile,ipc_report=None,bcm_report=None,association_confirmed=False):
    """Combine original reports; association is user-declared, never authenticated."""
    v.verify_profile(profile)
    if profile["model"]!="Insignia A" or profile["year"]!=2017:
        raise ValueError("Passport currently scoped to Insignia A MY2017")
    if (ipc_report is not None or bcm_report is not None) and association_confirmed is not True:
        raise PermissionError("Confirm reports belong to this vehicle")
    modules={}
    if ipc_report is not None:
        r=ipc.verify(ipc_report)
        if r["alias"]!=profile["alias"]:
            raise ValueError("IPC alias differs from vehicle profile")
        modules["IPC"]=r
    if bcm_report is not None:
        modules["BCM"]=_bcm(bcm_report)
    if len(modules)==2:
        a,b=modules["IPC"],modules["BCM"]
        if a["endpoint"]==b["endpoint"]:
            raise ValueError("Both modules use the same endpoint; investigate association")
    rows=[{"module":m,"status":"imported_unverified" if m in modules else "not_imported",
           "fingerprint":v.digest(modules[m]["identity"]) if m in modules else None,
           "report_sha256":modules[m]["sha256"] if m in modules else None,
           "captured_utc":modules[m]["captured_utc"] if m in modules else None}
          for m in ("IPC","BCM")]
    return _report({"schema":"opel-ecu-passport-v1","profile":profile,"modules":modules,"rows":rows,
                    "association_user_declared":bool(modules),"physical_identity_verified":False})

def verify_passport(report):
    if not isinstance(report,dict) or report.get("schema")!="opel-ecu-passport-v1" or not isinstance(report.get("modules"),dict) or set(report["modules"])-{"IPC","BCM"}:
        raise ValueError("Invalid passport")
    rebuilt=passport(report["profile"],report["modules"].get("IPC"),report["modules"].get("BCM"),True)
    if rebuilt!=report:
        raise ValueError("Passport integrity mismatch")
    return rebuilt

def compare_passports(before,after):
    a,b=verify_passport(before),verify_passport(after)
    if a["profile"]["sha256"]!=b["profile"]["sha256"]:
        raise ValueError("Vehicle profile mismatch")
    rows=[]
    for m in ("IPC","BCM"):
        x,y=a["modules"].get(m),b["modules"].get(m)
        status="missing_report"
        if x and y:
            if datetime.fromisoformat(y["captured_utc"])<=datetime.fromisoformat(x["captured_utc"]):
                raise ValueError("After report must be newer")
            status="same_identity" if x["identity"]==y["identity"] else "identity_changed"
            if x["endpoint"]!=y["endpoint"]:
                status="endpoint_changed"
        rows.append({"module":m,"status":status,"before":v.digest(x["identity"]) if x else None,"after":v.digest(y["identity"]) if y else None})
    return _report({"schema":"opel-passport-diff-v1","before_sha256":a["sha256"],"after_sha256":b["sha256"],"rows":rows})

def detective(backups,feature):
    """Repeated comparison of *named* observed values, no bit/offset inference."""
    if feature not in ("welcome_lights","follow_me_home","unlock_feedback","digital_speed","trip_pages","performance","eco","voltage"):
        raise ValueError("Choose a supported comfort/display research goal")
    if not isinstance(backups,list) or len(backups)!=5:
        raise ValueError("Provide five independent A/B/A/B/A observations")
    obs=[p.open_backup(x)[0] for x in backups]
    a=obs[0]
    if a["module"]!=p.CATALOG[feature][0] or any(x["profile"]["sha256"]!=a["profile"]["sha256"] or any(x[k]!=a[k] for k in ("module","hardware","software")) for x in obs):
        raise ValueError("Vehicle, module or firmware mismatch")
    times=[datetime.fromisoformat(x["captured_utc"]) for x in obs]
    if any(x>=y for x,y in zip(times,times[1:])):
        raise ValueError("Observations must be ordered oldest first")
    # Identical exports may recur in the same state, but cannot substantiate differing values.
    for i,x in enumerate(obs):
        for y in obs[i+1:]:
            if x["source_sha256"]==y["source_sha256"] and {r["parameter"]:r for r in x["records"]}!={r["parameter"]:r for r in y["records"]}:
                raise ValueError("Identical source has conflicting normalized records")
    maps=[{r["parameter"]:r for r in x["records"]} for x in obs]
    rows=[]
    for name in sorted(set().union(*(set(m) for m in maps))):
        records=[m.get(name) for m in maps]
        values=[r["original"] if r else None for r in records]
        comparable=all(r is not None for r in records) and all(set(r["choices"])==set(records[0]["choices"]) and r["feature"]==records[0]["feature"] for r in records)
        if not comparable:
            state="incomparable"
        elif len(set(values))==1:
            state="stable"
        elif values[0]==values[2]==values[4] and values[1]==values[3] and values[0]!=values[1]:
            state="repeated_association"
        else:
            state="other_change"
        rows.append({"parameter":name,"values":values,"status":state,
                     "declared_feature":records[0]["feature"] if records[0] else None})
    candidates=[r["parameter"] for r in rows if r["status"]=="repeated_association"]
    confounders=[r["parameter"] for r in rows if r["status"] in ("incomparable","other_change")]
    return _report({"schema":"opel-coding-detective-v1","feature":feature,"profile_sha256":a["profile"]["sha256"],
                    "module":a["module"],"source_sha256":[x["source_sha256"] for x in obs],"observation_sha256":[x["sha256"] for x in obs],
                    "rows":rows,"candidates":candidates,"confounders":confounders,
                    "status":"isolated_association" if len(candidates)==1 and not confounders else "inconclusive",
                    "causality_verified":False})

def scenario(project,events):
    """Deterministic virtual event replay, not an actual vehicle safety controller."""
    project=e.verify(project)
    seq=project["sequence"]
    if seq is None:
        raise ValueError("Project needs a light sequence")
    if not isinstance(events,list) or not 1<=len(events)<=128:
        raise ValueError("Provide 1–128 scenario events")
    allowed={"unlock","lock","manual","parked","moving","ignition_on","ignition_off","unknown","cancel","tick"}
    trigger={"unlock_concept":"unlock","lock_concept":"lock","manual_preview":"manual"}[project["trigger_concept"]]
    parked=ignition_off=False
    started=None
    last=-1
    rows=[]
    for ev in events:
        if not isinstance(ev,dict) or set(ev)!={"ms","event"} or type(ev["ms"]) is not int or not last<ev["ms"]<=120000 or ev["ms"]<0 or ev["event"] not in allowed:
            raise ValueError("Invalid or unordered scenario event")
        last=now=ev["ms"]; kind=ev["event"]
        status="no_change"
        if started is not None and now-started>=seq["duration_ms"]:
            started=None;status="finished"
        if kind=="parked": parked=True
        elif kind=="moving": parked=False
        elif kind=="ignition_off": ignition_off=True
        elif kind=="ignition_on": ignition_off=False
        elif kind=="unknown": parked=ignition_off=False
        if kind=="cancel" or not (parked and ignition_off):
            if started is not None:
                started=None;status="cancelled"
            elif kind==trigger:
                status="blocked"
        elif kind==trigger:
            if started is None:
                started=now;status="started"
            else:
                status="already_running"
        active=lights.sample(seq,now-started)["lamps"] if started is not None else []
        rows.append({"ms":now,"event":kind,"status":status,"virtual_lamps":active})
    return _report({"schema":"opel-scenario-result-v1","project_sha256":project["sha256"],"events":events,"rows":rows,
                    "simulation_only":True,"end_of_replay_lamps":[]})
