import json
import sqlite3
import pytest
from opel_decode import audit_vault as v, menu_history as h, customizer

def snap(state,raw,alias="my-udd",source="documented_readback",identity=None):
    if identity is None:
        identity=customizer.import_payloads("62 F188 53\n62 F189 31\n62 F191 48")
    return h.snapshot({"performance":{"state":state,"parameter":"P_EXAMPLE","raw_value":raw}},alias,source,identity)

def ordered(s,year):
    s["captured_utc"]=f"{year}-01-01T00:00:00+00:00"
    s["sha256"]=h.digest({k:x for k,x in s.items() if k!="sha256"})
    return s

def create(tmp):
    db=v.Vault(tmp/"audit.sqlite")
    a=ordered(snap("disabled","0x00"),2020)
    cid=db.create(a,{"performance":True})
    return db,cid

def test_persistence_export_restore(tmp_path):
    db,cid=create(tmp_path)
    b=ordered(snap("enabled","0x01"),2021)
    db.append(cid,b,db.read(cid)[-1]["sha256"])
    reopened=v.Vault(db.path)
    result=v.review(reopened.read(cid))
    assert result["rollback_hints"][0]["original_raw_value"]=="0x00"
    assert not result["write_enabled"]
    raw=v.export_case(db.read(cid))
    restored=v.Vault(tmp_path/"other.sqlite")
    assert restored.restore(raw)==cid
    assert restored.read(cid)==db.read(cid)
    assert restored.restore(raw)==cid

def test_stale_and_wrong_vehicle(tmp_path):
    db,cid=create(tmp_path)
    head=db.read(cid)[-1]["sha256"]
    b=ordered(snap("enabled","01"),2021)
    db.append(cid,b,head)
    with pytest.raises(ValueError):db.append(cid,ordered(snap("enabled","01"),2022),head)
    with pytest.raises(ValueError):db.append(cid,ordered(snap("enabled","01","other"),2022),db.read(cid)[-1]["sha256"])
    assert len(db.read(cid))==2

def test_no_overwrite(tmp_path):
    db,cid=create(tmp_path)
    old=v.export_case(db.read(cid))
    db.append(cid,ordered(snap("enabled","01"),2021),db.read(cid)[-1]["sha256"])
    with pytest.raises(ValueError):db.restore(old)
    with sqlite3.connect(db.path) as con:
        with pytest.raises(sqlite3.IntegrityError):con.execute("DELETE FROM events")

def test_corrupt_export(tmp_path):
    db,cid=create(tmp_path)
    obj=json.loads(v.export_case(db.read(cid)))
    obj["events"][0]["payload"]["requested"]["performance"]=False
    with pytest.raises(ValueError):v.import_case(json.dumps(obj).encode())
    with pytest.raises(ValueError):v.import_case(b'{"schema":"a","schema":"b"}')

def test_block_manual_and_missing_original(tmp_path):
    db=v.Vault(tmp_path/"audit.sqlite")
    cid=db.create(ordered(snap("disabled","00",source="manual_observation"),2020),{"performance":True,"eco":True})
    db.append(cid,ordered(snap("enabled","01"),2021),db.read(cid)[-1]["sha256"])
    r=v.review(db.read(cid))
    assert not r["rollback_hints"] and len(r["rollback_blockers"])>=2

def test_inconsistent_state_raw(tmp_path):
    db,cid=create(tmp_path)
    db.append(cid,ordered(snap("enabled","0x00"),2021),db.read(cid)[-1]["sha256"])
    assert not v.review(db.read(cid))["rollback_hints"]

def test_readback_order(tmp_path):
    db,cid=create(tmp_path)
    db.append(cid,ordered(snap("enabled","01"),2022),db.read(cid)[-1]["sha256"])
    with pytest.raises(ValueError):db.append(cid,ordered(snap("enabled","01"),2021),db.read(cid)[-1]["sha256"])


def test_missing_unrequested_observation(tmp_path):
    db=v.Vault(tmp_path/"audit.sqlite")
    a=ordered(snap("disabled","00"),2020)
    a["records"]["eco"]={"state":"enabled","parameter":"P_ECO","raw_value":"01"}
    a["sha256"]=h.digest({k:x for k,x in a.items() if k!="sha256"})
    cid=db.create(a,{"performance":True})
    db.append(cid,ordered(snap("enabled","01"),2021),db.read(cid)[-1]["sha256"])
    r=v.review(db.read(cid))
    assert not r["rollback_hints"] and any("eco" in x for x in r["rollback_blockers"])
