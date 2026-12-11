"""Insignia A MY2017 lighting personalization: documented menu options and evidence.

No inferred BCM addresses or lamp commands. Animation design is an offline
visualization, not a supported vehicle sequence or an executable coding file.
"""
from datetime import datetime, timezone
from math import isfinite
from . import multibrand as v, personalization as p, transport_uds

MANUAL="https://public-servicebox.opel.com/OVddb/OV/de_DE/Insignia/2017_2022/2017/manual_user/ID-OINAOLSE1608-de_49_online.pdf"
MODULE_REFERENCE="https://de.readkong.com/page/handbuch-happylightshow-4455250"
FEATURES={
    "welcome_lights":{"label":"Willkommensbeleuchtung","menu":"Fahrzeug > Beleuchtung > Fahrzeug finden per Lichtsignal","pages":"130, 147","kind":"toggle"},
    "follow_me_home":{"label":"Wegelicht / Coming Home","menu":"Fahrzeug > Beleuchtung > Wegelicht","pages":"131, 148","kind":"observed_choices"},
    "unlock_feedback":{"label":"Lichtsignal beim Entriegeln","menu":"Fahrzeug > Verriegelung / Entriegelung > Fernentriegelung Lichtsignal","pages":"131","kind":"toggle"},
}
ANIMATION_CHANNELS=("front","rear","interior")
SCHEMA="opel-lighting-menu-observation-v1"

def catalog(model="Insignia A"):
    if model not in v.MODELS:
        raise ValueError("Unknown Opel model")
    rows=[{"feature":k,**x,"source":MANUAL,"documented_for_model":model=="Insignia A",
           "evidence":"MY2017_owner_manual" if model=="Insignia A" else "other_model_reference",
           "vehicle_verified":False,"direct_write":False} for k,x in FEATURES.items()]
    rows.append({"feature":"welcome_animation","label":"Individuelle Lichtanimation","menu":None,"pages":None,
                 "kind":"research_only","source":MODULE_REFERENCE,"documented_for_model":False,
                 "evidence":"external_module_reference","vehicle_verified":False,"direct_write":False})
    return rows

def _profile(profile):
    v.verify_profile(profile)
    if profile["model"]!="Insignia A" or profile["year"]!=2017:
        raise ValueError("Factory-menu workflow is scoped to Insignia A MY2017")
    return profile

def _text(x):
    return p._text(x,128)

def observe(profile,feature,value,choices,confirmed=False):
    """Record the actual visible factory-menu value and options, not ECU readback."""
    _profile(profile)
    if confirmed is not True:
        raise PermissionError("Confirm the values were observed in the vehicle menu")
    if feature not in FEATURES:
        raise ValueError("Unknown or undocumented factory-menu feature")
    if not isinstance(choices,list) or not 1<=len(choices)<=32:
        raise ValueError("Provide observed selectable options")
    choices=[_text(x) for x in choices]
    value=_text(value)
    if len(set(choices))!=len(choices) or value not in choices:
        raise ValueError("Original value must be one unique observed choice")
    if FEATURES[feature]["kind"]=="toggle" and set(choices)!={"off","on"}:
        raise ValueError("Toggle observations use off/on")
    body={"schema":SCHEMA,"profile":profile,"feature":feature,"value":value,
          "choices":choices,"captured_utc":datetime.now(timezone.utc).isoformat(),
          "origin":"user_observed_factory_menu","ecu_readback":False,"write_enabled":False}
    return {**body,"sha256":v.digest(body)}

def verify(obs):
    keys={"schema","profile","feature","value","choices","captured_utc","origin","ecu_readback","write_enabled","sha256"}
    if not isinstance(obs,dict) or set(obs)!=keys or obs["schema"]!=SCHEMA:
        raise ValueError("Invalid menu observation")
    if obs["sha256"]!=v.digest({k:x for k,x in obs.items() if k!="sha256"}):
        raise ValueError("Observation hash mismatch")
    if obs["origin"]!="user_observed_factory_menu" or obs["ecu_readback"] is not False or obs["write_enabled"] is not False:
        raise ValueError("Invalid evidence flags")
    observe(obs["profile"],obs["feature"],obs["value"],obs["choices"],confirmed=True)
    if datetime.fromisoformat(obs["captured_utc"]).tzinfo is None:
        raise ValueError("Missing timezone")
    return obs

def plan(before,desired):
    before=verify(before)
    if desired not in before["choices"]:
        raise ValueError("Desired option not observed in the vehicle menu")
    feature=FEATURES[before["feature"]]
    return {"schema":"opel-lighting-manual-plan-v1","before_sha256":before["sha256"],
            "feature":before["feature"],"menu":feature["menu"],"source":MANUAL,
            "original":before["value"],"desired":desired,"undo":before["value"],
            "changed":desired!=before["value"],"method":"manual_factory_menu",
            "write_enabled":False}

def compare(before,after,desired):
    before,after=verify(before),verify(after)
    if before["profile"]["sha256"]!=after["profile"]["sha256"] or before["feature"]!=after["feature"]:
        raise ValueError("Different vehicle or feature")
    if set(before["choices"])!=set(after["choices"]):
        raise ValueError("Observed choice lists differ")
    if datetime.fromisoformat(after["captured_utc"])<=datetime.fromisoformat(before["captured_utc"]):
        raise ValueError("After observation must be newer")
    order=plan(before,desired)
    return {**order,"schema":"opel-lighting-manual-comparison-v1","after_sha256":after["sha256"],
            "after":after["value"],"status":"as_requested" if after["value"]==desired else "unexpected",
            "ecu_readback":False}

def bcm_identity(endpoint,confirmed=False):
    """Read three documented identity DIDs on an explicitly documented BCM endpoint.

    Identity is not proof of module type, firmware layout, or feature availability.
    No configuration reads, sessions, resets or programming.
    """
    from .api import PhysicalEndpoint
    if not isinstance(endpoint,PhysicalEndpoint):
        raise TypeError("Expected PhysicalEndpoint")
    if confirmed is not True:
        raise PermissionError("Confirm documented BCM endpoint and DID support, parked vehicle and engine off")
    fields={}
    with transport_uds.open_library_transport(endpoint.interface,endpoint.rx,endpoint.tx) as tr:
        for did in (0xF188,0xF189,0xF191):
            request=b"\x22"+did.to_bytes(2,"big")
            if tr.send(request)!=3:
                raise OSError("Incomplete read")
            reply=tr.recv(4096)
            if not isinstance(reply,bytes) or not 4<=len(reply)<=4095 or reply[:3]!=b"\x62"+request[1:]:
                raise ValueError("Unexpected identity response")
            fields[f"{did:04X}"]=reply[3:].hex().upper()
    body={"schema":"opel-bcm-identity-v1","module_label":"BCM","endpoint":endpoint.as_dict(),
          "identity":fields,"fingerprint":v.digest(fields),"captured_utc":datetime.now(timezone.utc).isoformat(),
          "physical_identity_verified":False,"write_enabled":False}
    return {**body,"sha256":v.digest(body)}

def preview(frames):
    """Validate a short, abstract light timeline for display only (no CAN data)."""
    if not isinstance(frames,list) or not 2<=len(frames)<=32:
        raise ValueError("Provide 2–32 preview keyframes")
    result=[]
    previous=-1
    for frame in frames:
        if not isinstance(frame,dict) or set(frame)!={"ms",*ANIMATION_CHANNELS}:
            raise ValueError("Invalid preview frame")
        ms=frame["ms"]
        if type(ms) is not int or not 0<=ms<=10000 or ms<=previous:
            raise ValueError("Keyframe times must increase within 0–10 seconds")
        for key in ANIMATION_CHANNELS:
            if type(frame[key]) not in (int,float) or not isfinite(frame[key]) or not 0<=frame[key]<=100:
                raise ValueError("Preview brightness must be 0–100 percent")
        previous=ms
        result.append(dict(frame))
    if result[0]["ms"]!=0 or any(result[-1][key]!=0 for key in ANIMATION_CHANNELS):
        raise ValueError("Preview begins at zero time and ends with all channels off")
    return {"schema":"opel-light-animation-preview-v1","frames":result,
            "interpolation":"linear_visual_only","write_enabled":False,"vehicle_compatible":False}

def sample(animation,ms):
    frames=preview(animation["frames"])["frames"]
    if type(ms) not in (int,float) or not isfinite(ms) or not 0<=ms<=frames[-1]["ms"]:
        raise ValueError("Time outside preview")
    for a,b in zip(frames,frames[1:]):
        if ms<=b["ms"]:
            f=(ms-a["ms"])/(b["ms"]-a["ms"])
            return {k:round(a[k]+(b[k]-a[k])*f,2) for k in ANIMATION_CHANNELS}
    return {k:frames[-1][k] for k in ANIMATION_CHANNELS}
