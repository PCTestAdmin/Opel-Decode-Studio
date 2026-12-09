import asyncio
import pytest
from opel_decode import workshop as w, customizer as c

def test_mask():
    assert w.supported_block(bytes.fromhex("410080000001"),0)=={1,32}
    with pytest.raises(ValueError): w.supported_block(bytes.fromhex("412080000001"),0)

def test_measurement():
    assert w.measurement(bytes.fromhex("415C7B"),0x5C)["value"]==83
    assert w.measurement(bytes.fromhex("413365"),0x33)["value"]==101
    with pytest.raises(ValueError): w.measurement(bytes.fromhex("410C00"),0x0C)

def test_evidence():
    r=w.feature_evidence({0x5C},[{"pid":"5C"}])
    assert r[0]["engine_evidence"]=="Related engine signals observed"
    assert all(x["ipc_page_support"]=="unknown" for x in r)

def test_comparison():
    a=c.import_payloads("62 F188 53\n62 F189 31\n62 F191 48")
    b=c.import_payloads("62 F188 53\n62 F189 31\n62 F191 48")
    r=w.compare_identity(a,b)
    assert r["key_identity_equal"] and r["configuration_equal"] is None
    d=c.import_payloads("62 F188 54\n62 F189 31\n62 F191 48")
    assert not w.compare_identity(a,d)["key_identity_equal"]

def test_recording():
    class Fake:
        def __init__(self):self.commands=[]
        async def _ok(self,x):self.commands.append(x)
        async def _command(self,x,timeout=3):
            self.commands.append(x)
            return {"0100":"7E8 06 41 00 00 10 00 00",
                    "010C":"7E8 04 41 0C 1A F8"}[x]
    f=Fake()
    r=asyncio.run(w.collect(f,[0x0C,0x05],1))
    assert r["completed_rounds"]==1 and r["samples"][0]["value"]==1726
    assert [x for x in f.commands if not x.startswith("AT")]==["0100","010C"]
    with pytest.raises(ValueError): asyncio.run(w.collect(f,[0x99],1))

def test_no_data():
    class Fake:
        async def _ok(self,x):pass
        async def _command(self,x,timeout=3):return "NO DATA"
    r=asyncio.run(w.collect(Fake(),[0x0C],1))
    assert r["issues"] and not r["samples"]
