"""Bounded receive-only Linux SocketCAN button observation.

No interface reconfiguration, no send calls. Listen-only mode is checked before
opening and periodically during observation. Driver state is not independent
electrical verification. Host receive times are not CAN hardware timestamps.
"""
import json
import re
import socket
import struct
import subprocess
import sys
import time
from . import canlog, live_buttons

MAX_SECONDS=300
MAX_FRAMES=100000
IFACE=re.compile(r"[A-Za-z][A-Za-z0-9_.-]{0,14}")
FRAME=struct.Struct("=IB3x8s")

def validate_link(data,interface):
    if not isinstance(data,list) or len(data)!=1:
        raise ValueError("Expected one CAN interface")
    entry=data[0]
    info=entry.get("linkinfo",{})
    details=info.get("info_data",{})
    modes=details.get("ctrlmode",[])
    if entry.get("ifname")!=interface or "UP" not in entry.get("flags",[]) or info.get("info_kind")!="can":
        raise ValueError("Physical CAN interface must already be up")
    if not isinstance(modes,list) or "LISTEN-ONLY" not in modes or any(x in modes for x in ("LOOPBACK","FD")):
        raise ValueError("Classical CAN listen-only mode required")
    if details.get("state") not in ("ERROR-ACTIVE","ERROR-WARNING","ERROR-PASSIVE"):
        raise ValueError("CAN controller state unavailable or unsuitable")
    return {"interface":interface,"controller_state":details["state"],"listen_only_reported":True,
            "write_enabled":False}

def inspect(interface):
    if not isinstance(interface,str) or not IFACE.fullmatch(interface):
        raise ValueError("Invalid interface name")
    if not sys.platform.startswith("linux") or not hasattr(socket,"AF_CAN"):
        raise OSError("SocketCAN mode requires Linux")
    result=subprocess.run(["ip","-details","-json","link","show","dev",interface],
                          capture_output=True,text=True,timeout=2,check=True)
    return validate_link(json.loads(result.stdout),interface)

def decode_frame(raw,interface,line):
    if len(raw)!=FRAME.size:
        raise ValueError("Unsupported CAN frame size")
    ident,length,data=FRAME.unpack(raw)
    if ident&0x60000000:  # RTR or error frame: not button data.
        return None
    extended=bool(ident&0x80000000)
    arb=ident&0x1fffffff
    if length>8 or (not extended and arb>0x7ff):
        raise ValueError("Invalid classical CAN frame")
    return canlog.Frame(line,None,interface,arb,extended,data[:length])

def monitor(interface,profiles,seconds=60,observer=None):
    if type(seconds) is not int or not 1<=seconds<=MAX_SECONDS:
        raise ValueError("Observation window must be 1–300 seconds")
    info=inspect(interface)
    engine=live_buttons.LiveButtons(profiles)
    if any(p["candidate"]["channel"].rsplit(":",1)[0]!=interface for p in profiles):
        raise ValueError("Profile interface does not match; use evidence from this interface")
    start=time.monotonic()
    next_check=start+1
    next_view=start
    count=0
    reason="duration"
    try:
        with socket.socket(socket.AF_CAN,socket.SOCK_RAW,socket.CAN_RAW) as sock:
            sock.bind((interface,))
            sock.settimeout(.1)
            while time.monotonic()-start<seconds:
                now=time.monotonic()
                if now>=next_check:
                    inspect(interface)
                    next_check=now+1
                try:
                    raw=sock.recv(72)
                except socket.timeout:
                    raw=None
                now=time.monotonic()
                elapsed=now-start
                if raw is not None:
                    count+=1
                    frame=decode_frame(raw,interface,count)
                    if frame is not None:
                        engine.feed(frame,elapsed)
                engine.tick(elapsed)
                if observer is not None and now>=next_view:
                    observer(engine.report())
                    next_view=now+.25
                if count>=MAX_FRAMES:
                    reason="frame_limit"
                    break
    finally:
        engine.close(time.monotonic()-start)
        if observer is not None:
            observer(engine.report())
    return {**engine.report(),"interface_check":info,"frames_received":count,"end_reason":reason,
            "note":"Host observations only. Driver listen-only state is not an electrical safety guarantee."}
