"""Opel-only vehicle profile and generic SAE J1979 CAN health report.
No manufacturer coding definitions or automatic ECU discovery.
"""
import asyncio
import hashlib
import json
from . import diagnostics, vgate_ble, workshop

BRANDS=("Opel",)
MODELS=("Insignia A","Insignia B","Astra F","Astra G","Astra H","Astra J","Astra K","Astra L",
        "Corsa B","Corsa C","Corsa D","Corsa E","Corsa F","Vectra B","Vectra C","Signum",
        "Zafira A","Zafira B","Zafira C","Zafira Life","Meriva A","Meriva B","Mokka A","Mokka B",
        "Crossland","Grandland A","Grandland B","Frontera","Adam","Karl","Agila A","Agila B",
        "Antara","Cascada","Combo","Vivaro","Movano","Ampera","Ampera-e","Sonstiger Opel")
SCHEMA="vehicle-profile-v1"
REPORT_SCHEMA="generic-obd-health-v1"
MAX_FILE=1024*1024

def digest(data):
    return hashlib.sha256(json.dumps(data,sort_keys=True,ensure_ascii=False,separators=(",",":"),allow_nan=False).encode()).hexdigest()

def make_profile(brand,model,year,powertrain,alias,endpoint=0x7e0,rate=500):
    body={"schema":SCHEMA,"brand":brand,"model":model,"year":year,"powertrain":powertrain,
          "alias":alias,"endpoint":endpoint,"rate":rate,"oem_coding_verified":False}
    result={**body,"sha256":digest(body)}
    return verify_profile(result)

def verify_profile(data):
    if not isinstance(data,dict) or set(data)!={"schema","brand","model","year","powertrain","alias","endpoint","rate","oem_coding_verified","sha256"}:
        raise ValueError("Invalid vehicle profile schema")
    if data["schema"]!=SCHEMA or data["oem_coding_verified"] is not False:
        raise ValueError("Unsupported profile")
    if data["sha256"]!=digest({k:v for k,v in data.items() if k!="sha256"}):
        raise ValueError("Vehicle profile integrity mismatch")
    if data["brand"] not in BRANDS or data["powertrain"] not in ("petrol","diesel","hybrid","electric","other"):
        raise ValueError("Unknown brand or powertrain")
    if data["model"] not in MODELS:
        raise ValueError("Select an Opel model from the catalogue")
    for field in ("model","alias"):
        v=data[field]
        if not isinstance(v,str) or not 1<=len(v.strip())<=64 or len(v)>64 or any(ord(x)<32 for x in v):
            raise ValueError("Invalid model or private alias")
    if type(data["year"]) is not int or not 1980<=data["year"]<=2100:
        raise ValueError("Invalid model year")
    if type(data["endpoint"]) is not int or not 0x7e0<=data["endpoint"]<=0x7e7 or data["rate"] not in (250,500):
        raise ValueError("Only confirmed standard physical CAN OBD endpoints supported")
    return data

def loads(raw):
    if not isinstance(raw,bytes) or not 1<=len(raw)<=MAX_FILE:
        raise ValueError("Invalid JSON file size")
    def pairs(items):
        d={}
        for k,v in items:
            if k in d:
                raise ValueError("Duplicate JSON key")
            d[k]=v
        return d
    return json.loads(raw,object_pairs_hook=pairs)

SPARK={0:"catalyst",1:"heated_catalyst",2:"evap",3:"secondary_air",4:"ac_refrigerant",5:"oxygen_sensor",6:"oxygen_sensor_heater",7:"egr_vvt"}
DIESEL={0:"nmhc_catalyst",1:"nox_scr",3:"boost_pressure",5:"exhaust_gas_sensor",6:"pm_filter",7:"egr_vvt"}
def readiness(payload):
    if len(payload)!=6 or payload[:2]!=b"\x41\x01":
        raise ValueError("Readiness response mismatch")
    a,b,c,d=payload[2:]
    compression=bool(b&8)
    def row(name,support,incomplete):
        return {"monitor":name,"status":"not_supported" if not support else "incomplete" if incomplete else "complete"}
    monitors=[row(name,b&(1<<i),b&(1<<(i+4))) for i,name in enumerate(("misfire","fuel_system","components"))]
    monitors += [row(name,c&(1<<i),d&(1<<i)) for i,name in (DIESEL if compression else SPARK).items()]
    return {"mil_on":bool(a&128),"confirmed_dtc_count":a&127,"ignition":"compression" if compression else "spark","monitors":monitors,"raw":payload.hex().upper()}

def dtcs(payload,mode):
    if mode not in (3,7,10) or not payload or payload[0]!=mode+0x40:
        raise ValueError("DTC service mismatch")
    return diagnostics.decode(payload)["codes"]

def report(profile,records):
    """Parse complete payloads only; missing responses never mean zero codes."""
    profile=verify_profile(profile)
    if not isinstance(records,dict) or set(records)-{"0100","0120","0140","0101","03","07","0A"}:
        raise ValueError("Unsupported report service")
    if any(not isinstance(v,str) or not 1<=len(v)<=8192 for v in records.values()):
        raise ValueError("Invalid response payload")
    supported=set()
    queried=[]
    issues=[]
    for base in workshop.BLOCKS:
        key=f"01{base:02X}"
        if key not in records:
            break
        if base and base not in supported:
            raise ValueError("Bitmap continuation not advertised")
        supported.update(workshop.supported_block(bytes.fromhex(records[key]),base))
        queried.append(key)
    if any(k in records and k not in queried for k in ("0100","0120","0140")):
        raise ValueError("Noncontiguous PID bitmaps")
    ready=readiness(bytes.fromhex(records["0101"])) if "0101" in records else None
    codes={name:dtcs(bytes.fromhex(records[key]),mode) if key in records else None
           for key,name,mode in (("03","stored",3),("07","pending",7),("0A","permanent",10))}
    if ready and codes["stored"] is not None and ready["confirmed_dtc_count"]!=len(codes["stored"]):
        issues.append("Readiness DTC count differs from returned stored codes; investigate response scope")
    return {"schema":REPORT_SCHEMA,"profile":profile,"records":dict(records),
            "queried_bitmaps":queried,"advertised_pids":[f"{x:02X}" for x in sorted(supported)],
            "readiness":ready,"codes":codes,"issues":issues,"write_enabled":False,
            "note":"One selected emissions OBD endpoint only. Missing data is unknown; not a full vehicle scan or OEM coding profile."}

def compare(a,b):
    if not isinstance(a,dict) or not isinstance(b,dict) or a.get("schema")!=REPORT_SCHEMA or b.get("schema")!=REPORT_SCHEMA:
        raise ValueError("Expected generic OBD reports")
    # Recompute interpreted fields from raw records; ignore supplied derived data.
    a,b=report(a["profile"],a["records"]),report(b["profile"],b["records"])
    if a["profile"]["sha256"]!=b["profile"]["sha256"]:
        raise ValueError("Vehicle profile or endpoint mismatch")
    changes={}
    for key in ("stored","pending","permanent"):
        x,y=a["codes"][key],b["codes"][key]
        changes[key]=None if x is None or y is None else {"added":sorted(set(y)-set(x)),"removed":sorted(set(x)-set(y)),"shared":sorted(set(x)&set(y))}
    x,y=a["readiness"],b["readiness"]
    monitors=[]
    if x and y:
        if x["ignition"]!=y["ignition"]:
            raise ValueError("Readiness ignition type differs")
        old={r["monitor"]:r["status"] for r in x["monitors"]}
        monitors=[{"monitor":r["monitor"],"before":old[r["monitor"]],"after":r["status"]} for r in y["monitors"]]
    return {"profile_sha256":a["profile"]["sha256"],"code_changes":changes,"readiness_changes":monitors,
            "mil_before":x["mil_on"] if x else None,"mil_after":y["mil_on"] if y else None,"write_enabled":False}

async def scan(session,profile):
    p=verify_profile(profile)
    if p["powertrain"]=="electric":
        raise ValueError("Battery-electric OEM diagnostics are not supported")
    tx=f'{p["endpoint"]:03X}'
    rx=f'{p["endpoint"]+8:03X}'
    for cmd in ("ATD","ATE0","ATL0","ATS1","ATH1","ATD0","ATCAF1","ATCFC1",
                "ATTP"+("6" if p["rate"]==500 else "8"),"ATSH"+tx,"ATCRA"+rx):
        await session._ok(cmd)
    records={}
    supported=set()
    issues=[]
    async def request(cmd):
        raw=await session._command(cmd,timeout=3)
        data=vgate_ble.decode_response(raw,cmd,rx)
        if data is None:
            issues.append("No data: "+cmd)
            return None
        # A negative or unrelated response never becomes a positive record.
        if data[:1]==b"\x7f":
            raise ValueError("Negative response; scan stopped: "+cmd)
        return data
    try:
        for base in workshop.BLOCKS:
            if base and base not in supported:
                break
            key=f"01{base:02X}"
            data=await request(key)
            if data is None:
                break
            supported.update(workshop.supported_block(data,base))
            records[key]=data.hex().upper()
            await asyncio.sleep(.15)
        if 1 in supported:
            data=await request("0101")
            if data is not None:
                readiness(data)
                records["0101"]=data.hex().upper()
        if "0100" in records:
            for cmd,mode in (("03",3),("07",7),("0A",10)):
                await asyncio.sleep(.15)
                data=await request(cmd)
                if data is not None:
                    dtcs(data,mode)
                    records[cmd]=data.hex().upper()
    except (ValueError,OSError,TimeoutError) as exc:
        issues.append(str(exc))
    result=report(p,records)
    result["issues"]+=issues
    return result
