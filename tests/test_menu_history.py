import copy
import pytest
from opel_decode import menu_history as h, customizer

def rec(state,raw=None,param="P_TEST"):
    return {"state":state,"parameter":param if raw is not None else None,"raw_value":raw}

def pair(a,b,ia=None,ib=None):
    before=h.snapshot(a,"my-udd","manual_observation",ia)
    after=h.snapshot(b,"my-udd","documented_readback",ib)
    # deterministic timestamp order
    after["captured_utc"]="2099-01-01T00:00:00+00:00"
    after["sha256"]=h.digest({k:v for k,v in after.items() if k!="sha256"})
    return before,after

def test_exact_original_and_unexpected():
    a,b=pair({"performance":rec("disabled","0x00"),"eco":rec("enabled")},
             {"performance":rec("enabled","0x01"),"eco":rec("disabled")})
    r=h.compare(a,b,{"performance":True})
    rows={x["feature"]:x for x in r["rows"]}
    assert rows["performance"]["outcome"]=="observed_as_requested"
    assert rows["eco"]["unrequested_change"]
    assert r["reversal_work_order"][0]["original_raw_value"]=="0x00"
    assert not r["write_enabled"]

def test_unknown_original():
    a,b=pair({"performance":rec("unknown")},{"performance":rec("enabled")})
    assert not h.compare(a,b,{"performance":True})["reversal_work_order"]

def test_identity_conflict():
    i=customizer.import_payloads("62 F188 41\n62 F189 31\n62 F191 48")
    j=customizer.import_payloads("62 F188 42\n62 F189 31\n62 F191 48")
    a,b=pair({"performance":rec("disabled")},{"performance":rec("enabled")},i,j)
    r=h.compare(a,b)
    assert r["identity_conflict"] and not r["reversal_work_order"]

def test_different_parameter_no_raw_reversal():
    a,b=pair({"performance":rec("disabled","0","A")},{"performance":rec("enabled","1","B")})
    assert h.compare(a,b)["reversal_work_order"][0]["original_raw_value"] is None

def test_hash_and_frozen_copy():
    records={"performance":rec("disabled")}
    s=h.snapshot(records,"my-udd","manual_observation")
    records["performance"]["state"]="enabled"
    assert h.verify(s)["records"]["performance"]["state"]=="disabled"
    s["records"]["performance"]["state"]="enabled"
    with pytest.raises(ValueError):h.verify(s)

def test_reject_same_snapshot():
    a=h.snapshot({"performance":rec("disabled")},"my-udd","manual_observation")
    with pytest.raises(ValueError):h.compare(a,a)

def test_raw_only_change():
    a,b=pair({"performance":rec("enabled","01")},{"performance":rec("enabled","02")})
    assert h.compare(a,b)["reversal_work_order"][0]["original_raw_value"]=="01"
