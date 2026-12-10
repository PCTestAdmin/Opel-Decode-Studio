"""Reference evidence and complete recorded DID block comparison. No vehicle I/O."""
import hashlib
from datetime import datetime, timezone
from . import coding_database as c, multibrand as v

ASTRA_SOURCE="https://www.cameraloops.ru/forums/topic/2685-astra-j-2014-ipc-calibration-needed/"
UDD_SOURCE="https://www.cameraloops.ru/files/category/14-ipc-files/"
VARIANT_SOURCE="https://www.fwlabs.co.uk/docs/guides/identifying-modules"
LOGO_SOURCE="https://www.cameraloops.ru/forums/topic/3698-hmi-logo/"
REFERENCE={
    "ECO":{"00A1":"6011F0FFFFFF7F0000000000","00A3":"3404060000E09701","00A5":"0989000080011210600B00000011000003"},
    "Performance":{"00A1":"0011F0FFFFFF7F0000000000","00A3":"200406000F401740","00A5":"0989000080011210600B00000011000003"},
}
VARIANTS=(
 {"profile":"Astra K UDD","reported_value":"06","label":"OPC","source":LOGO_SOURCE,"verified":False},
 {"profile":"UHS research (model unspecified)","reported_value":"04","label":"OPC","source":LOGO_SOURCE,"verified":False},
 {"profile":"UHS research (model unspecified)","reported_value":"05","label":"OPC Unlimited","source":LOGO_SOURCE,"verified":False},
)
SOURCES=(
 {"module":"IPC","scope":"MY16+ UDD family","identifier":"39094184.xml / 10009872","source":UDD_SOURCE,"status":"listing_only"},
 {"module":"IPC","scope":"Opel IPC RPO UDB/UDC/UDD/UHS","identifier":None,"source":VARIANT_SOURCE,"status":"variant_guide"},
 {"module":"BCM","scope":"Insignia A 2014 A20DTE","identifier":None,"source":"https://www.cameraloops.ru/files/file/37-bcm-xml-2014-opel-insignia-st-a20dte-manual/","status":"listing_only"},
 {"module":"BCM","scope":"Insignia A 2009–12","identifier":None,"source":"https://www.cameraloops.ru/files/file/60-insignia-2009-12-bcm-xml/","status":"listing_only"},
 {"module":"HMI","scope":"HMI 2.5 IO5 / IO6","identifier":"84156713 / 84156714","source":"https://www.cameraloops.ru/files/file/96-hmi-25-firmware-84156714-adds-apple-carplay-and-android-auto-for-european-hmi-25-module/page/3/","status":"reported_distinct_firmware"},
 {"module":"CAN","scope":"Astra H steering audio controls only","identifier":"206 (hex)","source":"https://github.com/megadrifter/Astra-H-Public","status":"historical_reference_not_SET_RES"},
 {"module":"CAN","scope":"Corsa D steering and illumination","identifier":None,"source":"https://github.com/ElKaPa/opel-can-swc-adapter","status":"historical_reference"},
 {"module":"Adapter","scope":"iCar Pro BLE / dashboard options","identifier":None,"source":"https://www.oplmonitor.eu/en/","status":"iCar Pro not listed for dashboard activation"},
)
SCHEMA="ipc-recorded-blocks-v1"
DIDS=("00A1","00A3","00A5")

def _text(x):
    if not isinstance(x,str) or not x.strip() or len(x)>128 or any(ord(a)<32 for a in x):
        raise ValueError("Invalid vehicle/module label")
    return x

def _blocks(payloads,profile):
    if not isinstance(payloads,list) or not 1<=len(payloads)<=3:
        raise ValueError("Provide 1–3 complete recorded positive responses")
    blocks={}
    for payload in payloads:
        r=c.inspect_response(payload,profile)
        did=r["did"]
        if did not in DIDS or did in blocks:
            raise ValueError("Unknown or duplicate DID")
        blocks[did]={"hex":r["data_hex"],"length":r["data_bytes"],"sha256":r["data_sha256"]}
    return blocks

def snapshot(profile,alias,hardware,software,payloads):
    c.catalog(profile)
    if profile=="UHS research (model unspecified)" or profile=="Other Opel IPC":
        raise ValueError("Choose concrete IPC research profile for observation")
    body={"schema":SCHEMA,"profile":profile,"alias":_text(alias),"hardware":_text(hardware),
          "software":_text(software),"captured_utc":datetime.now(timezone.utc).isoformat(),
          "blocks":_blocks(payloads,profile),"source":"user_supplied_recorded_response",
          "identity_verified":False,"write_enabled":False}
    return {**body,"sha256":v.digest(body)}

def verify(data):
    fields={"schema","profile","alias","hardware","software","captured_utc","blocks","source","identity_verified","write_enabled","sha256"}
    if not isinstance(data,dict) or set(data)!=fields or data["schema"]!=SCHEMA:
        raise ValueError("Invalid recorded-block snapshot")
    if data["source"]!="user_supplied_recorded_response" or data["identity_verified"] is not False or data["write_enabled"] is not False:
        raise ValueError("Invalid observation provenance")
    if data["sha256"]!=v.digest({k:x for k,x in data.items() if k!="sha256"}):
        raise ValueError("Snapshot integrity mismatch")
    if not isinstance(data["blocks"],dict) or not 1<=len(data["blocks"])<=3:
        raise ValueError("Invalid block inventory")
    for d,entry in data["blocks"].items():
        if d not in DIDS or not isinstance(entry,dict) or set(entry)!={"hex","length","sha256"} or not isinstance(entry["hex"],str) or len(entry["hex"])>8186:
            raise ValueError("Invalid block")
    check=snapshot(data["profile"],data["alias"],data["hardware"],data["software"],
                   ["62"+d+b["hex"] for d,b in data["blocks"].items()])
    if check["blocks"]!=data["blocks"]:
        raise ValueError("Invalid block fingerprint or encoding")
    if datetime.fromisoformat(data["captured_utc"]).tzinfo is None:
        raise ValueError("Missing timezone")
    return data

def _diff(a,b):
    rows=[]
    for d in DIDS:
        x,y=a.get(d),b.get(d)
        if x is None or y is None:
            rows.append({"did":d,"status":"missing","before_length":len(x) if x is not None else None,"after_length":len(y) if y is not None else None,"differences":[]})
            continue
        if len(x)!=len(y):
            rows.append({"did":d,"status":"length_mismatch","before_length":len(x),"after_length":len(y),"differences":[]})
            continue
        diffs=[{"offset":i,"before":f"{old:02X}","after":f"{new:02X}","xor":f"{old^new:02X}"} for i,(old,new) in enumerate(zip(x,y)) if old!=new]
        rows.append({"did":d,"status":"changed" if diffs else "unchanged","before_length":len(x),"after_length":len(y),"differences":diffs})
    return rows

def compare(before,after):
    a,b=verify(before),verify(after)
    if any(a[k]!=b[k] for k in ("profile","alias","hardware","software")):
        raise ValueError("Snapshot profile or identity labels differ")
    if datetime.fromisoformat(b["captured_utc"])<=datetime.fromisoformat(a["captured_utc"]):
        raise ValueError("After snapshot must be newer")
    return {"schema":"ipc-recorded-block-diff-v1","before_sha256":a["sha256"],"after_sha256":b["sha256"],
            "rows":_diff({k:bytes.fromhex(x["hex"]) for k,x in a["blocks"].items()},
                         {k:bytes.fromhex(x["hex"]) for k,x in b["blocks"].items()}),
            "identity_verified":False,"write_enabled":False,"note":"Byte differences only. No parameter attribution or rollback payload."}

def reference_comparison(profile):
    if profile!="Astra J 2014 IPC":
        raise ValueError("Astra J references cannot be applied to another profile")
    return {"schema":"ipc-published-default-comparison-v1","source":ASTRA_SOURCE,"profile":profile,
            "source_type":"published_xml_defaults_not_vehicle_readback",
            "rows":_diff(*({k:bytes.fromhex(x) for k,x in REFERENCE[name].items()} for name in ("ECO","Performance"))),
            "write_enabled":False}
