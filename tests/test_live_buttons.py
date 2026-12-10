from opel_decode import live_buttons as l, button_profiles as p, button_learner as b, canlog
import pytest

def profile(label,bit):
    def cap(value,tag):
        return "; "+tag+"\n"+"\n".join(f"can0 123#{value:02X}" for _ in range(3))
    data={name:cap(bit if name.startswith("press") else 0,name) for name in b.PHASES}
    candidate=b.analyze(data)["candidates"][0]
    return p.make_profile(label,"demo",candidate,data,cap(0,"rest"),cap(bit,"press"),cap(0,"other"))

def frame(raw):
    return canlog.parse("can0 123#"+raw)[0][0]

def test_live_transitions_and_expiry():
    d=l.LiveButtons([profile("SET",1),profile("RES",2)])
    d.feed(frame("00"),0)
    d.feed(frame("01"),.1)
    assert d.report()["states"]["SET"]=="pressed"
    d.tick(.7)
    assert all(x=="unknown" for x in d.report()["states"].values())
    d.feed(frame("00"),.8)
    d.close(.9)
    assert d.report()["closed"] and all(x=="unknown" for x in d.report()["states"].values())
    assert "press" in [x["event"] for x in d.report()["events"]]
    with pytest.raises(ValueError):d.feed(frame("00"),1)

def test_profile_gesture_bridge():
    frames=[]
    rows=[]
    guards={"light_off":1,"ignition_on":1,"cruise_active":0,"parking_brake":1,"speed":0,"rpm":0}
    mapping={k:("can0:456","guards",k) for k in guards}
    for i in range(50):
        ts=i/10
        byte=1 if 1<=i<=23 else 2 if 25<=i else 0
        f=canlog.Frame(i*2+1,ts,"can0",0x123,False,bytes([byte]))
        s=canlog.Frame(i*2+2,ts,"can0",0x456,False,b"\x00")
        frames.extend((f,s))
        for k,v in guards.items():
            rows.append({"id":"can0:456","message":"guards","signal":k,"line":s.line,"timestamp":ts,
                         "value":v,"unit":"km/h" if k=="speed" else "rpm" if k=="rpm" else None})
    r=l.gesture_replay(frames,rows,profile("SET",1),profile("RES",2),mapping)
    assert [x["event"] for x in r["events"]]==["open","close"]
    assert not r["write_enabled"]

def test_no_untimed_gesture():
    with pytest.raises(ValueError):
        l.gesture_replay([frame("00")],[],profile("SET",1),profile("RES",2),
                         {k:("can0:456","guards",k) for k in ("light_off","ignition_on","cruise_active","parking_brake","speed","rpm")})
