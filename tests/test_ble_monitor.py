import asyncio
from types import SimpleNamespace
import pytest
from opel_decode import ble_monitor as m

def test_parse():
    assert m.parse_monitor(b"123 00 04\r123 00 00\rSTOPPED\r>")=="ble 123#0004\nble 123#0000"
    for data in (b"BUFFER FULL\r>",b"123 0\r>",b"123 00",b"FFF 00\r>",b"123 00\r>bad",b"STOPPED\r>"):
        with pytest.raises(ValueError):m.parse_monitor(data)

def test_capture_and_allowlist():
    async def go():
        class Fake:
            buffer=None
            failed=False
            write=SimpleNamespace(properties=["write"])
            def __init__(self):
                self.client=self
                self.commands=[]
            async def _ok(self,cmd):
                self.commands.append(cmd)
            async def write_gatt_char(self,char,data,response):
                self.commands.append(data)
                if data==b"ATMA\r":
                    self.buffer.feed(None,b"123 00 04\r")
                elif data==b" ":
                    self.buffer.feed(None,b"STOPPED\r>")
        s=Fake()
        assert await m.capture_session(s,500,.01)=="ble 123#0004"
        assert s.commands[-3:]==["ATCSM1",b"ATMA\r",b" "]
        assert s.failed and s.buffer is None
        class Reject(Fake):
            async def _ok(self,cmd):
                if cmd=="ATCSM1":
                    raise OSError("unsupported")
                await super()._ok(cmd)
        r=Reject()
        with pytest.raises(OSError):
            await m.capture_session(r,500,.01)
        assert b"ATMA\r" not in r.commands
    asyncio.run(go())


def test_stream_observer():
    async def go():
        class Fake:
            buffer=None
            failed=False
            is_connected=True
            write=SimpleNamespace(properties=["write"])
            def __init__(self):
                self.client=self
            async def _ok(self,cmd):
                pass
            async def write_gatt_char(self,char,data,response):
                if data==b"ATMA\\r":
                    self.buffer.feed(None,b"123 00 04\\r")
                elif data==b" ":
                    self.buffer.feed(None,b"STOPPED\\r>")
        seen=[]
        def observe(frames,now):
            seen.extend(f.data for f in frames)
        result=await m.capture_session(Fake(),500,.01,observe)
        assert result=="ble 123#0004" and seen==[bytes.fromhex("0004")]
    asyncio.run(go())
