import pytest
from opel_decode import coding_database as c

P="P_BATTERY_MENU_PRESENT"
def xml(value,did="00A3"):
    return f'<DID id="{did}" DID="{did}"><Parameter><ParameterName>{P}</ParameterName><Value>{value}</Value></Parameter></DID>'.encode()

def test_catalog():
    assert len(c.catalog("Insignia A UDD"))==18
    assert not any(r["profile_match"] or r["firmware_verified"] for r in c.catalog("Insignia A UDD"))
    assert sum(r["profile_match"] for r in c.catalog("Insignia A UHS"))==4

def test_xml_and_did():
    r=c.inspect_xml(xml("01"),"Insignia A UDD")["matches"][0]
    assert r["raw_values"]==["01"] and r["did_status"]=="matches_source"
    assert not r["profile_match"] and not r["vehicle_state_verified"]
    assert c.inspect_xml(xml("01","00A5"),"Insignia A UHS")["matches"][0]["did_status"]=="conflict"

def test_definition_not_current():
    s=f'<Parameter><ParameterName>{P}</ParameterName><ConfData><ConfigData Value="01"/></ConfData><ServiceSection><Interpretation Value="00"/></ServiceSection></Parameter>'.encode()
    assert c.inspect_xml(s,"Insignia A UHS")["matches"][0]["observation_status"]=="no_explicit_value"

def test_comparison():
    r=c.compare(xml("00"),xml("01"),"Insignia A UDD")
    assert r["rows"][0]["status"]=="changed" and r["rows"][0]["original_reference"]=="00"
    assert c.compare(xml("00"),xml("01","00A5"),"Insignia A UDD")["rows"][0]["status"]=="unresolved"
    assert not r["write_enabled"]

def test_duplicate_and_invalid_xml():
    s=b"<root>"+xml("00")+xml("01")+b"</root>"
    assert all(r["observation_status"]=="ambiguous" for r in c.inspect_xml(s,"Insignia A UDD")["matches"])
    with pytest.raises(ValueError):c.inspect_xml(b"<!DOCTYPE x><x/>","Insignia A UDD")

def test_did_response():
    r=c.inspect_response("62 00 A3 01 02","Insignia A UDD")
    assert r["data_bytes"]==2 and r["decoded_fields"] is None and r["name_hints"]
    with pytest.raises(ValueError):c.inspect_response("7F 22 31","Insignia A UDD")


def test_did_container_and_invalid_context():
    good=f'<DID id="00A3"><Parameter name="{P}" value="01"/></DID>'.encode()
    bad=f'<DID id="wrong"><Parameter name="{P}" value="01"/></DID>'.encode()
    assert c.inspect_xml(good,"Insignia A UDD")["matches"][0]["did_status"]=="matches_source"
    assert c.inspect_xml(bad,"Insignia A UDD")["matches"][0]["did_status"]=="conflict"

def test_definition_context_and_default():
    data=b'<ModificationItem IDREF="DID00a1"><Parameter><ParameterName>P_NG_PERFORMANCE_APPLICATION_ENABLE</ParameterName><ParamDefaultValue>01</ParamDefaultValue><BitLength>1</BitLength><Value>00</Value></Parameter></ModificationItem>'
    r=c.inspect_xml(data,"Insignia A UDD")["matches"][0]
    assert r["did_status"]=="matches_source"
    assert r["definition_defaults"]==["01"] and r["definition_bit_lengths"]==["1"]
    assert r["observation_status"]=="definition_only"
