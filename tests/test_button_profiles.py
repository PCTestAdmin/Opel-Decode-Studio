import json
import pytest
from opel_decode import button_profiles as p, button_learner as b

def capture(value,tag):
    return "; "+tag+"\n"+"\n".join(f"can0 123#{value:02X}{i:02X}" for i in range(4))

def inputs():
    data={name:capture(4 if name.startswith("press") else 0,name) for name in b.PHASES}
    candidate=b.analyze(data)["candidates"][0]
    return candidate,data

def profile(label="SET",alias="demo"):
    c,data=inputs()
    return p.make_profile(label,alias,c,data,capture(0,"control rest"),capture(4,"control press"),capture(0,"different button"))

def test_profile_roundtrip():
    x=profile()
    assert p.loads(json.dumps(x).encode())==x
    x["candidate"]["pressed"]=0
    with pytest.raises(ValueError):p.verify(x)

def test_reject_cross_trigger_and_reused_control():
    c,data=inputs()
    with pytest.raises(ValueError):
        p.make_profile("SET","demo",c,data,capture(0,"r"),capture(4,"p"),capture(4,"other"))
    with pytest.raises(ValueError):
        p.make_profile("SET","demo",c,data,data["rest_a"],capture(4,"p"),capture(0,"other"))

def test_replay_transitions():
    r=p.replay("(0) can0 123#0000\n(0.1) can0 123#0400\n(0.3) can0 123#0401\n(0.4) can0 123#0001",[profile()])
    assert [e["event"] for e in r["events"]]==["observed_released","press","release"]
    assert r["events"][-1]["observed_hold_s"]==pytest.approx(.3)
    assert r["buttons"][0]["last_observed"]=="released"

def test_gap_and_held_start():
    r=p.replay("(0) can0 123#0400\n(1) can0 123#0000\n(1.1) can0 123#0400\n(2) can0 123#0000",[profile()])
    assert [e["event"] for e in r["events"]]==["observed_pressed","signal_stale","observed_released","press","signal_stale","observed_released"]
    assert all(e["observed_hold_s"] is None for e in r["events"])

def test_no_timestamp_no_duration():
    r=p.replay("can0 123#0000\ncan0 123#0400\ncan0 123#0000",[profile()])
    assert not r["timestamped"] and r["events"][-1]["event"]=="release"
    assert all(e["seconds"] is None and e["observed_hold_s"] is None for e in r["events"])

def test_collisions_and_vehicle_mismatch():
    with pytest.raises(ValueError):p.replay("can0 123#0000",[profile(),profile("RES")])
    with pytest.raises(ValueError):p.replay("can0 123#0000",[profile(),profile("RES","other")])
