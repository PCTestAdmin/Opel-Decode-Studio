import struct
import pytest
from opel_decode import socketcan_monitor as m

def entry():
    return [{"ifname":"can0","flags":["UP"],"linkinfo":{"info_kind":"can",
             "info_data":{"ctrlmode":["LISTEN-ONLY"],"state":"ERROR-ACTIVE"}}}]

def test_link_guard():
    assert m.validate_link(entry(),"can0")["listen_only_reported"]
    for modes in ([],["LOOPBACK"],["LISTEN-ONLY","FD"],["LISTEN-ONLY","LOOPBACK"]):
        d=entry();d[0]["linkinfo"]["info_data"]["ctrlmode"]=modes
        with pytest.raises(ValueError):m.validate_link(d,"can0")

def test_frame_decode():
    f=m.decode_frame(struct.pack("=IB3x8s",0x123,2,b"\x01\x02"+b"\x00"*6),"can0",1)
    assert f.data==b"\x01\x02" and f.timestamp is None and not f.extended
    assert m.decode_frame(struct.pack("=IB3x8s",0x40000123,0,b"\x00"*8),"can0",2) is None
    with pytest.raises(ValueError):m.decode_frame(b"short","can0",3)

def test_reject_invalid_window():
    with pytest.raises(ValueError):m.monitor("can0",[],301)


def test_monitor_closes_after_receive_limit(monkeypatch):
    from opel_decode import button_learner as b, button_profiles as p
    def cap(value,tag):
        return "; "+tag+"\n"+"\n".join(f"can0 123#{value:02X}" for _ in range(3))
    data={name:cap(1 if name.startswith("press") else 0,name) for name in b.PHASES}
    profile=p.make_profile("SET","demo",b.analyze(data)["candidates"][0],data,cap(0,"r"),cap(1,"p"),cap(0,"o"))
    class Receiver:
        def __enter__(self): return self
        def __exit__(self,*args): pass
        def bind(self,address): assert address==("can0",)
        def settimeout(self,value): pass
        def recv(self,n): return struct.pack("=IB3x8s",0x123,1,b"\x01"+b"\x00"*7)
    monkeypatch.setattr(m,"inspect",lambda iface:m.validate_link(entry(),iface))
    monkeypatch.setattr(m.socket,"socket",lambda *args:Receiver())
    monkeypatch.setattr(m,"MAX_FRAMES",2)
    r=m.monitor("can0",[profile],1)
    assert r["frames_received"]==2 and r["end_reason"]=="frame_limit"
    assert r["states"]=={"SET":"unknown"} and r["closed"]
