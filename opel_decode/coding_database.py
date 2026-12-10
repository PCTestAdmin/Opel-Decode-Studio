"""Source-linked IPC research catalogue; all entries are unverified on target cars.
Read-only XML and recorded UDS response inspection. No programming payloads.
"""
import hashlib
import re
import xml.etree.ElementTree as ET
from collections import Counter

B="https://www.insignia-b-forum.de/forum/thread/2228-tacho-informationen-mit-gmprog-freischalten/"
A="https://www.scribd.com/document/1029129797/Manually-Activate-Some-of-the-Menus-and-Pocket-Gauges"
UHS_RESEARCH="https://www.cameraloops.ru/forums/topic/3426-a-basic-ipc-project-ive-been-toying-with/"
PROFILES=("Insignia A UDD","Insignia A UHS","Insignia B P16 IPC V3","Astra J 2014 IPC","Astra K UDD","UHS research (model unspecified)","Other Opel IPC")
# DID values are identifiers reported in public discussions, not byte offsets.
ENTRIES=(
 ("Insignia B P16 IPC V3","00A1","P_NG_PERFORMANCE_APPLICATION_ENABLE","Performance-Anwendung",B,"reported_activation"),
 ("Insignia B P16 IPC V3","00A3","P_PERFORMANCE_PAGE_PRESENT","Performance-Seite",B,"reported_activation"),
 ("Insignia B P16 IPC V3","00A3","P_GFORCE_MENU_PRESENT","G-Kraft-Anzeige",B,"reported_activation"),
 ("Insignia B P16 IPC V3","00A3","P_PERFORMANCE_TIMER_MENU_PRESENT","Performance-Timer",B,"reported_activation"),
 ("Insignia B P16 IPC V3","00A3","P_TRANSMISSIONFLUID_TEMP_MENU_PRESENT","Getriebeöltemperatur",B,"reported_activation"),
 ("Insignia B P16 IPC V3","00A3","DEF_RANGE_MENU_PRESENT","AdBlue-Restreichweite",B,"reported_activation"),
 ("Insignia B P16 IPC V3","00A3","P_CLOCK_PRESENT","Timer",B,"reported_activation"),
 ("Insignia B P16 IPC V3","00A3","P_ECO_AFE_BEST_MENU_PRESENT","ECO-Verbrauch",B,"reported_activation"),
 ("Insignia B P16 IPC V3","00A5","P_DHH_VARIANT","Designvariante",B,"reported_unsuccessful"),
 ("Insignia A UHS","00A3","P_BATTERY_MENU_PRESENT","Batteriespannung",A,"reported_xml_definition"),
 ("Insignia A UHS","00A5","P_DIC_OIL_TEMPERATURE_BAR_PRESENT","Öltemperatur",A,"reported_xml_definition"),
 ("Insignia A UHS","00A5","P_DIC_BOOST_PRESSURE_BAR_PRESENT","Ladedruckanzeige",A,"reported_xml_definition"),
 ("Insignia B P16 IPC V3","00A1","P_MAINTENANCE_DUE_MENU_PRESENT","Wartungsanzeige",B,"reported_untested"),
 ("Insignia B P16 IPC V3","00A1","P_NG_GFORCE_MENU_DEFAULT","G-Kraft-Standardanzeige",B,"reported_behavior"),
 ("UHS research (model unspecified)","00A1","P_AFE_STATISTICS_MENU_PRESENT","Verbrauchsstatistik",UHS_RESEARCH,"reported_xml_definition"),
 ("UHS research (model unspecified)","00A1","P_COMPASS_DISPLAY_MENU_PRESENT","Kompass",UHS_RESEARCH,"reported_xml_definition"),
 ("UHS research (model unspecified)","00A1","P_HUD_ROADSIGN_PAGE_ENABLE","HUD-Verkehrszeichenseite",UHS_RESEARCH,"reported_xml_definition"),
 ("Insignia A UHS","00A3","P_DIC_SPEED_CURVE_MENU_ENABLED","Navigationsbasierte Tempolimitanzeige",A,"reported_xml_definition"),
)
LIMIT=2*1024*1024
MAX_NODES=30000
MAX_MATCHES=3000
NAMES={r[2] for r in ENTRIES}
# GMPROG entry numbers are not byte or bit positions.
REPORTED_ENTRIES={"P_NG_PERFORMANCE_APPLICATION_ENABLE":"112","P_PERFORMANCE_PAGE_PRESENT":"036",
"P_GFORCE_MENU_PRESENT":"058","P_PERFORMANCE_TIMER_MENU_PRESENT":"038",
"P_TRANSMISSIONFLUID_TEMP_MENU_PRESENT":"009","DEF_RANGE_MENU_PRESENT":"018",
"P_CLOCK_PRESENT":"028","P_ECO_AFE_BEST_MENU_PRESENT":"044","P_DHH_VARIANT":"061–064",
"P_MAINTENANCE_DUE_MENU_PRESENT":"115","P_NG_GFORCE_MENU_DEFAULT":"094"}

def catalog(profile):
    if profile not in PROFILES:
        raise ValueError("Unknown IPC research profile")
    return [{"source_profile":p,"did":d,"parameter":n,"label":label,"source":url,
             "source_status":status,"profile_match":p==profile,
             "firmware_verified":False,"write_enabled":False,
             "hardware_id":None,"software_id":None,"calibration_id":None,
             "reported_entry":REPORTED_ENTRIES.get(n),
             "reported_year":2019 if p=="Insignia B P16 IPC V3" else None,
             "definition_evidence":"owner_report" if url==B else "reported_xml",
             "activation_evidence":status if url==B else "not_verified"}
            for p,d,n,label,url,status in ENTRIES]

def local(name):
    return name.rsplit("}",1)[-1]

def did_value(value):
    m=re.fullmatch(r"(?:DID|0x)?([0-9a-f]{4})",value.strip(),re.I)
    return m.group(1).upper() if m else None

def inspect_xml(data,profile):
    """Match exact names, explicit DID context, and direct values only.
    ConfigData, Interpretation and defaults are definition evidence, not readback.
    """
    refs={r["parameter"]:r for r in catalog(profile)}
    if not isinstance(data,bytes) or not 1<=len(data)<=LIMIT:
        raise ValueError("XML size limit exceeded")
    text=data.decode("utf-8-sig")
    if "\x00" in text or re.search(r"<!\s*(DOCTYPE|ENTITY)\b",text,re.I):
        raise ValueError("DTD, entities and NUL bytes forbidden")
    try:
        root=ET.fromstring(text)
    except ET.ParseError as exc:
        raise ValueError("Invalid XML") from exc
    rows=[]
    stack=[(root,(),False)]
    count=0
    while stack:
        node,inherited,definition=stack.pop()
        count+=1
        if count>MAX_NODES:
            raise ValueError("XML node limit exceeded")
        tag=local(node.tag)
        attrs={}
        for k,v in node.attrib.items():
            attrs.setdefault(local(k).lower(),[]).append(v)
        direct={}
        for child in node:
            if len(child)==0 and child.text and child.text.strip():
                direct.setdefault(local(child.tag).lower(),[]).append(child.text.strip())
        def values(keys):
            return [x for k in keys for x in attrs.get(k,[])+direct.get(k,[])]
        candidates=values(("did","dataidentifier","didname"))
        if tag.lower()=="modificationitem":
            candidates+=values(("idref",))
        if tag.lower() in ("did","dataidentifier"):
            candidates+=values(("id","name","identifier"))
        elif tag.lower().startswith("did"):
            candidates.append(tag)
        ds=[did_value(x) or "INVALID" for x in candidates]
        context=tuple(sorted(set(inherited)|{x for x in ds if x}))
        if tag.lower()=="modificationitem":
            definition=True
        definition=definition or tag.lower() in ("confdata","configdata","servicesection","interpretation","default","defaultvalue","definition","parameterdefinition")
        names=values(("name","id","parameter","parametername"))
        if tag in NAMES:
            names.append(tag)
        matched=sorted(set(names)&NAMES)
        vals=values(("value","currentvalue"))
        if tag in NAMES and node.text and node.text.strip():
            vals.append(node.text.strip())
        defaults=sorted(set(values(("paramdefaultvalue","defaultvalue","default"))))
        lengths=sorted(set(values(("bitlength",))))
        vals=sorted(set(vals))
        for name in matched:
            if len(rows)>=MAX_MATCHES:
                raise ValueError("Too many matching fields")
            r=refs[name]
            did_status="missing" if not context else "matches_source" if context==(r["did"],) else "conflict"
            state=("definition_only" if definition or defaults or lengths else "ambiguous" if len(matched)!=1 or len(vals)>1 else
                   "explicit_value" if len(vals)==1 else "no_explicit_value")
            rows.append({**r,"xml_node":count,"xml_dids":list(context),"did_status":did_status,
                         "raw_values":vals,"definition_defaults":defaults,"definition_bit_lengths":lengths,
                         "observation_status":state,"vehicle_state_verified":False})
        stack.extend((child,context,definition) for child in reversed(list(node)))
    occurrences=Counter(r["parameter"] for r in rows)
    for r in rows:
        r["occurrences"]=occurrences[r["parameter"]]
        if r["occurrences"]>1:
            r["observation_status"]="ambiguous"
    return {"schema":"ipc-research-xml-v1","target_profile":profile,
            "source_sha256":hashlib.sha256(data).hexdigest(),"matches":rows,
            "write_enabled":False,"note":"Explicit XML values are not authenticated ECU readback. Source/profile matches never establish firmware compatibility."}

def compare(before,after,profile):
    a,b=inspect_xml(before,profile),inspect_xml(after,profile)
    def group(report):
        return {r["parameter"]:r for r in report["matches"] if r["occurrences"]==1}
    x,y=group(a),group(b)
    names=sorted({r["parameter"] for r in a["matches"]+b["matches"]})
    rows=[]
    for n in names:
        old,new=x.get(n),y.get(n)
        comparable=bool(old and new and old["observation_status"]==new["observation_status"]=="explicit_value"
                        and old["did_status"]==new["did_status"]=="matches_source")
        av=old["raw_values"][0] if old and len(old["raw_values"])==1 else None
        bv=new["raw_values"][0] if new and len(new["raw_values"])==1 else None
        rows.append({"parameter":n,"before":av,"after":bv,
                     "status":"unresolved" if not comparable else "unchanged" if av==bv else "changed",
                     "original_reference":av if comparable and av!=bv else None,
                     "firmware_verified":False})
    return {"schema":"ipc-research-xml-diff-v1","target_profile":profile,
            "before_sha256":a["source_sha256"],"after_sha256":b["source_sha256"],
            "rows":rows,"write_enabled":False}

def inspect_response(payload,profile):
    """Inspect an already-recorded complete positive ReadDataByIdentifier response."""
    if not isinstance(payload,str) or len(payload)>8192:
        raise ValueError("Invalid response length")
    raw=bytes.fromhex(payload)
    if len(raw)<4 or raw[0]!=0x62:
        raise ValueError("Expected complete recorded 62 response")
    did=raw[1:3].hex().upper()
    return {"did":did,"data_hex":raw[3:].hex().upper(),"data_bytes":len(raw)-3,
            "data_sha256":hashlib.sha256(raw[3:]).hexdigest(),
            "name_hints":[r for r in catalog(profile) if r["did"]==did],
            "decoded_fields":None,"write_enabled":False}
