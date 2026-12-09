"""Local append-only audit vault for IPC observations; no vehicle programming.

SQLite transactions protect against partial saves. A hash chain detects accidental
changes; it is not a signature and cannot defeat an attacker who rewrites the DB.
Keep an independent exported copy. Data is not encrypted by this module.
"""
import json
import os
import re
import sqlite3
import uuid
from contextlib import contextmanager, closing
from datetime import datetime, timezone
from pathlib import Path
from . import menu_history as h, menu_studio as m

SCHEMA="udd-audit-vault-v1"
MAX_EVENTS=500
MAX_EXPORT=8*1024*1024
ZERO="0"*64
HEX64=re.compile(r"[0-9a-f]{64}")

def default_path():
    root=Path(os.environ["LOCALAPPDATA"]) if os.name=="nt" and os.environ.get("LOCALAPPDATA") else Path.home()/".local"/"share"
    return root/"OpelDecodeStudio"/"audit.sqlite3"

def timestamp():
    return datetime.now(timezone.utc).isoformat()

def canonical(data):
    return json.dumps(data,ensure_ascii=False,sort_keys=True,separators=(",",":"),allow_nan=False)

def parse_json(raw):
    def pairs(items):
        d={}
        for k,v in items:
            if k in d:
                raise ValueError("Duplicate JSON key")
            d[k]=v
        return d
    def bad(v):
        raise ValueError("Non-finite JSON number")
    return json.loads(raw,object_pairs_hook=pairs,parse_constant=bad)

def valid_id(value):
    if not isinstance(value,str) or not re.fullmatch(r"[a-f0-9]{32}",value):
        raise ValueError("Invalid case ID")

def _validate_request(requested):
    if not isinstance(requested,dict) or not requested or any(k not in m.CATALOG or type(v) is not bool for k,v in requested.items()):
        raise ValueError("Choose at least one valid desired state")

def _validate_baseline(snapshot,requested):
    h.verify(snapshot)
    _validate_request(requested)
    blockers=[]
    if snapshot["source"]!="documented_readback":
        blockers.append("Original source is manual, not a documented readback")
    for key in requested:
        r=snapshot["records"].get(key)
        if not r or r["state"] not in ("enabled","disabled") or not r["parameter"] or r["raw_value"] is None:
            blockers.append(f"Original parameter/value incomplete: {key}")
    ident=snapshot["identity"]
    if not all(len(ident.get(k,[]))==1 for k in ("F188","F189","F191")):
        blockers.append("Hardware/software identification incomplete")
    if any(len(v)!=1 for v in ident.values()):
        blockers.append("Identification ambiguous")
    # Same raw parameter for different features is not an independent field map.
    names=[r["parameter"] for r in snapshot["records"].values() if r["parameter"]]
    if len(set(names))!=len(names):
        blockers.append("Duplicate parameter assignments")
    return blockers

def _event(case_id,seq,kind,payload,prev):
    body={"case_id":case_id,"seq":seq,"kind":kind,"utc":timestamp(),"previous_sha256":prev,"payload":payload}
    return {**body,"sha256":h.digest(body)}

def verify_events(events):
    if not isinstance(events,list) or not 1<=len(events)<=MAX_EVENTS:
        raise ValueError("Invalid audit event count")
    if len(canonical(events).encode("utf-8"))>MAX_EXPORT-1024:
        raise ValueError("Audit history exceeds size limit; archive separately")
    cid=None
    prev=ZERO
    baseline=requested=None
    latest=None
    previous_time=None
    for i,e in enumerate(events,1):
        if not isinstance(e,dict) or set(e)!={"case_id","seq","kind","utc","previous_sha256","payload","sha256"}:
            raise ValueError("Invalid event schema")
        valid_id(e["case_id"])
        cid=cid or e["case_id"]
        if e["case_id"]!=cid or type(e["seq"]) is not int or e["seq"]!=i or e["previous_sha256"]!=prev:
            raise ValueError("Broken event sequence or case link")
        body={k:v for k,v in e.items() if k!="sha256"}
        if e["sha256"]!=h.digest(body):
            raise ValueError("Audit event hash mismatch")
        t=datetime.fromisoformat(e["utc"])
        if t.tzinfo is None or (previous_time is not None and t<previous_time):
            raise ValueError("Invalid event chronology")
        previous_time=t
        p=e["payload"]
        if not isinstance(p,dict):
            raise ValueError("Invalid event payload")
        if i==1:
            if e["kind"]!="baseline_locked" or set(p)!={"snapshot","requested"}:
                raise ValueError("Missing locked baseline")
            baseline=p["snapshot"]
            requested=p["requested"]
            _validate_baseline(baseline,requested)
        else:
            if e["kind"]!="readback_added" or set(p)!={"snapshot"}:
                raise ValueError("Invalid event transition")
            readback=p["snapshot"]
            h.compare(baseline,readback,requested)
            if latest is not None:
                h.compare(latest,readback,{})
            latest=readback
        prev=e["sha256"]
    return {"case_id":cid,"head_sha256":prev,"baseline":baseline,"requested":requested,
            "latest":latest,"event_count":len(events),
            "baseline_blockers":_validate_baseline(baseline,requested)}

def review(events):
    r=verify_events(events)
    if r["latest"] is None:
        return {**r,"comparison":None,"rollback_hints":[],"rollback_blockers":["No independent after snapshot"],"write_enabled":False}
    a,b=r["baseline"],r["latest"]
    diff=h.compare(a,b,r["requested"])
    blockers=list(r["baseline_blockers"])
    if b["source"]!="documented_readback":
        blockers.append("After state is not a documented readback")
    if not diff["identity_match"] or diff["identity_conflict"]:
        blockers.append("Hardware/software match not established")
    if any(len(v)!=1 for v in b["identity"].values()):
        blockers.append("After identification ambiguous")
    names=[x["parameter"] for x in b["records"].values() if x["parameter"]]
    if len(names)!=len(set(names)):
        blockers.append("Duplicate parameter assignments in after state")
    hints=[]
    for row in diff["rows"]:
        key=row["feature"]
        if key not in a["records"] and key not in b["records"] and key not in r["requested"]:
            continue
        if row["change"]=="unknown":
            blockers.append(f"Missing or non-comparable observation: {key}")
        if key in r["requested"] or row["change"]=="changed":
            if not row["raw_comparable"] or row["before"] not in ("enabled","disabled") or row["after"] not in ("enabled","disabled"):
                blockers.append(f"Original/after value not comparable: {key}")
        if row["change"]=="changed" and row["raw_comparable"] and row["before"] in ("enabled","disabled") and row["after"] in ("enabled","disabled"):
            if row["before"]!=row["after"] and row["before_raw"]==row["after_raw"]:
                blockers.append(f"State changed but raw value did not: {key}")
            else:
                hints.append({"feature":key,"parameter":row["before_parameter"],"original_raw_value":row["before_raw"],
                              "observed_after_raw":row["after_raw"],"restore_state":row["before"],"automatic":False})
    # Never surface a partial list as a usable recovery plan.
    return {**r,"comparison":diff,"rollback_hints":hints if not blockers else [],
            "rollback_blockers":blockers,"write_enabled":False,
            "note":"Manual evidence only; not a restorable ECU backup or executable coding plan."}

def export_case(events):
    result=verify_events(events)
    p={"schema":SCHEMA,"case_id":result["case_id"],"head_sha256":result["head_sha256"],"events":events}
    data=canonical({**p,"sha256":h.digest(p)}).encode("utf-8")
    if len(data)>MAX_EXPORT:
        raise ValueError("Audit export exceeds limit")
    return data

def import_case(raw):
    if not isinstance(raw,bytes) or not 1<=len(raw)<=MAX_EXPORT:
        raise ValueError("Audit export must contain 1 byte to 8 MiB")
    obj=parse_json(raw)
    if not isinstance(obj,dict) or set(obj)!={"schema","case_id","head_sha256","events","sha256"} or obj["schema"]!=SCHEMA:
        raise ValueError("Wrong audit export schema")
    body={k:v for k,v in obj.items() if k!="sha256"}
    if obj["sha256"]!=h.digest(body):
        raise ValueError("Export hash mismatch")
    r=verify_events(obj["events"])
    if r["case_id"]!=obj["case_id"] or r["head_sha256"]!=obj["head_sha256"]:
        raise ValueError("Export anchor mismatch")
    return obj["events"]

class Vault:
    def __init__(self,path=None):
        self.path=Path(path) if path is not None else default_path()
        self.path.parent.mkdir(parents=True,exist_ok=True,mode=0o700)
        if self.path.is_symlink():
            raise ValueError("Refusing symlink database")
        # Restrictive permissions for newly created files on POSIX.
        if not self.path.exists():
            try:
                fd=os.open(self.path,os.O_WRONLY|os.O_CREAT|os.O_EXCL,0o600)
                os.close(fd)
            except FileExistsError:
                pass
        with self.connect() as db:
            db.executescript("""
                CREATE TABLE IF NOT EXISTS events (
                    case_id TEXT NOT NULL, seq INTEGER NOT NULL,
                    body TEXT NOT NULL, PRIMARY KEY(case_id,seq)
                );
                CREATE TRIGGER IF NOT EXISTS protect_update BEFORE UPDATE ON events
                BEGIN SELECT RAISE(ABORT,'Append-only audit records'); END;
                CREATE TRIGGER IF NOT EXISTS protect_delete BEFORE DELETE ON events
                BEGIN SELECT RAISE(ABORT,'Append-only audit records'); END;
            """)

    @contextmanager
    def connect(self):
        with closing(sqlite3.connect(self.path,timeout=5,isolation_level=None)) as db:
            db.execute("PRAGMA busy_timeout=5000")
            db.execute("PRAGMA synchronous=FULL")
            yield db

    @staticmethod
    def _read(db,cid):
        valid_id(cid)
        rows=db.execute("SELECT seq,body FROM events WHERE case_id=? ORDER BY seq LIMIT ?",(cid,MAX_EVENTS+1)).fetchall()
        events=[]
        for seq,body in rows:
            e=parse_json(body)
            if e["seq"]!=seq or e["case_id"]!=cid:
                raise ValueError("Database row metadata mismatch")
            events.append(e)
        if events:
            verify_events(events)
        return events

    @staticmethod
    def _insert(db,event):
        db.execute("INSERT INTO events VALUES(?,?,?)",(event["case_id"],event["seq"],canonical(event)))

    def cases(self):
        with self.connect() as db:
            return [r[0] for r in db.execute("SELECT case_id FROM events WHERE seq=1 ORDER BY rowid DESC")]

    def read(self,cid):
        with self.connect() as db:
            events=self._read(db,cid)
        if not events:
            raise ValueError("Case not found")
        return events

    def create(self,snapshot,requested):
        _validate_baseline(snapshot,requested)
        cid=uuid.uuid4().hex
        e=_event(cid,1,"baseline_locked",{"snapshot":snapshot,"requested":requested},ZERO)
        verify_events([e])
        with self.connect() as db:
            db.execute("BEGIN IMMEDIATE")
            self._insert(db,e)
            db.commit()
        return cid

    def append(self,cid,snapshot,expected_head):
        if not isinstance(expected_head,str) or not HEX64.fullmatch(expected_head):
            raise ValueError("Expected head hash required")
        with self.connect() as db:
            db.execute("BEGIN IMMEDIATE")
            events=self._read(db,cid)
            if not events or events[-1]["sha256"]!=expected_head:
                raise ValueError("Case changed; reload before adding evidence")
            if len(events)>=MAX_EVENTS:
                raise ValueError("Case event limit reached")
            e=_event(cid,len(events)+1,"readback_added",{"snapshot":snapshot},expected_head)
            verify_events(events+[e])
            self._insert(db,e)
            db.commit()
        return e["sha256"]

    def restore(self,raw):
        events=import_case(raw)
        cid=events[0]["case_id"]
        with self.connect() as db:
            db.execute("BEGIN IMMEDIATE")
            old=self._read(db,cid)
            if old:
                if old==events:
                    db.commit()
                    return cid
                raise ValueError("Case already exists; refusing to overwrite or merge")
            for e in events:
                self._insert(db,e)
            db.commit()
        return cid
