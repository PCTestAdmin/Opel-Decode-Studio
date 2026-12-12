"""Independent OPL-inspired read-only diagnostic functions.
No proprietary OPL code, security bypass, output control or ECU writes.
"""
import re
from datetime import datetime, timezone
from . import multibrand as v, diagnostics, customizer, personalization as p

OPL="https://www.oplmonitor.eu/en/"
PID_SOURCE="https://www.dashlogic.com/docs/technical/obdii_pids"
CATALOG=(
("dpf","ECM","DPF-Monitor","DPF monitor","standard_read","SAE mode 01; availability must be advertised"),
("dtc","ALL","Steuergeräte-Fehlerspeicher","Module fault memory","documented_endpoint_read","UDS 19/02; no automatic discovery"),
("vin","ECM","FIN-Fahrzeugerkennung","VIN vehicle recognition","existing_profile_only","No VIN decoding database"),
("dashboard","IPC","Bordcomputer-Optionen","Dashboard options","existing_research","UDD/UHS/UDC/UDB; no verified writes"),
("camera","HMI","Rückfahrkamera","Rear view camera","offline_plan","IO5/IO6 HMI 2.5; older UCU/UCW separately"),
("touchpad","HMI","Touchpad","Touchpad","offline_plan","IO5/IO6 HMI 2.5; hardware required"),
("theme","HMI","Anzeigedesign","Display theme","offline_plan","IO5/IO6 HMI 2.5"),
("startup_logo","HMI","Startlogo / Animation","Startup logo / animation","offline_plan","IO5/IO6 HMI 2.5"),
("languages","HMI","Anzeigesprachen","Display languages","offline_plan","IO5/IO6 HMI 2.5"),
("windows","BCM","Fensterbedienung","Window control","reference_only","No physical actuator support"),
("oil_life","ECM","Ölservice","Oil service","manual_record","Record only; no reset command"),
("radio_pairing","HMI","Radio-/HMI-Ersatz","Radio/HMI replacement","authorized_service_only","No theft protection bypass"),
("vehicle_access","BCM","Fahrzeugzugang","Vehicle access","not_implemented","No remote lock/deadlock operations"),
("video_motion","HMI","Video während der Fahrt","Video in motion","not_implemented","No driving lockout changes"),
)
MODULES=("ECM","TCM","BCM","IPC","HMI","DDM","PDM","HVAC","ABS","SRS","OTHER")
DPF_PIDS=(0x7A,0x7B,0x7C,0x8B)
BITMAPS=(0,32,64,96,128)

def catalog():
    return [{"feature":k,"module":m,"de":de,"en":en,"status":s,"scope":scope,"source":OPL,"write_enabled":False} for k,m,de,en,s,scope in CATALOG]

def _raw(value):
    if not isinstance(value,str) or not re.fullmatch(r"[0-9a-fA-F \t]{2,8192}",value):
        raise ValueError("Expected bounded hexadecimal response")
    return bytes.fromhex(value)

def decode_dpf(payload):
    if not isinstance(payload,bytes) or len(payload)<3 or payload[0]!=0x41 or payload[1] not in DPF_PIDS:
        raise ValueError("Expected complete positive DPF PID response")
    pid=payload[1]; a=payload[2:]
    if len(a)!=(9 if pid==0x7C else 7):
        raise ValueError("DPF response length mismatch")
    rows=[]
    def add(key,bit,value,unit):
        rows.append({"signal":key,"value":value if a[0]&(1<<bit) else None,"unit":unit,"supported":bool(a[0]&(1<<bit))})
    def u(i,signed=False):
        return int.from_bytes(a[i:i+2],"big",signed=signed)
    if pid in (0x7A,0x7B):
        bank=1 if pid==0x7A else 2
        for bit,name in enumerate(("delta","inlet","outlet")):
            add(f"bank{bank}_{name}_pressure",bit,u(1+2*bit,bit==0)/100,"kPa")
    elif pid==0x7C:
        for bit,name in enumerate(("bank1_inlet_temperature","bank1_outlet_temperature","bank2_inlet_temperature","bank2_outlet_temperature")):
            add(name,bit,u(1+2*bit)/10-40,"°C")
    else:
        add("regeneration_in_progress",0,bool(a[1]&1),"bool")
        add("regeneration_type",1,"active" if a[1]&2 else "passive","")
        add("normalized_regeneration_trigger",4,round(a[2]*100/255,2),"%")
        add("average_regeneration_interval",5,u(3),"min")
        add("average_regeneration_distance",6,u(5),"km")
    return {"pid":f"{pid:02X}","raw":payload.hex().upper(),"signals":rows,"source":PID_SOURCE,
            "write_enabled":False,"note":"Normalized trigger is not necessarily soot load; average distance is not distance since last regeneration."}

def bitmap(payload,base):
    if base not in BITMAPS or not isinstance(payload,bytes) or len(payload)!=6 or payload[:2]!=bytes((0x41,base)):
        raise ValueError("PID bitmap response mismatch")
    bits=int.from_bytes(payload[2:],"big")
    return {base+i for i in range(1,33) if bits&(1<<(32-i))}

def _request(transport,request):
    if transport.send(request)!=len(request):
        raise OSError("Incomplete read request")
    data=transport.recv(4096)
    if not isinstance(data,bytes) or not 1<=len(data)<=4095:
        raise OSError("Missing or oversized response")
    return data

def collect_dpf(transport,rounds=1):
    """Standard OBD only; query advertised continuation and DPF PIDs."""
    if type(rounds) is not int or not 1<=rounds<=5:
        raise ValueError("Choose 1–5 rounds")
    supported=set(); queried=[]; samples=[]
    for base in BITMAPS:
        if base and base not in supported:
            break
        supported.update(bitmap(_request(transport,bytes((1,base))),base))
        queried.append(f"{base:02X}")
    active=[pid for pid in DPF_PIDS if pid in supported]
    for i in range(rounds):
        for pid in active:
            data=_request(transport,bytes((1,pid)))
            if data[:2]!=bytes((0x41,pid)):
                raise ValueError("Unexpected or negative DPF response; stopped")
            samples.append({"round":i+1,**decode_dpf(data)})
    return {"schema":"opel-standard-dpf-v1","source_kind":"standard_obd_read","queried_bitmaps":queried,
            "advertised_dpf_pids":[f"{x:02X}" for x in active],"samples":samples,
            "captured_utc":datetime.now(timezone.utc).isoformat(),"write_enabled":False}

def read_dpf(interface,confirmed=False,rounds=1):
    if confirmed is not True:
        raise PermissionError("Confirm documented standard engine endpoint and safely parked vehicle")
    if type(rounds) is not int or not 1<=rounds<=5:
        raise ValueError("Choose 1–5 rounds")
    with customizer.open_transport(interface,"7E8","7E0") as tr:
        return collect_dpf(tr,rounds)

def dtc_record(module,response):
    if module not in MODULES:
        raise ValueError("Unknown module label")
    data=_raw(response)
    if data[:2]!=b"\x59\x02":
        raise ValueError("Expected complete positive UDS 59 02 response; negative/missing is not zero faults")
    decoded=diagnostics.decode(data)
    if decoded["type"]!="uds_dtc":
        raise ValueError("Unexpected diagnostic response")
    records=decoded["records"]
    if len({r["raw_dtc"] for r in records})!=len(records):
        raise ValueError("Duplicate DTC records")
    return {"module":module,"availability":decoded["availability"],"records":records,
            "count":len(records),"raw":data.hex().upper(),"scope":"reported UDS status-mask response only",
            "identity_verified":False,"write_enabled":False}

def module_report(profile,responses):
    v.verify_profile(profile)
    if not isinstance(responses,dict) or not 1<=len(responses)<=len(MODULES):
        raise ValueError("Provide 1–11 module responses")
    rows=[dtc_record(k,x) for k,x in responses.items()]
    body={"schema":"opel-module-dtc-report-v1","profile":profile,
          "modules":rows,"not_reported":[k for k in MODULES if k not in responses],
          "origin":"user_supplied_responses","captured_utc":datetime.now(timezone.utc).isoformat(),"write_enabled":False}
    return {**body,"sha256":v.digest(body)}

def read_module_dtc(module,interface,rx,tx,confirmed=False):
    if confirmed is not True:
        raise PermissionError("Confirm documented physical module endpoint, UDS service support and parked vehicle")
    if module not in MODULES:
        raise ValueError("Unknown module label")
    with customizer.open_transport(interface,rx,tx) as tr:
        result=dtc_record(module,_request(tr,b"\x19\x02\xFF").hex())
    return {**result,"origin":"documented_endpoint_read","endpoint":{"interface":interface,"rx":rx,"tx":tx},
            "captured_utc":datetime.now(timezone.utc).isoformat()}

HMI_FEATURES=("rear_camera","touchpad","theme","startup_logo","languages")
def hmi_plan(backup,desired,rpo,hardware_family,installed_confirmed=False):
    """Use only previously observed choices; never manufacture a write payload."""
    obs,_=p.open_backup(backup)
    if obs["module"]!="HMI" or rpo not in ("IO5","IO6") or hardware_family!="HMI 2.5" or installed_confirmed is not True:
        raise ValueError("Documented HMI 2.5 IO5/IO6 and installed hardware confirmation required")
    if not isinstance(desired,dict) or not desired:
        raise ValueError("Select observed HMI options")
    lookup={r["parameter"]:r for r in obs["records"]}
    if any(k not in lookup or lookup[k]["feature"] not in HMI_FEATURES for k in desired):
        raise ValueError("Only named supported HMI research options")
    order=p.plan(backup,desired)
    return {**order,"rpo_user_declared":rpo,"family_user_declared":hardware_family,"source":OPL,"write_enabled":False}

def oil_service(profile,date,odometer_km,oil_changed):
    v.verify_profile(profile)
    if oil_changed is not True:
        raise ValueError("Confirm actual oil service completed")
    if not isinstance(date,str) or not re.fullmatch(r"\d{4}-\d{2}-\d{2}",date):
        raise ValueError("Date must use YYYY-MM-DD")
    day=datetime.fromisoformat(date).date()
    if day>datetime.now(timezone.utc).date():
        raise ValueError("Service date cannot be in future")
    if type(odometer_km) is not int or not 0<=odometer_km<=2000000:
        raise ValueError("Invalid observed mileage")
    body={"schema":"opel-oil-service-record-v1","profile_sha256":profile["sha256"],
          "date":date,"observed_odometer_km":odometer_km,"oil_changed_user_declared":True,
          "reset_performed":False,"write_enabled":False}
    return {**body,"sha256":v.digest(body)}
