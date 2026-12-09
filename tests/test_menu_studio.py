import pytest
from opel_decode import menu_studio as m

def test_named_values():
    data=b'<IPC><Parameter name="P_NG_PERFORMANCE_APPLICATION_ENABLE" value="1"/><Parameter><Name>P_PERFORMANCE_TIMER_MENU_PRESENT</Name><CurrentValue>false</CurrentValue></Parameter></IPC>'
    r=m.inspect_xml(data)
    assert r["states"]=={"performance":"enabled","performance_timer":"disabled"}
    assert not r["write_enabled"]

def test_default_not_current():
    r=m.inspect_xml(b'<IPC><Parameter name="P_NG_PERFORMANCE_APPLICATION_ENABLE"><DefaultValue>1</DefaultValue></Parameter></IPC>')
    assert r["states"]["performance"]=="unknown"

def test_conflicting():
    r=m.inspect_xml(b'<IPC><Parameter name="P_NG_PERFORMANCE_APPLICATION_ENABLE" value="1"/><Parameter name="P_NG_PERFORMANCE_APPLICATION_ENABLE" value="0"/></IPC>')
    assert r["states"]["performance"]=="conflict"

def test_bad_xml():
    for data in [b'<!DOCTYPE x [<!ENTITY x "a">]><x/>',b'<x>',b'\x00',b'']:
        with pytest.raises(ValueError): m.inspect_xml(data)

def test_plan():
    r=m.plan({"performance":"disabled"},{"performance":True,"eco":True})
    assert r["changes"][0]["action"]=="requested change"
    assert r["changes"][1]["action"]=="confirm existing state"
    assert not r["write_enabled"]
    with pytest.raises(ValueError): m.plan({},{"unknown":True})
