import pytest
from opel_decode import shortcuts as s, canlog, button_profiles as p, button_learner as learner

def profile(label,bit):
    body={"schema":p.SCHEMA,"label":label,"vehicle_alias":"demo","candidate":{"channel":"can0:123","payload_bytes":1,"byte_index":0,"bit_index_lsb0":bit,"rest":0,"pressed":1},
          "training_sha256":{k:f"{i+1:064x}" for i,k in enumerate(learner.PHASES)},
          "controls":{k:{"sha256":f"{i+30:064x}","samples":3,"result":"press_pattern" if k=="press" else "rest_pattern"} for i,k in enumerate(("rest","press","other_button"))},
          "verified_oem":False,"write_enabled":False}
    return {**body,"sha256":p.digest(body)}

def capture(pattern,unsafe=None):
    frames=[]; rows=[]
    mapping={k:("can0:321","Guard",k) for k in s.GUARDS}
    for i,mask in enumerate(pattern):
        ts=i*.25
        frames.extend([canlog.Frame(i*2+1,ts,"can0",0x123,False,bytes([mask])),canlog.Frame(i*2+2,ts,"can0",0x321,False,b"\x00")])
        for k in s.GUARDS:
            val=int(k in ("light_off","ignition_on","parking_brake"))
            if unsafe==i and k=="speed":val=1
            rows.append({"id":"can0:321","message":"Guard","signal":k,"line":i*2+2,"timestamp":ts,"value":val,"unit":"km/h" if k=="speed" else "rpm" if k=="rpm" else None})
    return frames,rows,mapping

def run(pattern,unsafe=None):
    ps=[profile("SET",0),profile("RES",1),profile("OK",2)]
    cfg=s.make_config(ps,["SET","OK"],["RES"],1,1)
    f,r,m=capture(pattern,unsafe)
    return s.analyze(f,r,ps,cfg,m)

def test_chords_and_release():
    r=run([0,1]+[5]*6+[0]+[2]*6)
    assert [x["event"] for x in r["events"]]==["open","close"]
    assert r["virtual_menu_after_capture"]=="closed"

def test_collision_and_guard():
    assert not run([0,7]+[5]*9)["events"]
    r=run([0]+[5]*10,unsafe=7)
    assert [x["reason"] for x in r["events"]]==["configured_hold","safety_condition_lost"]

def test_no_startup_press_and_end_close():
    assert not run([5]*10)["events"]
    assert run([0]+[5]*6)["events"][-1]["reason"]=="capture_ended"

def test_configuration_rejects_subset():
    ps=[profile("SET",0),profile("RES",1)]
    with pytest.raises(ValueError):s.make_config(ps,["SET"],["SET","RES"])
    c=s.make_config(ps,["SET"],["RES"])
    c["open_seconds"]=4
    with pytest.raises(ValueError):s.verify_config(c,ps)
