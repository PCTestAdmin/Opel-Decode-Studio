import pytest
from opel_decode import flight_recorder as f, canlog

def frames(text):
    return canlog.parse(text)[0]

def test_timing_and_interfaces():
    r=f.timing(frames("(0.0) can0 123#00\n(0.1) can0 123#01\n(0.2) can0 123#02\n(1.0) can0 123#03\n(1.0) can1 123#00"))
    assert r[0]["rate_hz"]==3
    assert r[0]["median_interval_ms"]==pytest.approx(100)
    assert r[0]["long_intervals"]==1
    assert r[1]["rate_hz"] is None

def test_missing_or_reverse_timestamps():
    for text in ("can0 123#00\ncan0 123#01","(2) can0 123#00\n(1) can0 123#01"):
        r=f.timing(frames(text))[0]
        assert not r["timing_valid"] and r["rate_hz"] is None

def test_compare():
    a=f.timing(frames("(0) can0 123#00\n(1) can0 123#00\n(2) can0 456#00"))
    b=f.timing(frames("(0) can0 123#0001\n(0.5) can0 123#0001\n(1) can0 789#00"))
    r=f.compare_sessions(a,b)
    assert r[0]["rate_delta_hz"]==1 and r[0]["payload_lengths_changed"]
    assert [x["status"] for x in r]==["shared","only_a","only_b"]

def series():
    return [{"seconds":t,"line":i+1,"value":v,"unit":"rpm"} for i,(t,v) in enumerate([(0,0),(.1,10),(.2,12),(.3,5),(3,12)])]

def test_threshold_gap():
    r=f.threshold_events(series(),10)
    assert [x["event"] for x in r["events"]]==["enter","exit","gap","observed_active"]
    assert f.signal_summary(series())["max"]==12

def test_threshold_limit():
    data=[{"seconds":i/10,"line":i+1,"value":i%2,"unit":None} for i in range(1000)]
    r=f.threshold_events(data,.5)
    assert r["truncated"] and len(r["events"])==500 and r["event_count"]==999

def test_signal_series():
    rows=[{"id":"can0:123","message":"Demo","signal":"RPM","timestamp":t,"line":i+1,"value":i,"unit":"rpm"} for i,t in enumerate([10,11,12])]
    assert f.signal_series(rows,("can0:123","Demo","RPM"))[-1]["seconds"]==2
    rows[-1]["timestamp"]=None
    with pytest.raises(ValueError):f.signal_series(rows,("can0:123","Demo","RPM"))
