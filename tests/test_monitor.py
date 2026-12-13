from datetime import date
import pytest
from opel_decode import monitor as m, multibrand as v, personalization as p
from opel_decode.api import OpelMonitor

def profile():
    return v.make_profile("Opel","Insignia A",2017,"diesel","demo")

def test_dpf_decode_support_flags():
    r=OpelMonitor.decode_dpf(bytes.fromhex("417A01FF9C00000000"))
    assert r["signals"][0]["value"]==-1
    assert r["signals"][1]["value"] is None
    r=m.decode_dpf(bytes.fromhex("417C030578064000000000"))
    assert r["signals"][0]["value"]==100
    assert r["signals"][1]["value"]==120
    r=m.decode_dpf(bytes.fromhex("418B7303FF003C00C8"))
    d={x["signal"]:x["value"] for x in r["signals"]}
    assert d=={"regeneration_in_progress":True,"regeneration_type":"active","normalized_regeneration_trigger":100,"average_regeneration_interval":60,"average_regeneration_distance":200}
    with pytest.raises(ValueError):m.decode_dpf(bytes.fromhex("417A01"))

def test_collect_only_advertised():
    class Fake:
        def __init__(self):self.sent=[]
        def send(self,data):self.sent.append(data);return len(data)
        def recv(self,n):
            return {b"\x01\x00":bytes.fromhex("410000000001"),
                    b"\x01\x20":bytes.fromhex("412000000001"),
                    b"\x01\x40":bytes.fromhex("414000000001"),
                    b"\x01\x60":bytes.fromhex("416000000040"),
                    b"\x01\x7A":bytes.fromhex("417A01006400000000")}[self.sent[-1]]
    tr=Fake()
    result=m.collect_dpf(tr,2)
    assert result["advertised_dpf_pids"]==["7A"]
    assert tr.sent==[bytes((1,x)) for x in (0,32,64,96,0x7A,0x7A)]
    assert len(result["samples"])==2 and result["write_enabled"] is False
    with pytest.raises(PermissionError):m.read_dpf("can0")
    with pytest.raises(PermissionError):m.read_module_dtc("BCM","can0","456","123")

def test_module_report():
    report=m.module_report(profile(),{"BCM":"5902FF12345608","IPC":"5902FF"})
    assert report["modules"][0]["records"][0]["flags"]==["confirmed"]
    assert report["modules"][1]["count"]==0 and "ECM" in report["not_reported"]
    with pytest.raises(ValueError):m.module_report(profile(),{"BCM":"7F1931"})
    with pytest.raises(ValueError):m.dtc_record("BCM","5902FF1234")

def test_hmi_and_oil_record():
    records=[{"parameter":"SYNTHETIC_CAMERA","original":"off","choices":["off","on"],"feature":"rear_camera"}]
    original=b"synthetic test source"
    backup=p.backup(p.make_observation(profile(),"HMI","demo-hw","demo-sw",records,original),original)
    result=m.hmi_plan(backup,{"SYNTHETIC_CAMERA":"on"},"IO6","HMI 2.5",True)
    assert result["changes"][0]["undo_hint"]=="off"
    assert result["write_enabled"] is False
    with pytest.raises(ValueError):m.hmi_plan(backup,{"SYNTHETIC_CAMERA":"on"},"UCU","HMI 2.5",True)
    assert m.oil_service(profile(),date(2020,1,1).isoformat(),123000,True)["reset_performed"] is False

def test_monitor_navigation():
    from pathlib import Path
    from streamlit.testing.v1 import AppTest
    app=AppTest.from_file(str(Path(__file__).resolve().parents[1]/"app.py"),default_timeout=30).run()
    app.sidebar.selectbox(key="workspace_id").set_value("Opel Monitor Center").run()
    assert not app.exception and not app.error,[x.value for x in app.error]
    app.radio(key="monitor_mode").set_value("DPF Monitor").run()
    app.text_area(key="monitor_dpf_raw").set_value("417A01006400000000").run()
    assert not app.exception and not app.error,[x.value for x in app.error]
    app.radio(key="monitor_mode").set_value("Steuergeräte-Fehlerspeicher").run()
    app.session_state["experience_vehicle"]=profile()
    app.run()
    assert not app.exception and not app.error,[x.value for x in app.error]
    app.text_area(key="monitor_dtc_BCM").set_value("5902FF").run()
    assert not app.exception and not app.error,[x.value for x in app.error]
