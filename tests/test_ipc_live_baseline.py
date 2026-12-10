import pytest
from opel_decode import ipc_live_baseline as m, multibrand as v

EP={"interface":"can0","rx":"456","tx":"123"}
class Fake:
    def __init__(self,fail=None):
        self.sent=[]
        self.fail=fail
    def send(self,b):
        self.sent.append(b)
        return len(b)
    def recv(self,n):
        req=self.sent[-1]
        if len(self.sent)==self.fail:
            return bytes.fromhex("7F2278")
        return b"\x62"+req[1:]+b"\x01\x02"

def test_read_only_and_complete(monkeypatch):
    monkeypatch.setattr(m.time,"sleep",lambda x:None)
    t=Fake()
    a=m.acquire(t,"demo",EP)
    assert t.sent==[b"\x22"+d.to_bytes(2,"big") for d in m.SEQUENCE]
    assert m.verify(a)==a
    assert len(a["blocks"])==3 and not a["write_enabled"]

def test_failure_stops(monkeypatch):
    monkeypatch.setattr(m.time,"sleep",lambda x:None)
    t=Fake(5)
    with pytest.raises(ValueError):m.acquire(t,"demo",EP)
    assert len(t.sent)==5

def test_changed_repeated_read(monkeypatch):
    monkeypatch.setattr(m.time,"sleep",lambda x:None)
    class Changed(Fake):
        def recv(self,n):
            data=super().recv(n)
            return data[:-1]+b"\x03" if len(self.sent)==7 else data
    t=Changed()
    with pytest.raises(ValueError):m.acquire(t,"demo",EP)
    assert len(t.sent)==7

def test_comparison(monkeypatch):
    monkeypatch.setattr(m.time,"sleep",lambda x:None)
    a=m.acquire(Fake(),"demo",EP)
    b=m.acquire(Fake(),"demo",EP)
    b["captured_utc"]="2099-01-01T00:00:00+00:00"
    b["sha256"]=v.digest({k:x for k,x in b.items() if k!="sha256"})
    assert all(x["status"]=="unchanged" for x in m.compare(a,b)["rows"])
    b["identity"]["F188"]="03"
    b["sha256"]=v.digest({k:x for k,x in b.items() if k!="sha256"})
    with pytest.raises(ValueError):m.compare(a,b)
