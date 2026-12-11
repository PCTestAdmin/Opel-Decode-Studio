"""IPC configuration evidence: independent XML, build/RPO and identity sources.

The neutral rule format is deliberately NOT a GM SPS schema. OEM XML is inventoried,
not executed. A matching identity declaration is not a verified write definition.
No vehicle commands or configuration payloads are generated here.
"""
import hashlib
import re
import xml.etree.ElementTree as ET
from . import coding_database as c, customizer, ipc_live_baseline as baseline, multibrand as v

REFERENCES=(
    {"identifier":"39094184","setup":"10009872","profile":"Astra K UDD",
     "scope":"MY16+ UDD / Delta II-D2xx; cross-platform applicability unproven",
     "grade":"D","kind":"file_listing","source":"https://www.cameraloops.ru/files/category/14-ipc-files/"},
    {"identifier":"39105368","base_part":"39077980","profile":"Astra K UDD",
     "scope":"Reported Astra K IPC, SW 41.1d 08/16; not an Insignia A match",
     "grade":"D","kind":"reported_identification","source":"https://autochipas.lt/dfs-files/39105368"},
    {"identifier":"23193607","calibrations":["22922107","23189177"],"profile":"Insignia A UDD",
     "scope":"MY2014 owner-reported UDD part and calibration IDs, no verified configuration layout",
     "grade":"C","kind":"owner_report","source":"https://www.cameraloops.ru/forums/topic/2088-insignia-a-udd-ipc-astra-j-bcm-calibrations/"},
    {"identifier":"2014 Insignia ST A20DTE","profile":"Other Opel IPC",
     "scope":"13.63 kB IPC XML listing; contents/license not verified, reported incompatible with a 2015 car",
     "grade":"C","kind":"file_listing","source":"https://www.cameraloops.ru/files/file/36-ipc-xml-2014-opel-insignia-st-a20dte-manual/"},
)
ADAPTERS=(
    {"adapter":"Vgate iCar Pro BLE","documented_scope":"Standard OBD-II CAN; UDD configuration unconfirmed",
     "ods_write_verified":False,"source":"https://www.vgatemall.com/"},
    {"adapter":"vLinker MC / OBDLink MX+","documented_scope":"OPL Monitor dashboard-option support; not an ODS write backend",
     "ods_write_verified":False,"source":"https://www.oplmonitor.eu/en/"},
    {"adapter":"Linux SocketCAN","documented_scope":"Explicitly documented physical ISO-TP read endpoint only",
     "ods_write_verified":False,"source":"https://can-isotp.readthedocs.io/en/latest/"},
)
NAME=re.compile(r"[A-Za-z_][A-Za-z0-9_.-]{0,127}\Z")
RPO=re.compile(r"[A-Z0-9]{3}\Z")
IDENTITY_KEYS=("F188","F189","F191")
NEUTRAL="ipc-definition"
MAX_FIELDS=3000

def _xml(raw, limit=c.LIMIT):
    if not isinstance(raw,bytes) or not 1<=len(raw)<=limit:
        raise ValueError("Invalid XML size")
    # UTF-8/UTF-16 with BOM only; disallow DTD and entities before parsing.
    text=raw.decode("utf-16" if raw.startswith((b"\xff\xfe",b"\xfe\xff")) else "utf-8-sig")
    if "\x00" in text or re.search(r"<!\s*(DOCTYPE|ENTITY)\b",text,re.I):
        raise ValueError("DTD, entities and NUL bytes forbidden")
    try:
        root=ET.fromstring(text)
    except ET.ParseError as exc:
        raise ValueError("Invalid XML") from exc
    n=0
    stack=[(root,0)]
    while stack:
        node,depth=stack.pop()
        n+=1
        if n>c.MAX_NODES or depth>64:
            raise ValueError("XML complexity limit exceeded")
        stack.extend((child,depth+1) for child in node)
    return root

def _tag(node):
    return c.local(node.tag).lower()

def _direct(node):
    out={}
    for key,value in node.attrib.items():
        out.setdefault(c.local(key).lower(),[]).append(value.strip())
    for child in node:
        if len(child)==0 and child.text and child.text.strip():
            out.setdefault(_tag(child),[]).append(child.text.strip())
    return out

def _values(data,*keys):
    vals=sorted(set(x for key in keys for x in data.get(key,[]) if x))
    if len(vals)>64 or any(len(x)>256 for x in vals):
        raise ValueError("Definition metadata exceeds bounds")
    return vals

def _code_list(text):
    if not isinstance(text,str) or len(text)>8192:
        raise ValueError("Invalid RPO text")
    tokens=[x.upper() for x in re.split(r"[\s,;]+",text.strip()) if x]
    if len(tokens)>512 or any(not RPO.fullmatch(x) for x in tokens):
        raise ValueError("Expected explicit three-character RPO codes, not a VIN or free text")
    return sorted(set(tokens))

def import_rpos(raw):
    """Import explicit RPO-only text or XML RPO elements. No opaque BLD decoding."""
    if not isinstance(raw,bytes) or not 1<=len(raw)<=131072:
        raise ValueError("Invalid RPO input size")
    text=raw.decode("utf-16" if raw.startswith((b"\xff\xfe",b"\xfe\xff")) else "utf-8-sig")
    if text.lstrip().startswith("<"):
        root=_xml(raw,131072)
        if _tag(root) not in ("buildrecord","rpos","rpolist"):
            raise ValueError("Unsupported build-record XML root")
        codes=[]
        for node in root.iter():
            if _tag(node) not in ("rpo","rpocode"):
                continue
            values=_values(_direct(node),"code","value","rpocode")
            if node.text and node.text.strip():
                values.append(node.text.strip())
            values=sorted(set(values))
            if len(values)!=1 or not RPO.fullmatch(values[0].upper()):
                raise ValueError("Ambiguous RPO element")
            codes.append(values[0].upper())
        codes=_code_list(" ".join(codes))
        source="explicit_xml_rpo_elements"
    else:
        codes=_code_list(text)
        source="explicit_rpo_list"
    if not codes:
        raise ValueError("No explicit RPO codes found")
    return {"codes":codes,"source":source,"sha256":v.digest(codes),
            "vehicle_verified":False,"complete_verified":False}

def _raw_hex(x):
    if not isinstance(x,str) or len(x)>8192:
        raise ValueError("Invalid identity field")
    data=bytes.fromhex(x)
    if not 1<=len(data)<=4092:
        raise ValueError("Empty or oversized identity field")
    return data.hex().upper()

def fingerprint(snapshot):
    """Bind canonical raw identity bytes, never infer OEM part numbers from labels."""
    if not isinstance(snapshot,dict):
        raise ValueError("Invalid snapshot")
    if snapshot.get("schema")==baseline.SCHEMA:
        baseline.verify(snapshot)
        fields={k:[x] for k,x in snapshot["identity"].items()}
        origin="repeated_baseline_record"
    else:
        fields=customizer.inventory(snapshot)
        origin="identification_record"
    known={}
    for k in IDENTITY_KEYS:
        values=fields.get(k,[])
        if len(values)!=1:
            raise ValueError("Missing or conflicting identity DID "+k)
        known[k]=_raw_hex(values[0])
    return {"schema":"ipc-fingerprint-v1","identity":known,
            "fingerprint":v.digest(known),"snapshot_sha256":snapshot["sha256"],
            "origin":origin,"physical_identity_verified":False}

def _dids(node, data, inherited):
    keys=_values(data,"did","dataidentifier","didname")
    tag=_tag(node)
    if tag=="modificationitem":
        keys+=_values(data,"idref")
    if tag in ("did","dataidentifier"):
        keys+=_values(data,"id","name","identifier")
    elif tag.startswith("did") and c.did_value(tag):
        keys.append(tag)
    return tuple(sorted(set(inherited)|{c.did_value(x) or "INVALID" for x in keys}))

def _names(node,data):
    tag=_tag(node)
    names=_values(data,"paramname","parametername","parameter")
    if tag in ("param","parameter","parameterdefinition","confdata","configdata"):
        names+=_values(data,"name")
    if c.local(node.tag) in c.NAMES:
        names.append(c.local(node.tag))
    return sorted(set(x for x in names if NAME.fullmatch(x)))

def _field_evidence(node,data):
    # Inspect bounded, explicit metadata only; opaque vendor expressions are not evaluated.
    defaults=_values(data,"paramdefaultvalue","defaultvalue","default")
    lengths=_values(data,"bitlength","parambitlength")
    values=_values(data,"value","currentvalue","paramvalue")
    choices=set()
    rpos=set()
    conditions=0
    stack=list(node)
    visited=0
    while stack:
        child=stack.pop()
        visited+=1
        if visited>1000:
            raise ValueError("Parameter subtree too complex")
        cd=_direct(child)
        if _names(child,cd):
            continue  # never inherit metadata from another named parameter
        tag=_tag(child)
        if tag in ("option","choice","enumeration","enum","interpretation"):
            choices.update(_values(cd,"value","code","paramvalue"))
        if tag in ("rpo","rpocode","rpooption"):
            for x in _values(cd,"code","value","rpo","rpocode")+([child.text.strip()] if child.text and child.text.strip() else []):
                if RPO.fullmatch(x.upper()):
                    rpos.add(x.upper())
        for x in _values(cd,"rpo","rpocode"):
            if RPO.fullmatch(x.upper()):
                rpos.add(x.upper())
        if tag in ("rule","condition","match","interpretation","rpocondition"):
            conditions+=1
        stack.extend(child)
    if len(choices)>128 or len(rpos)>128:
        raise ValueError("Too many field metadata values")
    return {"defaults":defaults,"bit_lengths":lengths,"explicit_xml_values":values,
            "choice_hints":sorted(choices),"rpo_hints":sorted(rpos),
            "condition_nodes":conditions}

def _neutral_rules(node, data):
    # A small, documented project-local schema, not a claim about GM XML semantics.
    rules=[]
    if _tag(node)!="parameter":
        return rules
    for ch in node:
        if _tag(ch)!="rule":
            continue
        if len(ch) or set(ch.attrib)-{"all","none","value"} or "value" not in ch.attrib:
            raise ValueError("Unsupported neutral rule")
        yes,no=_code_list(ch.get("all","")),_code_list(ch.get("none",""))
        value=ch.get("value","")
        if not (yes or no) or set(yes)&set(no) or not 1<=len(value)<=128 or any(ord(x)<32 for x in value):
            raise ValueError("Invalid neutral RPO rule")
        rules.append({"all":yes,"none":no,"value":value})
    if len(rules)>64:
        raise ValueError("Too many rules")
    return rules

def inspect_definition(raw,profile):
    c.catalog(profile)
    root=_xml(raw)
    neutral=_tag(root)==NEUTRAL
    meta=_direct(root)
    declared=_values(meta,"profile")
    declared_identity={}
    if neutral:
        if root.get("schema")!="1":
            raise ValueError("Unknown neutral definition schema")
        for key in IDENTITY_KEYS:
            if key.lower() in meta:
                x=_values(meta,key.lower())
                if len(x)!=1:
                    raise ValueError("Ambiguous neutral identity declaration")
                declared_identity[key]=_raw_hex(x[0])
    ids=_values(meta,"xmlconfig","xmlconfignumber","configurationid","definitionid")
    fields=[]
    stack=[(root,())]
    while stack:
        node,inherited=stack.pop()
        data=_direct(node)
        dids=_dids(node,data,inherited)
        names=_names(node,data)
        if names:
            if len(fields)+len(names)>MAX_FIELDS:
                raise ValueError("Too many named fields")
            evidence=_field_evidence(node,data)
            for name in names:
                fields.append({"parameter":name,"dids":list(dids),
                    "did_status":"explicit" if len(dids)==1 and dids[0]!="INVALID" else "unresolved",
                    **evidence,"known_research_name":name in c.NAMES,
                    "neutral_rules":_neutral_rules(node,data) if neutral and len(names)==1 else [],
                    "source_kind":"definition_not_readback","write_enabled":False})
        stack.extend((ch,dids) for ch in reversed(list(node)))
    seen={}
    for field in fields:
        key=field["parameter"]
        seen[key]=seen.get(key,0)+1
    for field in fields:
        field["occurrences"]=seen[field["parameter"]]
    return {"schema":"ipc-definition-inventory-v1","profile":profile,
            "format":"neutral_v1" if neutral else "vendor_xml_inventory",
            "source_sha256":hashlib.sha256(raw).hexdigest(),
            "declared_profiles":declared,"declared_xml_ids":ids,
            "declared_identity":declared_identity,"fields":fields,
            "firmware_verified":False,"write_enabled":False}

def resolve_preview(definition, rpos, complete=False):
    """Only explicit neutral rules; a computed reference is never a live value."""
    if definition.get("format")!="neutral_v1":
        return {"status":"vendor_rules_not_interpreted","rows":[]}
    codes=set(rpos["codes"])
    rows=[]
    for field in definition["fields"]:
        matches=[]
        value=None
        if not complete or field["occurrences"]!=1 or field["did_status"]!="explicit":
            status="unresolved"
        else:
            matches=[rule for rule in field["neutral_rules"] if set(rule["all"])<=codes and not (set(rule["none"])&codes)]
            choices={x["value"] for x in matches}
            if len(choices)>1:
                status="conflict"
            elif len(choices)==1:
                value=next(iter(choices))
                status="rule_reference"
            elif len(field["defaults"])==1:
                value=field["defaults"][0]
                status="default_reference"
            else:
                status="unresolved"
        rows.append({"parameter":field["parameter"],"dids":field["dids"],"status":status,
                     "computed_reference":value,"live_original_value":None,"matching_rules":len(matches),
                     "write_enabled":False})
    return {"status":"reference_preview_only","rows":rows}

def assess(profile, definition, ident=None, rpos=None, complete=False, xml_id=""):
    c.catalog(profile)
    if definition["profile"]!=profile:
        raise ValueError("Selected profile differs from definition inventory")
    if xml_id and not re.fullmatch(r"[0-9]{8}",xml_id):
        raise ValueError("Expected an explicit eight-digit XML configuration ID")
    declared=definition["declared_identity"]
    profiles=definition["declared_profiles"]
    xml_ids=definition["declared_xml_ids"]
    conflict=bool(profiles and profiles!=[profile]) or bool(xml_id and xml_ids and xml_ids!=[xml_id])
    if ident:
        conflict=conflict or any(ident["identity"].get(k)!=x for k,x in declared.items())
    # A source listing is only a family hint. Cross-family references are not accepted.
    reference_hits=[x for x in REFERENCES if x["identifier"] in set(xml_ids)|({xml_id} if xml_id else set())]
    cross=[x for x in reference_hits if x["profile"]!=profile]
    exact=bool(ident and profiles==[profile] and set(declared)==set(IDENTITY_KEYS)
               and declared==ident["identity"] and not conflict and not cross)
    status="conflict" if conflict or cross else "declared_identity_match_only" if exact else "incomplete"
    preview=resolve_preview(definition,rpos,complete) if rpos else {"status":"no_rpo_input","rows":[]}
    body={"schema":"ipc-compatibility-evidence-v1","profile":profile,
          "definition_sha256":definition["source_sha256"],"fingerprint":ident,
          "reported_xml_id":xml_id or None,"rpo_input":rpos,"rpo_user_declared_complete":bool(complete),
          "reference_hits":reference_hits,"status":status,"preview":preview,
          "firmware_verified":False,"write_enabled":False,
          "blocking_reasons":["No authenticated firmware-specific field layout",
            "No verified supported write procedure and recovery",
            "Imported definitions and identity labels are not authenticity proof"]}
    return {**body,"sha256":v.digest(body)}
