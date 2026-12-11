"""Local experience projects and source-linked BCM capability inventory.

No ECU writes, actuator operations, trigger listeners or generated bus messages.
An imported project is a design document; it cannot grant hardware permission.
"""
from copy import deepcopy
from . import multibrand as v, light_sequences as lights, personalization as p

SCHEMA="opel-experience-project-v1"
SOURCE="https://scandoc.online/last/0/56/33/3/25?lng=EN"
REFERENCES=(
    ("2014 BCM diagnostic function listing",SOURCE,"diagnostic_tool_listing","Insignia A MY2014"),
    ("2014 BCM XML listing","https://www.cameraloops.ru/files/file/37-bcm-xml-2014-opel-insignia-st-a20dte-manual/","file_listing","Insignia A MY2014"),
    ("2009–2012 BCM XML listing","https://www.cameraloops.ru/files/file/60-insignia-2009-12-bcm-xml/","file_listing","Insignia A MY2009–2012"),
    ("HappyLightShow","https://www.manualslib.com/manual/3174615/Ibs-Happylightshow.html","external_module","Insignia A accessory"),
)
SEPARATE=frozenset(("drl_l","drl_r","low_l","low_r","indicator_fl","indicator_fr","indicator_rl","indicator_rr","plate","interior"))
GROUPED=frozenset(("fog_l","fog_r"))
MODES=("OPC Experience","Night Edition","Comfort Mode","Show Mode","Custom")
TRIGGERS=("manual_preview","unlock_concept","lock_concept")
GOALS=("performance","eco","digital_speed","voltage","oil_life","welcome_lights","follow_me_home","welcome_animation","unlock_feedback","mirror_fold")
MODE_GOALS={
    "OPC Experience":["performance","digital_speed","voltage"],
    "Night Edition":["welcome_lights","follow_me_home"],
    "Comfort Mode":["welcome_lights","mirror_fold","digital_speed"],
    "Show Mode":["welcome_animation"],
    "Custom":[],
}

def capability_catalog(profile):
    v.verify_profile(profile)
    result=[]
    for key in lights.LAMPS:
        status="not_documented"
        source=None
        if profile["model"]=="Insignia A":
            if key in SEPARATE:
                status="separate_test_listed_MY2014"
                source=SOURCE
            elif key in GROUPED:
                status="group_test_listed_MY2014"
                source=SOURCE
        result.append({"channel":key,"status":status,"source":source,
                       "reference_year":2014 if source else None,
                       "target_verified":False,"write_enabled":False})
    return result

def build(profile,mode,sequence=None,trigger="manual_preview",goals=None):
    v.verify_profile(profile)
    if mode not in MODES or trigger not in TRIGGERS:
        raise ValueError("Invalid experience mode or conceptual trigger")
    if goals is None:
        goals=MODE_GOALS[mode]
    if not isinstance(goals,list) or len(goals)>len(GOALS) or any(not isinstance(x,str) or x not in GOALS for x in goals) or len(set(goals))!=len(goals):
        raise ValueError("Invalid feature wishes")
    sequence=lights.verify(sequence) if sequence is not None else None
    body={"schema":SCHEMA,"profile":deepcopy(profile),"mode":mode,
          "goals":[x for x in GOALS if x in goals],"sequence":sequence,
          "trigger_concept":trigger,"execution":"offline_only",
          "write_enabled":False,"vehicle_compatible":False}
    return {**body,"sha256":v.digest(body)}

def verify(project):
    if not isinstance(project,dict) or set(project)!={"schema","profile","mode","goals","sequence","trigger_concept","execution","write_enabled","vehicle_compatible","sha256"}:
        raise ValueError("Invalid experience project")
    if project["schema"]!=SCHEMA or project["execution"]!="offline_only" or project["write_enabled"] is not False or project["vehicle_compatible"] is not False:
        raise ValueError("Experience projects are offline only")
    clean=build(project["profile"],project["mode"],project["sequence"],project["trigger_concept"],project["goals"])
    if clean!=project:
        raise ValueError("Experience project integrity mismatch")
    return clean

def readiness(project):
    project=verify(project)
    profile=project["profile"]
    catalog={r["channel"]:r for r in capability_catalog(profile)}
    selected=set()
    if project["sequence"]:
        for step in project["sequence"]["steps"]:
            selected.update(step["lamps"])
    rows=[deepcopy(catalog[k]) for k in lights.LAMPS if k in selected]
    modules=sorted({p.CATALOG[k][0] for k in project["goals"]}|({"BCM"} if selected else set()))
    body={"schema":"opel-experience-readiness-v1","project_sha256":project["sha256"],
          "required_modules":modules,"channels":rows,
          "checks":[
            {"key":"vehicle_profile","status":"declared_only"},
            {"key":"design_integrity","status":"checked"},
            {"key":"physical_module_identity","status":"not_verified"},
            {"key":"firmware_definition","status":"missing"},
            {"key":"supported_write_and_recovery","status":"missing"},
            {"key":"trigger_support","status":"not_verified"},
          ],"write_enabled":False,"vehicle_compatible":False}
    return {**body,"sha256":v.digest(body)}

def from_tracks(tracks, slot_ms=500, repeat=1):
    """Convert a 16-lamp boolean time grid to the existing validated preview format."""
    if not isinstance(tracks,dict) or set(tracks)!=set(lights.LAMPS):
        raise ValueError("Provide all logical lamp tracks")
    if type(slot_ms) is not int or not 100<=slot_ms<=5000 or slot_ms%50:
        raise ValueError("Invalid slot duration")
    n=None
    for row in tracks.values():
        if not isinstance(row,list) or not 1<=len(row)<=lights.MAX_STEPS or any(type(x) is not bool for x in row):
            raise ValueError("Invalid boolean track")
        if n is None:
            n=len(row)
        elif len(row)!=n:
            raise ValueError("Track lengths differ")
    return lights.build([{"duration_ms":slot_ms,"lamps":[k for k in lights.LAMPS if tracks[k][i]]} for i in range(n)],repeat)
