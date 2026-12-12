"""Vgate iCar Pro BLE / ELM327 read-only IPC transport.

No arbitrary ECU-command console. BLE characteristic writes carry adapter setup
and allowlisted identification requests only. No configuration programming.
"""
import asyncio
import re
from . import customizer as c, canlog, isotp

def uuid(short):
    return f"0000{short}-0000-1000-8000-00805f9b34fb"

# Known serial-bridge profiles; select only actual advertised properties.
PROFILES = (
    ("Vgate/Vlink", "e7810a71-73ae-499d-8c15-faa9aef0c3f2",
     ("bef8d6c9-9c21-4c9e-b632-bd58c1009f9f",)),
    ("18F0", uuid("18f0"), (uuid("2af0"), uuid("2af1"))),
    ("FFF0", uuid("fff0"), (uuid("fff1"), uuid("fff2"))),
    ("FFE0", uuid("ffe0"), (uuid("ffe1"),)),
)
NAME = re.compile(r"vgate|icar|vlink|elm327|obd", re.I)

def select_profile(services):
    matches=[]
    for label, service_id, ids in PROFILES:
        for service in services:
            if service.uuid.lower()!=service_id:
                continue
            chars=[x for x in service.characteristics if x.uuid.lower() in ids]
            notify=[x for x in chars if set(x.properties)&{"notify","indicate"}]
            write=[x for x in chars if set(x.properties)&{"write","write-without-response"}]
            if len(notify)==1 and len(write)==1:
                matches.append((label,notify[0],write[0]))
    if len(matches)!=1:
        raise ValueError("No unique supported BLE serial profile; inspect adapter firmware")
    return matches[0]

async def scan(seconds=6):
    from bleak import BleakScanner
    found=await BleakScanner.discover(timeout=seconds,return_adv=True)
    known={x[1] for x in PROFILES}
    return sorted([{"name":adv.local_name or dev.name or "Unknown",
                    "address":dev.address,"rssi":adv.rssi}
                   for dev,adv in found.values()
                   if NAME.search(adv.local_name or dev.name or "") or
                      known.intersection(x.lower() for x in adv.service_uuids)],
                   key=lambda r:r["rssi"],reverse=True)

class PromptBuffer:
    def __init__(self):
        self.data=bytearray()
        self.event=asyncio.Event()
        self.invalid=False
    def feed(self, _sender, data):
        if len(self.data)+len(data)>65536:
            self.invalid=True
            self.event.set()
            return
        self.data.extend(data)
        if b">" in self.data:
            self.event.set()
    async def response(self, timeout):
        await asyncio.wait_for(self.event.wait(),timeout)
        if self.invalid or self.data.count(b">")!=1:
            raise OSError("Invalid or oversized ELM response")
        raw,tail=bytes(self.data).split(b">",1)
        if tail.strip():
            raise OSError("Unexpected trailing ELM data")
        return raw.decode("ascii",errors="strict").strip()

def lines(raw, command):
    echo=command.replace(" ","").upper()
    return [s.strip().upper() for s in raw.splitlines() if s.strip()
            and s.strip().replace(" ","").upper()!=echo]

def decode_response(raw, command, response_id):
    """ELM ATH1 ATS1 ATD0 CAF1 response: strict classical CAN frame lines."""
    rx=response_id.upper()
    text=[]
    records=lines(raw,command)
    if records==["NO DATA"]:
        return None
    for line in records:
        tokens=line.split()
        if len(tokens)<2 or tokens[0]!=rx or not all(re.fullmatch(r"[0-9A-F]{2}",x) for x in tokens[1:]) or len(tokens)>9:
            raise ValueError("Unexpected ELM response/header/format: "+line[:80])
        text.append("ble "+rx+"#"+"".join(tokens[1:]))
    if not text:
        raise ValueError("Empty ELM response")
    frames,errors,total=canlog.parse("\n".join(text))
    if total:
        raise ValueError("Malformed CAN frames")
    result=isotp.reassemble(frames,response_ids={(int(rx,16),len(rx)==8)})
    if result["errors"] or len(result["messages"])!=1:
        raise ValueError("Incomplete or ambiguous ISO-TP response")
    return bytes.fromhex(result["messages"][0]["payload"])

def validate_ipc(rx,tx,rate):
    # Only normal-addressed 11-bit ISO 15765 on the adapter's standard CAN pins.
    if not all(isinstance(x,str) and len(x)==3 for x in (rx,tx)):
        raise ValueError("BLE IPC mode supports only documented 11-bit normal addressing")
    a,b=c.can_id(rx),c.can_id(tx)
    if a==b or rate not in (250,500):
        raise ValueError("Distinct physical IDs and documented 250/500 kbit/s required")

class ElmSession:
    def __init__(self, client, notify, write):
        self.client,self.notify,self.write=client,notify,write
        self.buffer=None
        self.failed=False
    def receive(self,sender,data):
        if self.buffer is not None:
            self.buffer.feed(sender,data)
    async def _command(self,command,timeout=5):
        if self.failed:
            raise OSError("Session invalid; reconnect")
        # Commands are generated internally, never from a console.
        if self.buffer is not None:
            raise RuntimeError("Concurrent ELM command")
        self.buffer=PromptBuffer()
        try:
            await asyncio.wait_for(self.client.write_gatt_char(self.write,
                (command+"\r").encode("ascii"),response="write" in self.write.properties),timeout)
            return await self.buffer.response(timeout)
        except BaseException:
            self.failed=True
            raise
        finally:
            self.buffer=None
    async def _ok(self,cmd):
        raw=await self._command(cmd)
        if lines(raw,cmd)!=["OK"]:
            self.failed=True
            raise OSError(f"Adapter rejected {cmd}: {raw[:100]}")
    async def identify_adapter(self):
        # Local adapter commands only; no CAN traffic.
        await self._ok("ATE0")
        version=await self._command("ATI")
        if not version or not re.search(r"ELM|VGATE|VLINK",version,re.I):
            raise OSError("Adapter did not identify as ELM-compatible")
        voltage=await self._command("ATRV")
        return {"version":version,"voltage_raw":voltage}
    async def read_ipc(self,rx,tx,rate):
        validate_ipc(rx,tx,rate)
        rx,tx=rx.upper(),tx.upper()
        # AT commands configure the adapter, not ECU memory.
        for cmd in ("ATD","ATE0","ATL0","ATS1","ATH1","ATD0","ATCAF1","ATCFC1",
                    "ATTP"+("6" if rate==500 else "8"),"ATSH"+tx,"ATCRA"+rx):
            await self._ok(cmd)
        out=[]
        for did in c.READ_DIDS:
            cmd=f"22{did:04X}"
            try:
                raw=await self._command(cmd)
                body=decode_response(raw,cmd,rx)
                if body is None:
                    out.append({"did":f"{did:04X}","status":"no_data"})
                    break
                if len(body)==3 and body[:2]==b"\x7f\x22":
                    out.append({"did":f"{did:04X}","status":"negative_response","nrc":f"{body[2]:02X}"})
                    if body[2] in (0x21,0x78):
                        break
                elif body[:3]==b"\x62"+did.to_bytes(2,"big"):
                    out.append({**c.identity(body),"status":"ok"})
                else:
                    raise ValueError("Response DID/service mismatch")
            except (OSError,ValueError,TimeoutError) as exc:
                out.append({"did":f"{did:04X}","status":"transport_error","detail":str(exc)})
                break
            await asyncio.sleep(.1)
        return out

async def run(address, ipc=None, recording=None, health_profile=None, dpf_recording=None):
    """One bounded, explicitly initiated BLE session; always disconnect."""
    if not isinstance(address,str) or not 1<=len(address)<=64:
        raise ValueError("Select an adapter from the scan")
    if sum(x is not None for x in (ipc,recording,health_profile,dpf_recording))>1:
        raise ValueError("Choose only one acquisition mode")
    if ipc is not None:
        validate_ipc(*ipc)
    if health_profile is not None:
        from . import multibrand
        multibrand.verify_profile(health_profile)
    from bleak import BleakClient, BleakScanner
    dev=await BleakScanner.find_device_by_address(address,timeout=10)
    if dev is None:
        raise OSError("Adapter not found; scan again, wake it, close other OBD apps")
    async with BleakClient(dev,timeout=15) as client:
        label,notify,write=select_profile(client.services)
        session=ElmSession(client,notify,write)
        await client.start_notify(notify,session.receive)
        try:
            info=await session.identify_adapter()
            report={"profile":label,**info}
            if ipc is not None:
                report["records"]=await session.read_ipc(*ipc)
            if recording is not None:
                from .workshop import collect
                report["recording"]=await collect(session,*recording)
            if health_profile is not None:
                report["health"]=await multibrand.scan(session,health_profile)
            if dpf_recording is not None:
                from .dpf_pro import collect
                report["dpf"]=await collect(session,*dpf_recording)
            return report
        finally:
            if client.is_connected:
                await client.stop_notify(notify)
