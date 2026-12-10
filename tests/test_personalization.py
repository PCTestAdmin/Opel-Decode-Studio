import copy
import hashlib
import pytest
from opel_decode import personalization as p, multibrand as v

def original(module="IPC",model="Insignia A",value="off"):
    vehicle=v.make_profile("Opel",model,2017,"diesel","demo")
    rows=[{"parameter":"SYNTHETIC_OPTION","original":value,"choices":["off","on"],"feature":"performance" if module=="IPC" else None}]
    raw=b"example original"
    obs=p.make_observation(vehicle,module,"HW1","SW1",rows,raw)
    return p.backup(obs,raw)

def after(b,value="on"):
    a=copy.deepcopy(b["observation"])
    a["records"][0]["original"]=value
    a["captured_utc"]="2099-01-01T00:00:00+00:00"
    raw=b"example independent after export"
    a["source_sha256"]=hashlib.sha256(raw).hexdigest()
    a["sha256"]=v.digest({k:x for k,x in a.items() if k!="sha256"})
    return p.backup(a,raw)

def test_catalog_no_oem_claim():
    rows=p.catalog("Astra K")
    assert any(x["evidence"]=="provider_lists_model_family" for x in rows)
    assert not any(x["verified_for_vehicle"] for x in rows)
    assert all(x["evidence"]!="provider_lists_model_family" for x in p.catalog("Corsa F"))

def test_backup_plan_and_compare():
    b=original()
    obs,raw=p.open_backup(b)
    assert raw==b"example original"
    r=p.plan(b,{"SYNTHETIC_OPTION":"on"})
    assert r["changes"][0]["before"]=="off"
    assert r["changes"][0]["after"] is None
    assert not r["write_enabled"]
    d=p.compare(b,after(b),{"SYNTHETIC_OPTION":"on"})
    assert d["rows"][0]["status"]=="as_requested"
    assert d["rows"][0]["undo_hint"]=="off"
    assert p.compare(b,after(b),{})["rows"][0]["status"]=="unexpected"

def test_invalid_values_and_tamper():
    b=original()
    with pytest.raises(ValueError):p.plan(b,{"SYNTHETIC_OPTION":"invented"})
    with pytest.raises(ValueError):p.backup(b["observation"],b"other")
    with pytest.raises(ValueError):p.compare(b,after(original(model="Astra K")),{})
    b["source_base64"]="AAAA"
    with pytest.raises(ValueError):p.open_backup(b)

def test_duplicate_and_wrong_module():
    v1=v.make_profile("Opel","Astra J",2015,"petrol","demo")
    row={"parameter":"X","original":"0","choices":["0","1"],"feature":"performance"}
    with pytest.raises(ValueError):p.make_observation(v1,"BCM","H","S",[row],b"x")
    with pytest.raises(ValueError):p.make_observation(v1,"IPC","H","S",[row,row],b"x")


def test_conflicting_same_source():
    b=original()
    a=copy.deepcopy(b["observation"])
    a["records"][0]["original"]="on"
    a["captured_utc"]="2099-01-01T00:00:00+00:00"
    a["sha256"]=v.digest({k:x for k,x in a.items() if k!="sha256"})
    with pytest.raises(ValueError):p.compare(b,p.backup(a,b"example original"),{})
