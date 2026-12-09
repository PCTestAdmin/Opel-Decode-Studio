from opel_decode import config_diff as d
import pytest

P="P_NG_PERFORMANCE_APPLICATION_ENABLE"
Q="P_PERFORMANCE_TIMER_MENU_PRESENT"

def xml(*fields):
    return ("<IPC>"+"".join(f'<Parameter name="{name}" value="{value}"/>' for name,value in fields)+"</IPC>").encode()

def test_states_and_added_removed():
    r=d.compare(xml((P,"0")),xml((P,"1"),(Q,"true")))
    assert r["counts"]["state_changed"]==1 and r["counts"]["added"]==1
    assert r["rows"][0]["before_values"]==["0"]
    assert not r["write_enabled"]
    assert d.compare(xml((P,"0")),xml())["counts"]["removed"]==1

def test_representation_and_duplicate():
    assert d.compare(xml((P,"1")),xml((P,"true")))["counts"]["representation_changed"]==1
    assert d.compare(xml((P,"0"),(P,"0")),xml((P,"1")))["counts"]["unresolved"]==1

def test_unknown_and_identical():
    a=xml(("UNRELATED","1"))
    r=d.compare(a,a)
    assert r["identical_files"] and not r["rows"]
    assert d.compare(xml((P,"invalid")),xml((P,"0")))["counts"]["unresolved"]==1

def test_malformed():
    with pytest.raises(ValueError):
        d.compare(b"<!DOCTYPE x><x/>",xml())
