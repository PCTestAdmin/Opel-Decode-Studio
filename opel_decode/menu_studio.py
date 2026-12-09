"""Offline inspection of explicitly named IPC display parameters.

No bit-offset inference, no ECU traffic, no XML rewriting or flash-file output.
Names found in other GM variants are discovery hints, not verified UDD mappings.
"""
import hashlib
import re
import xml.etree.ElementTree as ET
from . import customizer

LIMIT=2*1024*1024
SOURCES={
    "opl":"https://www.oplmonitor.eu/en/",
    "facelift":"https://opelbordcomputer.de/insignia_a.php",
    "other_generation":"https://www.insignia-b-forum.de/forum/thread/2228-tacho-informationen-mit-gmprog-freischalten/",
}
# Exact names documented on an Insignia B discussion: discovery only.
HINTS={
    "P_NG_PERFORMANCE_APPLICATION_ENABLE":"performance",
    "P_PERFORMANCE_TIMER_MENU_PRESENT":"performance_timer",
    "P_TRANSMISSIONFLUID_TEMP_MENU_PRESENT":"transmission_temperature",
}
CATALOG={
    "performance":("OPC / Performance-Menü","Performance","Softwareabhängig"),
    "performance_timer":("Performance-Timer","Performance","Verfügbarkeit im UDD unbekannt"),
    "opc_gauges":("OPC-Zusatzinstrumente","Performance","Layout und Sensoren abhängig"),
    "boost":("Ladedruckanzeige","Performance","Sensor/Signal und Firmware prüfen"),
    "oil_pressure":("Öldruck","Performance","Sensor/Signal und Firmware prüfen"),
    "oil_temperature":("Öltemperatur","Performance","Bei Diesel laut Anbieter oft nicht korrekt"),
    "transmission_temperature":("Getriebeöltemperatur","Performance","Getriebe und Firmware abhängig"),
    "g_force":("G-Kraft-Anzeige","Performance","Ausstattungsabhängig"),
    "lap_timer":("Rundentimer","Performance","Verfügbarkeit im UDD unbekannt"),
    "eco":("ECO-Menü","ECO","Softwareabhängig"),
    "eco_index":("ECO-Index","ECO","Softwareabhängig"),
    "eco_consumers":("ECO-Verbraucherliste","ECO","Softwareabhängig"),
    "eco_history":("ECO-Verbrauchshistorie","ECO","Softwareabhängig"),
    "digital_speed":("Digitale Geschwindigkeit","Bordcomputer","Softwareabhängig"),
    "trip_a":("Trip A","Bordcomputer","Softwareabhängig"),
    "trip_b":("Trip B","Bordcomputer","Softwareabhängig"),
    "battery_voltage":("Batteriespannung","Bordcomputer","Signal und Firmware prüfen"),
    "adblue_level":("AdBlue-Füllstand","Bordcomputer","Nur mit AdBlue-System"),
    "adblue_range":("AdBlue-Restreichweite","Bordcomputer","Nur mit AdBlue-System"),
    "opc_theme":("OPC-Design","Design","Kein Nachweis für dieses UDD"),
    "buick_theme":("Buick-Design","Design","Kein Nachweis für dieses UDD"),
}
STATES=("enabled","disabled","unknown","conflict")

def local(tag):
    return tag.rsplit("}",1)[-1].lower()

def bool_state(value):
    v=value.strip().lower()
    if v in ("1","true","enabled","on","yes"):
        return "enabled"
    if v in ("0","false","disabled","off","no"):
        return "disabled"
    return "unknown"

def inspect_xml(data):
    """Recognize exact named fields in attributes or direct Name/Value children.
    Only explicit current values, not defaults or descriptions, are considered.
    """
    if not isinstance(data,bytes) or not 1<=len(data)<=LIMIT:
        raise ValueError("XML must contain 1 byte to 2 MiB")
    try:
        text=data.decode("utf-8-sig")
    except UnicodeError as e:
        raise ValueError("Only UTF-8 XML is supported") from e
    if "\x00" in text or re.search(r"<!\s*(DOCTYPE|ENTITY)\b",text,re.I):
        raise ValueError("DTD, entities and NUL bytes are not permitted")
    try:
        root=ET.fromstring(text)
    except ET.ParseError as e:
        raise ValueError("Invalid XML") from e
    rows=[]
    for n,node in enumerate(root.iter(),1):
        if n>30000:
            raise ValueError("XML node limit exceeded")
        attrs={local(k):v for k,v in node.attrib.items()}
        children={}
        for child in node:
            if len(child)==0 and child.text:
                children.setdefault(local(child.tag),[]).append(child.text.strip())
        names=[attrs[k] for k in ("name","id","parameter") if k in attrs]
        names += [v for k in ("name","id","parameter") for v in children.get(k,[])]
        if node.tag.rsplit("}",1)[-1] in HINTS:
            names.append(node.tag.rsplit("}",1)[-1])
        matched=set(names)&set(HINTS)
        if not matched:
            continue
        vals=[attrs[k] for k in ("currentvalue","value") if k in attrs]
        vals += [v for k in ("currentvalue","value") for v in children.get(k,[])]
        if node.tag.rsplit("}",1)[-1] in HINTS and node.text and node.text.strip():
            vals.append(node.text.strip())
        states={bool_state(v) for v in vals}
        state="unknown" if not states else next(iter(states)) if len(states)==1 else "conflict"
        for name in sorted(matched):
            rows.append({"parameter":name,"feature":HINTS[name],"node":n,"state":state,"raw_values":sorted(set(vals)),
                         "mapping":"Other GM generation; not verified for UDD"})
    summary={}
    for feature in set(r["feature"] for r in rows):
        states={r["state"] for r in rows if r["feature"]==feature}
        summary[feature]=next(iter(states)) if len(states)==1 else "conflict"
    return {"schema":"ipc-named-xml-inspection-v1","sha256":hashlib.sha256(data).hexdigest(),
            "matches":rows,"states":summary,"write_enabled":False,
            "note":"Named-field hints only; no proof of current vehicle state, firmware layout or compatibility."}

def plan(observed, requested, identity=None):
    if not isinstance(observed,dict) or any(k not in CATALOG or v not in STATES for k,v in observed.items()):
        raise ValueError("Invalid observed menu states")
    if not isinstance(requested,dict) or any(k not in CATALOG or type(v) is not bool for k,v in requested.items()):
        raise ValueError("Invalid requested menu states")
    fingerprint=customizer.inventory(identity) if identity is not None else {}
    rows=[]
    for key,desired in requested.items():
        old=observed.get(key,"unknown")
        new="enabled" if desired else "disabled"
        action="no change indicated" if old==new else "confirm existing state" if old in ("unknown","conflict") else "requested change"
        rows.append({"feature":key,"label":CATALOG[key][0],"observed":old,"desired":new,
                     "action":action,"compatibility":"unverified"})
    return {"schema":"udd-menu-work-order-v1","target":dict(customizer.TARGET),
            "identification_sha256":identity.get("sha256") if identity else None,
            "identity":fingerprint,"changes":rows,"write_enabled":False,
            "blockers":["No verified 2017 UDD parameter map","No validated complete configuration backup/recovery",
                        "iCar Pro not listed for OPL dashboard activation"],
            "note":"Human-readable service work order, not a coding file. All observations must be independently verified."}
