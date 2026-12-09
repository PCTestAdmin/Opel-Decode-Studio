import json
import pytest
from opel_decode import customizer as c

class FakeTransport:
    def __init__(self, replies):
        self.replies=iter(replies)
        self.sent=[]
    def send(self,b):
        self.sent.append(b)
        return len(b)
    def recv(self,n):
        return next(self.replies)

def test_only_read_services():
    t=FakeTransport([bytes.fromhex("62 F187 41 42"),bytes.fromhex("7F 22 31")])
    result=c.acquire(t,[0xF187,0xF188])
    assert t.sent==[bytes.fromhex("22 F187"),bytes.fromhex("22 F188")]
    assert result[0]["text"]=="AB"
    assert result[1]["nrc"]=="31"
    with pytest.raises(ValueError): c.acquire(t,[0x1234])
    assert len(t.sent)==2

def test_response_mismatch_stops():
    t=FakeTransport([bytes.fromhex("62 F188 41")])
    assert c.acquire(t,[0xF187,0xF188])[0]["status"]=="unexpected_response"
    assert len(t.sent)==1

def test_pending_stops():
    t=FakeTransport([bytes.fromhex("7F 22 78")])
    assert c.acquire(t,[0xF187,0xF188])[0]["nrc"]=="78"
    assert len(t.sent)==1

def test_physical_id_validation():
    assert c.can_id("7E0")==0x7E0
    assert c.can_id("18DA10F1")==0x98DA10F1
    for x in ("7DF","800","18DB33F1","1234","FFFFFFFF"):
        with pytest.raises(ValueError): c.can_id(x)

def test_snapshot_integrity_and_plan():
    s=c.import_payloads("62 F188 53 57\n62 F189 31\n62 F191 48 57")
    p=c.prepare(s,{"oil_temperature":True,"eco":False})
    assert p["identity_complete"] and not p["write_enabled"]
    assert len(p["requested"])==2 and all(r["support"]=="unverified" for r in p["requested"])
    s["records"][0]["hex"]="00"
    with pytest.raises(ValueError): c.verify_snapshot(s)

def test_missing_identity_and_unknown_feature():
    s=c.import_payloads("62 F187 41")
    assert not c.prepare(s,{})["identity_complete"]
    with pytest.raises(ValueError): c.prepare(s,{"unknown":True})
    with pytest.raises(ValueError): c.import_payloads("62 F190 41")

def test_conflicting_identity():
    s=c.import_payloads("62 F188 53\n62 F188 54\n62 F189 31\n62 F191 48")
    assert not c.prepare(s,{})["identity_complete"]
