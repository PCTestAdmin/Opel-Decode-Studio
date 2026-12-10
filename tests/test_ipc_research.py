import copy
import pytest
from opel_decode import ipc_research as r, multibrand as v

def snap():
    return r.snapshot("Insignia A UDD","my-car","HW","SW",["6200A30001","6200A501"])

def test_blocks_and_integrity():
    s=snap()
    assert r.verify(s)==s and s["blocks"]["00A3"]["length"]==2
    s["blocks"]["00A3"]["hex"]="0201"
    with pytest.raises(ValueError):r.verify(s)
    with pytest.raises(ValueError):r.snapshot("Insignia A UDD","x","h","s",["6200A301","6200A302"])

def test_diff_and_scope():
    a=snap()
    b=r.snapshot("Insignia A UDD","my-car","HW","SW",["6200A30101","6200A50102"])
    b["captured_utc"]="2099-01-01T00:00:00+00:00"
    b["sha256"]=v.digest({k:x for k,x in b.items() if k!="sha256"})
    rows=r.compare(a,b)["rows"]
    assert rows[0]["status"]=="missing" and rows[1]["differences"][0]["before"]=="00"
    assert rows[2]["status"]=="length_mismatch"
    b["hardware"]="OTHER"
    b["sha256"]=v.digest({k:x for k,x in b.items() if k!="sha256"})
    with pytest.raises(ValueError):r.compare(a,b)

def test_references_are_not_readback():
    x=r.reference_comparison("Astra J 2014 IPC")
    assert x["source_type"]=="published_xml_defaults_not_vehicle_readback"
    assert x["rows"][2]["status"]=="unchanged" and not x["write_enabled"]
    with pytest.raises(ValueError):r.reference_comparison("Insignia A UDD")
    assert len(r.VARIANTS)==3 and not any(x["verified"] for x in r.VARIANTS)
