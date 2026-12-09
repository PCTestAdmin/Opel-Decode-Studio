import pytest
from opel_decode import gesture_lab as g

M={r:("demo:123","synthetic",r) for r in g.ROLES}
BASE={"light_off":1,"set_pressed":0,"res_pressed":0,"ignition_on":1,
      "cruise_active":0,"parking_brake":1,"speed":0,"rpm":0}

def frame(ts,**changes):
    values={**BASE,**changes}
    return [{"timestamp":ts,"id":"demo:123","message":"synthetic","signal":r,
             "value":v,"unit":"km/h" if r=="speed" else "rpm" if r=="rpm" else None,
             "line":round(ts*100)+1} for r,v in values.items()]

def held(begin,end,**changes):
    return [r for i in range(begin,end+1) for r in frame(i/10,**changes)]

def test_open_close_and_no_repeat():
    data=frame(0)+held(1,30,set_pressed=1)+frame(3.1)+held(32,60,res_pressed=1)
    events=g.analyze(data,M)["events"]
    assert [(e["event"],e["reason"]) for e in events]==[("open","set_hold"),("close","res_hold")]

def test_no_open_if_held_on_start():
    assert not g.analyze(held(0,30,set_pressed=1),M)["events"]

def test_short_press():
    assert not g.analyze(frame(0)+held(1,19,set_pressed=1)+frame(2),M)["events"]

@pytest.mark.parametrize("changes",[{"speed":1},{"rpm":800},{"parking_brake":0},{"cruise_active":1},{"ignition_on":0},{"light_off":0}])
def test_safety_closes(changes):
    data=frame(0)+held(1,22,set_pressed=1)+frame(2.3,**changes)
    r=g.analyze(data,M)
    assert r["events"][-1]["reason"]=="safety_condition_lost"
    assert r["virtual_menu_at_last_sample"]=="closed"

def test_gap_and_stale():
    data=frame(0)+held(1,10,set_pressed=1)+held(20,50,set_pressed=1)
    assert not g.analyze(data,M)["events"]
    data=frame(0)+held(1,22,set_pressed=1)
    for i in range(23,30):
        data += [r for r in frame(i/10,set_pressed=1) if r["signal"]!="speed"]
    assert g.analyze(data,M)["events"][-1]["reason"]=="stale_signal"

def test_simultaneous_and_switch_without_release():
    assert not g.analyze(frame(0)+held(1,30,set_pressed=1,res_pressed=1),M)["events"]
    assert not g.analyze(frame(0)+held(1,10,res_pressed=1)+held(11,40,set_pressed=1),M)["events"]

def test_invalid_mapping_and_values():
    with pytest.raises(ValueError):g.analyze(frame(0),{**M,"rpm":M["speed"]})
    with pytest.raises(ValueError):g.analyze(frame(0,light_off=3),M)
    with pytest.raises(ValueError):g.analyze(frame(1)+frame(0),M)
