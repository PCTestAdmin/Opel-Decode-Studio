"""Experimental bounded ELM BLE monitor; adapter commands only.

A successful AT CSM1 response is not proof of actual hardware silent operation.
Use only after independently validating the adapter on a suitable bench.
No diagnostic requests, arbitrary commands, or CAN frame transmissions.
"""
import asyncio
import re
from . import vgate_ble, canlog

MAX_BYTES=256*1024
FRAME=re.compile(r"([0-9A-F]{3})((?: [0-9A-F]{2}){0,8})")

def parse_monitor(raw):
    """ATH1 ATS1 ATD0 ATCAF0, classical standard CAN, no inferred timestamps."""
    try:
        text=raw.decode("ascii")
    except UnicodeError as e:
        raise ValueError("Non-ASCII monitor data") from e
    if text.count(">")!=1:
        raise ValueError("Missing or repeated monitor prompt")
    body,tail=text.split(">",1)
    if tail.strip():
        raise ValueError("Unexpected data after monitor prompt")
    rows=[]
    for line in body.splitlines():
        s=line.strip().upper()
        if not s:
            continue
        if s=="STOPPED":
            continue
        match=FRAME.fullmatch(s)
        if not match:
            raise ValueError("Incomplete or unsupported monitor output: "+s[:80])
        ident,payload=match.groups()
        if int(ident,16)>0x7ff:
            raise ValueError("Invalid 11-bit CAN ID")
        rows.append("ble "+ident+"#"+payload.replace(" ",""))
    if not rows:
        raise ValueError("No complete CAN frames observed")
    result="\n".join(rows)
    _,_,errors=canlog.parse(result)
    if errors:
        raise ValueError("Invalid monitored frames")
    return result

class MonitorBuffer:
    def __init__(self):
        self.data=bytearray()
        self.done=asyncio.Event()
        self.overflow=False
    def feed(self,sender,data):
        if len(self.data)+len(data)>MAX_BYTES:
            self.overflow=True
            self.done.set()
            return
        self.data.extend(data)
        if b">" in self.data:
            self.done.set()

async def capture_session(session,rate,seconds=4):
    if rate not in (250,500) or not 0<seconds<=8:
        raise ValueError("Confirmed standard CAN bitrate and bounded window required")
    # All commands configure the adapter itself, not the vehicle. Do not start
    # monitoring if any command, including silent mode, is rejected.
    for cmd in ("ATD","ATE0","ATL0","ATS1","ATH1","ATD0","ATCAF0","ATCFC0",
                "ATTP"+("6" if rate==500 else "8"),"ATCSM1"):
        await session._ok(cmd)
    if session.buffer is not None or session.failed:
        raise OSError("Invalid adapter session")
    buf=MonitorBuffer()
    session.buffer=buf
    client=session.client
    response="write" in session.write.properties
    async def write(data):
        await asyncio.wait_for(client.write_gatt_char(session.write,data,response=response),3)
    started=False
    try:
        started=True
        await write(b"ATMA\r")
        try:
            await asyncio.wait_for(buf.done.wait(),seconds)
        except asyncio.TimeoutError:
            pass
        else:
            raise OSError("Monitor stopped early or overflowed; capture discarded")
        # ELM monitor terminates on any received character. Space is deliberately
        # not a carriage return (which could repeat an earlier command).
        await write(b" ")
        await asyncio.wait_for(buf.done.wait(),3)
        if buf.overflow:
            raise OSError("Monitor buffer limit exceeded")
        return parse_monitor(bytes(buf.data))
    finally:
        if started and b">" not in buf.data:
            try:
                await write(b" ")
            except Exception:
                pass
        session.buffer=None
        session.failed=True  # no reuse of a streaming session

async def capture(address,rate):
    if not isinstance(address,str) or not 1<=len(address)<=64:
        raise ValueError("Select an adapter from the scan")
    if rate not in (250,500):
        raise ValueError("Confirmed CAN bitrate required")
    from bleak import BleakClient, BleakScanner
    dev=await BleakScanner.find_device_by_address(address,timeout=10)
    if dev is None:
        raise OSError("Adapter not found")
    async with BleakClient(dev,timeout=15) as client:
        _,notify,write=vgate_ble.select_profile(client.services)
        session=vgate_ble.ElmSession(client,notify,write)
        await client.start_notify(notify,session.receive)
        try:
            return await capture_session(session,rate)
        finally:
            if client.is_connected:
                await client.stop_notify(notify)
