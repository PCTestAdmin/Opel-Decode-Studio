import pytest
from opel_decode import button_learner as b

def capture(value,noise=0,iface="can0"):
    return "\n".join(f"{iface} 123#{value:02X}{(i+noise)%256:02X}" for i in range(8))

def phases():
    return dict(zip(b.PHASES,[capture(0),capture(4),capture(0),capture(4),capture(0)]))

def test_repeat_and_noise():
    r=b.analyze(phases())
    assert r["candidate_count"]==1
    c=r["candidates"][0]
    assert (c["byte_index"],c["bit_index_lsb0"],c["rest"],c["pressed"])==(0,2,0,1)
    assert b.check_candidate(capture(4),c)["result"]=="press_pattern"
    assert b.check_candidate(capture(0),c)["result"]=="rest_pattern"
    assert b.check_candidate(capture(4,iface="can1"),c)["result"]=="insufficient"

def test_active_low():
    data=dict(zip(b.PHASES,[capture(4),capture(0),capture(4),capture(0),capture(4)]))
    assert b.analyze(data)["candidates"][0]["pressed"]==0

def test_nonrepeat_and_missing_channel():
    p=phases();p["press_b"]=capture(0)
    assert not b.analyze(p)["candidates"]
    p=phases();p["rest_c"]=capture(0,iface="can1")
    assert not b.analyze(p)["candidates"]

def test_short_and_invalid():
    p=phases();p["rest_c"]="can0 123#0000"
    assert not b.analyze(p)["candidates"]
    p["rest_c"]="bad"
    with pytest.raises(ValueError): b.analyze(p)
