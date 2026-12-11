import pytest
from opel_decode import ipc_config as m, customizer, transport_uds as tr

P="Insignia A UDD"
XML=b'''<ipc-definition schema="1" profile="Insignia A UDD" f188="53" f189="31" f191="48">
<parameter name="P_TEST_DISPLAY" did="00A3" default="0">
<rule all="UDD" none="UHS" value="1"/>
</parameter>
</ipc-definition>'''

def test_neutral_preview_and_identity():
    d=m.inspect_definition(XML,P)
    assert len(d["fields"])==1
    assert d["fields"][0]["dids"]==["00A3"]
    fp=m.fingerprint(customizer.import_payloads("62 F188 53\n62 F189 31\n62 F191 48"))
    rp=m.import_rpos(b"UDD, ABC")
    report=m.assess(P,d,fp,rp,True)
    assert report["status"]=="declared_identity_match_only"
    assert report["preview"]["rows"][0]["computed_reference"]=="1"
    assert not report["write_enabled"]
    assert report["preview"]["rows"][0]["live_original_value"] is None
    assert m.assess(P,d,fp,rp,False)["preview"]["rows"][0]["status"]=="unresolved"
    assert m.assess(P,d,fp,rp,True,"39105368")["status"]=="conflict"

def test_vendor_inventory_not_executable():
    raw=b'''<root><ModificationItem IDRef="DID00A3">
    <ConfData><ParamName>P_TEST_UNKNOWN</ParamName><ParamDefaultValue>0</ParamDefaultValue>
    <BitLength>1</BitLength><Interpretation value="1"><RPO>UDD</RPO></Interpretation>
    </ConfData></ModificationItem></root>'''
    d=m.inspect_definition(raw,P)
    f=d["fields"][0]
    assert f["parameter"]=="P_TEST_UNKNOWN" and f["dids"]==["00A3"]
    assert f["defaults"]==["0"] and f["rpo_hints"]==["UDD"]
    assert m.resolve_preview(d,m.import_rpos(b"UDD"),True)["status"]=="vendor_rules_not_interpreted"
    assert not d["write_enabled"]

def test_rpo_and_xml_reject_ambiguous():
    assert m.import_rpos(b"<BuildRecord><VIN>PRIVATE</VIN><RPO code='UDD'/></BuildRecord>")["codes"]==["UDD"]
    with pytest.raises(ValueError):m.import_rpos(b"THIS_IS_NOT_A_CODE")
    with pytest.raises(ValueError):m.inspect_definition(b"<!DOCTYPE x [<!ENTITY e 'x'>]><x/>",P)
    with pytest.raises(ValueError):m.fingerprint(customizer.import_payloads("62 F188 53"))
    with pytest.raises(ValueError):m.fingerprint(customizer.import_payloads("62 F188 53\n62 F188 54\n62 F189 31\n62 F191 48"))

def test_rule_conflict():
    d=m.inspect_definition(XML.replace(b'</parameter>',b'<rule all="UDD" value="2"/></parameter>'),P)
    assert m.resolve_preview(d,m.import_rpos(b"UDD"),True)["rows"][0]["status"]=="conflict"

class FakeConn:
    def __init__(self,reply):
        self.sent=[]
        self.reply=reply
    def send(self,data,timeout=None):
        self.sent.append(data)
    def wait_frame(self,timeout=None,exception=False):
        return self.reply

def test_transport_read_and_fail_closed():
    f=FakeConn(bytes.fromhex("62F1880102"))
    r=tr.ReadOnlyConnection(f)
    assert r.send(bytes.fromhex("22F188"))==3
    assert r.recv(4096)==f.reply
    assert len(f.sent)==1
    with pytest.raises(ValueError):r.send(bytes.fromhex("2E00A301"))
    assert len(f.sent)==1
    with pytest.raises(OSError):r.send(bytes.fromhex("2200A3"))

@pytest.mark.parametrize("reply",["7F2231","7F2278","62F18901","62F188"])
def test_negative_unexpected_reply(reply):
    r=tr.ReadOnlyConnection(FakeConn(bytes.fromhex(reply)))
    r.send(bytes.fromhex("22F188"))
    with pytest.raises((ValueError,OSError)):r.recv(4096)
    with pytest.raises(OSError):r.send(bytes.fromhex("22F189"))

def test_virtual_can_library_path():
    import can
    import uuid
    import threading
    channel="ipc-test-"+uuid.uuid4().hex
    address,_,_=tr._address("456","123")
    with can.Bus(interface="virtual",channel=channel) as client, can.Bus(interface="virtual",channel=channel) as ecu:
        def reply():
            frame=ecu.recv(timeout=2)
            if frame and frame.arbitration_id==0x123 and bytes(frame.data[:4])==b"\x03\x22\xf1\x88":
                ecu.send(can.Message(arbitration_id=0x456,is_extended_id=False,data=b"\x05\x62\xf1\x88\x01\x02"))
        worker=threading.Thread(target=reply,daemon=True)
        worker.start()
        try:
            with tr._connect_bus(client,address) as transport:
                assert transport.send(bytes.fromhex("22F188"))==3
                assert transport.recv(4096)==bytes.fromhex("62F1880102")
        finally:
            worker.join(timeout=3)
