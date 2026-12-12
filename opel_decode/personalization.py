"""Opel personalization catalog and offline configuration sandbox.

No ECU addresses, write services, inferred byte offsets or executable coding files.
The normalized observation format is an app-specific evidence format.
"""
import base64
import hashlib
from datetime import datetime, timezone
from . import multibrand as vehicle

MAX_SOURCE=2*1024*1024
MAX_PARAMETERS=256
MAX_CHOICES=32
SCHEMA="opel-configuration-observation-v1"
MODULES={"IPC":"Instrument cluster","BCM":"Body / comfort","HMI":"Infotainment",
         "DDM":"Driver door / mirrors","PDM":"Passenger door / mirrors","HVAC":"Climate comfort"}
DASH=("Insignia A","Insignia B","Astra J","Astra K","Zafira C")
CATALOG={
    "digital_speed":("IPC","Digitale Geschwindigkeit",DASH,"dashboard"),
    "trip_pages":("IPC","Zusätzliche Bordcomputer-Seiten",DASH,"dashboard"),
    "performance":("IPC","Performance-Menü",DASH,"dashboard"),
    "eco":("IPC","ECO-Menü",DASH,"dashboard"),
    "oil_life":("IPC","Ölrestlebensdauer",DASH,"dashboard"),
    "coolant":("IPC","Kühlmitteltemperatur",DASH,"dashboard"),
    "voltage":("IPC","Batteriespannung",DASH,"dashboard"),
    "transmission_temp":("IPC","Getriebeöltemperatur",DASH,"dashboard"),
    "adblue":("IPC","AdBlue-Anzeige",DASH,"dashboard"),
    "rear_camera":("HMI","Rückfahrkamera",(),"hmi"),
    "touchpad":("HMI","Touchpad",(),"hmi"),
    "theme":("HMI","Anzeige-Design",(),"hmi"),
    "startup_logo":("HMI","Startlogo und Animation",(),"hmi"),
    "languages":("HMI","Zusätzliche Anzeigesprachen",(),"hmi"),
    "welcome_lights":("BCM","Begrüßungsbeleuchtung",(),"research"),
    "unlock_feedback":("BCM","Lichtsignal beim Entriegeln",(),"research"),
    "welcome_animation":("BCM","Individuelle Lichtanimation",(),"research"),
    "follow_me_home":("BCM","Coming-/Leaving-Home-Zeit",(),"research"),
    "comfort_windows":("BCM","Komfort-Fensterbedienung",(),"research"),
    "mirror_fold":("DDM","Spiegelanklappung",(),"research"),
    "mirror_memory":("PDM","Spiegel-Komforteinstellungen",(),"research"),
    "climate_memory":("HVAC","Klima-Komfortspeicher",(),"research"),
}
SOURCES={"dashboard":"https://oplmonitor.eu/en/index.php?option=udccombo&view=extra",
         "hmi":"https://oplmonitor.eu/en/"}
def catalog(model):
    if model not in vehicle.MODELS:
        raise ValueError("Unknown Opel model")
    out=[]
    for key,(module,label,models,source) in CATALOG.items():
        state=("provider_lists_model_family" if model in models else
               "provider_lists_hmi_2_5_IO5_IO6" if source=="hmi" else "research_only")
        out.append({"feature":key,"module":module,"label":label,"evidence":state,
                    "source":SOURCES.get(source),"verified_for_vehicle":False})
    return out

def _text(x,limit=128):
    if not isinstance(x,str) or not x.strip() or len(x)>limit or any(ord(c)<32 for c in x):
        raise ValueError("Invalid text field")
    return x

def _records(records,module):
    if not isinstance(records,list) or not 1<=len(records)<=MAX_PARAMETERS:
        raise ValueError("Provide 1–256 normalized parameter records")
    names=set()
    features=set()
    result=[]
    for item in records:
        if not isinstance(item,dict) or set(item)!={"parameter","original","choices","feature"}:
            raise ValueError("Unexpected parameter record")
        name=_text(item["parameter"])
        value=_text(item["original"],256)
        if name in names:
            raise ValueError("Duplicate parameter")
        names.add(name)
        choices=item["choices"]
        if not isinstance(choices,list) or not 1<=len(choices)<=MAX_CHOICES:
            raise ValueError("Documented choices required")
        choices=[_text(x,256) for x in choices]
        if len(set(choices))!=len(choices) or value not in choices:
            raise ValueError("Choices must be unique and contain original")
        feature=item["feature"]
        if feature is not None:
            if feature not in CATALOG or CATALOG[feature][0]!=module or feature in features:
                raise ValueError("Invalid or duplicate feature mapping")
            features.add(feature)
        result.append({"parameter":name,"original":value,"choices":choices,"feature":feature})
    return result

def make_observation(profile,module,hardware,software,records,source):
    vehicle.verify_profile(profile)
    if module not in MODULES:
        raise ValueError("Unknown module")
    if not isinstance(source,bytes) or not 1<=len(source)<=MAX_SOURCE:
        raise ValueError("Original source file required (max 2 MiB)")
    body={"schema":SCHEMA,"profile":profile,"module":module,"hardware":_text(hardware),
          "software":_text(software),"records":_records(records,module),
          "source_sha256":hashlib.sha256(source).hexdigest(),
          "captured_utc":datetime.now(timezone.utc).isoformat(),
          "verified_oem":False,"write_enabled":False}
    return {**body,"sha256":vehicle.digest(body)}

def verify(obs):
    fields={"schema","profile","module","hardware","software","records","source_sha256","captured_utc","verified_oem","write_enabled","sha256"}
    if not isinstance(obs,dict) or set(obs)!=fields or obs["schema"]!=SCHEMA:
        raise ValueError("Invalid observation")
    if obs["sha256"]!=vehicle.digest({k:v for k,v in obs.items() if k!="sha256"}):
        raise ValueError("Observation hash mismatch")
    if obs["verified_oem"] is not False or obs["write_enabled"] is not False:
        raise ValueError("Observation must remain non-executable")
    vehicle.verify_profile(obs["profile"])
    if obs["module"] not in MODULES:
        raise ValueError("Unknown module")
    _text(obs["hardware"]); _text(obs["software"])
    _records(obs["records"],obs["module"])
    sha=obs["source_sha256"]
    if not isinstance(sha,str) or len(sha)!=64 or any(c not in "0123456789abcdef" for c in sha):
        raise ValueError("Invalid source fingerprint")
    dt=datetime.fromisoformat(obs["captured_utc"])
    if dt.tzinfo is None:
        raise ValueError("Missing timezone")
    return obs

def backup(obs,source):
    verify(obs)
    if not isinstance(source,bytes) or not 1<=len(source)<=MAX_SOURCE or hashlib.sha256(source).hexdigest()!=obs["source_sha256"]:
        raise ValueError("Original file fingerprint mismatch")
    body={"schema":"opel-module-evidence-backup-v1","observation":obs,
          "source_base64":base64.b64encode(source).decode("ascii"),"write_enabled":False}
    return {**body,"sha256":vehicle.digest(body)}

def open_backup(data):
    if not isinstance(data,dict) or set(data)!={"schema","observation","source_base64","write_enabled","sha256"} or data["schema"]!="opel-module-evidence-backup-v1" or data["write_enabled"] is not False:
        raise ValueError("Invalid backup schema")
    if data["sha256"]!=vehicle.digest({k:v for k,v in data.items() if k!="sha256"}):
        raise ValueError("Backup hash mismatch")
    obs=verify(data["observation"])
    s=data["source_base64"]
    if not isinstance(s,str) or len(s)>4*((MAX_SOURCE+2)//3):
        raise ValueError("Invalid source encoding")
    raw=base64.b64decode(s,validate=True)
    backup(obs,raw)
    return obs,raw

def plan(backup_data,desired):
    obs,_=open_backup(backup_data)
    if not isinstance(desired,dict):
        raise ValueError("Invalid desired values")
    lookup={r["parameter"]:r for r in obs["records"]}
    rows=[]
    for name,value in desired.items():
        if name not in lookup or value not in lookup[name]["choices"]:
            raise ValueError("Unknown parameter or undocumented choice")
        r=lookup[name]
        if value!=r["original"]:
            rows.append({"parameter":name,"feature":r["feature"],"before":r["original"],
                         "desired":value,"after":None,"undo_hint":r["original"]})
    return {"schema":"opel-personalization-work-order-v1","backup_sha256":backup_data["sha256"],
            "observation_sha256":obs["sha256"],"profile_sha256":obs["profile"]["sha256"],
            "module":obs["module"],"hardware":obs["hardware"],"software":obs["software"],
            "changes":rows,"write_enabled":False,
            "note":"Offline work order only; desired values and source provenance are user supplied. Not an ECU backup or programming file."}

def compare(before_backup,after_backup,desired):
    a,_=open_backup(before_backup)
    b,_=open_backup(after_backup)
    if any(a[k]!=b[k] for k in ("module","hardware","software")) or a["profile"]["sha256"]!=b["profile"]["sha256"]:
        raise ValueError("Vehicle or module identity mismatch")
    if datetime.fromisoformat(b["captured_utc"])<=datetime.fromisoformat(a["captured_utc"]):
        raise ValueError("After observation must be newer")
    if a["source_sha256"]==b["source_sha256"] and a["records"]!=b["records"]:
        raise ValueError("Same original export cannot substantiate changed parameters")
    order=plan(before_backup,desired)
    x={r["parameter"]:r for r in a["records"]}
    y={r["parameter"]:r for r in b["records"]}
    rows=[]
    for name in sorted(set(x)|set(y)):
        old,new=x.get(name),y.get(name)
        wanted=desired.get(name,old["original"] if old else None)
        comparable=bool(old and new and set(old["choices"])==set(new["choices"]) and old["feature"]==new["feature"])
        before=old["original"] if old else None
        after=new["original"] if new else None
        status=("unresolved" if not comparable else "as_requested" if after==wanted else "unexpected")
        rows.append({"parameter":name,"before":before,"desired":wanted,"after":after,"status":status,
                     "changed":before!=after if comparable else None,
                     "undo_hint":before if comparable and before!=after else None})
    return {"schema":"opel-module-comparison-v1","before_sha256":a["sha256"],"after_sha256":b["sha256"],
            "work_order":order,"rows":rows,"write_enabled":False}
