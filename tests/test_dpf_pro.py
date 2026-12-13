import asyncio
from types import SimpleNamespace
import pytest
from opel_decode import dpf_pro as d, multibrand as v
from opel_decode.api import OpelMonitor

def profile(alias="test"):
    return v.make_profile("Opel","Insignia A",2017,"diesel",alias)

def status(t,active,supported=True):
    return {"seconds":t,"raw":bytes((0x41,0x8B,int(supported),int(active),0,0,0,0,0)).hex().upper()}

def test_regeneration_transitions_and_gaps():
    result=d.analyze([status(0,False),status(5,True),status(10,True),status(15,False)])
    assert [x["event"] for x in result["events"]]==["regeneration_started","regeneration_ended"]
    assert result["episodes"][0]["observed_active_span_s"]==5
    assert result["episodes"][0]["start_transition_observed"]
    assert result["episodes"][0]["end_transition_observed"]
    assert result["last_observed_regeneration"] is False
    result=d.analyze([status(0,True),status(5,True),status(50,False)])
    assert result["episodes"][0]["status"]=="observation_gap"
    assert not result["episodes"][0]["end_transition_observed"]
    assert [x["event"] for x in result["events"]]==["already_active","observation_gap"]
    result=d.analyze([status(0,False),status(5,True),status(10,False,False)])
    assert result["last_observed_regeneration"] is None
    assert result["episodes"][0]["status"]=="status_unknown"
    assert not result["episodes"][0]["end_transition_observed"]
    assert d.analyze([status(0,True)])["episodes"][0]["status"]=="recording_ended_while_active"

def test_candidate_scaling_and_length():
    r=d.decode_candidate(bytes.fromhex("62336A80"))
    assert r["value"]==128 and r["unit"]=="raw"
    assert r["evidence"]=="community_unverified"
    assert d.decode_candidate(bytes.fromhex("623039012C"))["value"]==300
    with pytest.raises(ValueError):d.decode_candidate(bytes.fromhex("62303901"))
    with pytest.raises(ValueError):d.decode_candidate(bytes.fromhex("62FFFF01"))

def test_ble_collection_and_history(monkeypatch):
    clock=[0.0]
    async def sleep(s):clock[0]+=s
    monkeypatch.setattr(d,"time",SimpleNamespace(monotonic=lambda:clock[0]))
    monkeypatch.setattr(d,"asyncio",SimpleNamespace(sleep=sleep))
    class Fake:
        def __init__(self):self.commands=[];self.n=0
        async def _ok(self,cmd):self.commands.append(cmd)
        async def _command(self,cmd,timeout):
            self.commands.append(cmd)
            bitmaps={"0100":"7E8 06 41 00 00 00 00 01","0120":"7E8 06 41 20 00 00 00 01","0140":"7E8 06 41 40 00 00 00 01","0160":"7E8 06 41 60 00 00 00 01","0180":"7E8 06 41 80 00 20 00 00"}
            if cmd in bitmaps:return bitmaps[cmd]
            if cmd=="018B":
                self.n+=1
                return "7E8 10 09 41 8B 01 "+("01" if self.n==2 else "00")+" 00 00\n7E8 21 00 00 00"
            if cmd=="223039":return "7E8 05 62 30 39 01 2C"
            if cmd=="22336A":return "NO DATA"
            raise AssertionError(cmd)
    fake=Fake()
    seen=[]
    report=asyncio.run(d.collect(fake,profile(),15,5,True,lambda r:seen.append(r["last_observed_regeneration"])))
    assert report["advertised_pids"]==["8B"]
    assert fake.commands.count("22336A")==1
    assert report["samples"] and seen
    assert d.verify(report)==report
    hist=d.history(profile(),[report,report])
    assert len(hist["recordings"])==1
    assert hist["episodes"][0]["end_transition_observed"]
    with pytest.raises(ValueError):d.history(profile("other"),[report])
    with pytest.raises(PermissionError):asyncio.run(OpelMonitor.record_dpf_ble("demo",profile()))
    report["write_enabled"]=True
    with pytest.raises(ValueError):d.verify(report)

def test_dpf_pro_navigation():
    from pathlib import Path
    from streamlit.testing.v1 import AppTest
    app=AppTest.from_file(str(Path(__file__).resolve().parents[1]/"app.py"),default_timeout=30).run()
    app.sidebar.selectbox(key="workspace_id").set_value("Opel Monitor Center").run()
    app.radio(key="monitor_mode").set_value("DPF Monitor Pro").run()
    assert not app.exception and not app.error,[x.value for x in app.error]
    app.text_input(key="dpf_pro_alias").set_value("demo").run()
    assert not app.exception and not app.error,[x.value for x in app.error]
    assert app.button(key="dpf_pro_scan")
