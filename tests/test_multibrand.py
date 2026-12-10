import asyncio
import pytest
from opel_decode import multibrand as m

def profile(model="Insignia A",alias="demo"):
    return m.make_profile("Opel",model,2017,"diesel",alias)

def test_profile():
    p=profile()
    assert m.verify_profile(p)==p
    p["brand"]="BMW"
    with pytest.raises(ValueError):m.verify_profile(p)

def test_readiness():
    r=m.readiness(bytes.fromhex("410181090141"))
    assert r["mil_on"] and r["confirmed_dtc_count"]==1 and r["ignition"]=="compression"
    assert next(x for x in r["monitors"] if x["monitor"]=="nmhc_catalyst")["status"]=="incomplete"
    assert next(x for x in r["monitors"] if x["monitor"]=="pm_filter")["status"]=="not_supported"

def test_reports_and_diff():
    p=profile()
    a=m.report(p,{"03":"43010133","0101":"410181090101"})
    b=m.report(p,{"03":"4300"})
    assert a["codes"]["stored"]==["P0133"] and a["codes"]["pending"] is None
    assert m.compare(a,b)["code_changes"]["stored"]["removed"]==["P0133"]
    assert m.compare(a,b)["code_changes"]["pending"] is None
    with pytest.raises(ValueError):m.compare(a,m.report(profile("Astra K"),{}))
    with pytest.raises(ValueError):m.report(p,{"0120":"412000000000"})
    with pytest.raises(ValueError):m.report(p,{"03":"4700"})

def test_read_only_scan():
    class Fake:
        def __init__(self):self.commands=[]
        async def _ok(self,cmd):self.commands.append(cmd)
        async def _command(self,cmd,timeout=3):
            self.commands.append(cmd)
            return {"0100":"7E8 06 41 00 80 00 00 00",
                    "0101":"7E8 06 41 01 00 07 00 00",
                    "03":"7E8 02 43 00","07":"NO DATA","0A":"7E8 02 4A 00"}[cmd]
    f=Fake()
    r=asyncio.run(m.scan(f,profile()))
    assert r["readiness"]["mil_on"] is False
    assert r["codes"]=={"stored":[],"pending":None,"permanent":[]}
    assert [x for x in f.commands if not x.startswith("AT")]==["0100","0101","03","07","0A"]


def test_opel_only():
    assert m.BRANDS==("Opel",)
    with pytest.raises(ValueError):
        m.make_profile("Ford","Insignia A",2017,"diesel","demo")
    with pytest.raises(ValueError):
        m.make_profile("Opel","Golf",2017,"diesel","demo")
    for model in m.MODELS:
        assert profile(model)["model"]==model
