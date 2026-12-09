import asyncio
from types import SimpleNamespace as NS
import pytest
from opel_decode import vgate_ble as b

def char(u,p):
    return NS(uuid=u,properties=p)

def test_profile():
    n=char(b.uuid("2af0"),["notify"])
    w=char(b.uuid("2af1"),["write-without-response"])
    assert b.select_profile([NS(uuid=b.uuid("18f0"),characteristics=[n,w])])==("18F0",n,w)
    with pytest.raises(ValueError): b.select_profile([])
    both=char(b.PROFILES[0][2][0],["notify","write"])
    assert b.select_profile([NS(uuid=b.PROFILES[0][1],characteristics=[both])])[1:] == (both,both)

def test_prompt_chunks():
    async def go():
        p=b.PromptBuffer()
        p.feed(None,b"ELM")
        p.feed(None,b"327 v2.3\r>")
        assert await p.response(.1)=="ELM327 v2.3"
        p=b.PromptBuffer()
        p.feed(None,b"OK>garbage")
        with pytest.raises(OSError): await p.response(.1)
    asyncio.run(go())

def test_elm_frames():
    assert b.decode_response("22F187\r456 05 62 F1 87 41 42 00 00","22F187","456")==bytes.fromhex("62 F187 4142")
    raw="456 10 0A 62 F1 88 41 42 43\r456 21 44 45 46 47 00 00 00"
    assert b.decode_response(raw,"22F188","456")==bytes.fromhex("62 F188 41424344454647")
    assert b.decode_response("NO DATA","22F187","456") is None
    with pytest.raises(ValueError): b.decode_response("457 05 62 F1 87 41 42","22F187","456")
    with pytest.raises(ValueError): b.decode_response(raw.replace("21 ","22 "),"22F188","456")

def test_validate():
    b.validate_ipc("456","455",500)
    for args in [("456","456",500),("7DF","455",500),("456","455",33),("00000456","455",500)]:
        with pytest.raises(ValueError): b.validate_ipc(*args)

def test_mock_session():
    async def go():
        class Client:
            async def write_gatt_char(self,char,data,response):
                cmd=data.decode().strip()
                sent.append(cmd)
                reply={"ATI":"ELM327 v2.3","ATRV":"12.5V","22F187":"456 05 62 F1 87 41 42","22F188":"NO DATA"}.get(cmd,"OK")
                session.receive(None,bytearray((reply+"\r>").encode()))
        sent=[]
        session=b.ElmSession(Client(),None,NS(properties=["write"]))
        assert (await session.identify_adapter())["voltage_raw"]=="12.5V"
        r=await session.read_ipc("456","455",500)
        assert r[0]["text"]=="AB" and r[1]["status"]=="no_data"
        assert [x for x in sent if not x.startswith("AT")]==["22F187","22F188"]
    asyncio.run(go())
