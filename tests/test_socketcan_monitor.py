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
