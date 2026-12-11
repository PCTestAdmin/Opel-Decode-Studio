"""Library-backed, explicitly addressed IPC reads (no programming operations).

python-can (LGPL-3.0), can-isotp and udsoncan (MIT) are installed dependencies,
not vendored code. This adapter implements only the baseline transport contract.
"""
import re
from contextlib import contextmanager, ExitStack
from threading import Event
from . import customizer, ipc_live_baseline as baseline

ALLOWED=frozenset(baseline.IDENTITY+baseline.CONFIG)

class ReadOnlyConnection:
    """One outstanding allowlisted request; fail closed on any transport/UDS error."""
    def __init__(self,connection,transport_error=None):
        self._connection=connection
        self._error=transport_error or Event()
        self._pending=None
        self._failed=False

    def send(self,data):
        from udsoncan import Request
        from udsoncan.services import ReadDataByIdentifier
        if self._failed or self._error.is_set() or self._pending is not None:
            self._failed=True
            raise OSError("Transport stopped or request already pending")
        if not isinstance(data,bytes) or len(data)!=3 or data[0]!=0x22 or int.from_bytes(data[1:],"big") not in ALLOWED:
            self._failed=True
            raise ValueError("Only documented baseline ReadDataByIdentifier requests are allowed")
        did=int.from_bytes(data[1:],"big")
        req=Request(service=ReadDataByIdentifier, data=did.to_bytes(2,"big")).get_payload()
        if req!=data:
            self._failed=True
            raise ValueError("Unexpected UDS request encoding")
        try:
            self._connection.send(req,timeout=1.5)
            self._pending=did
            return len(req)
        except Exception:
            self._failed=True
            raise

    def recv(self,n):
        from udsoncan import Response
        from udsoncan.services import ReadDataByIdentifier
        if self._failed or self._pending is None or self._error.is_set():
            self._failed=True
            raise OSError("No pending read or transport stopped")
        did=self._pending
        self._pending=None
        try:
            raw=self._connection.wait_frame(timeout=1.5,exception=True)
            if not isinstance(raw,bytes) or not 4<=len(raw)<=min(n,4095) or self._error.is_set():
                raise OSError("Invalid or missing ISO-TP response")
            result=Response.from_payload(raw)
            if not result.valid or not result.positive or result.service is not ReadDataByIdentifier or raw[:3]!=b"\x62"+did.to_bytes(2,"big"):
                raise ValueError(f"Unexpected or negative UDS response for {did:04X}; stopped")
            return raw
        except Exception:
            self._failed=True
            raise

def _address(rx,tx):
    import isotp
    a,b=customizer.can_id(rx),customizer.can_id(tx)
    if a==b or (a^b)&0x80000000:
        raise ValueError("Distinct physical IDs with matching addressing format required")
    extended=bool(a&0x80000000)
    mode=isotp.AddressingMode.Normal_29bits if extended else isotp.AddressingMode.Normal_11bits
    return isotp.Address(mode,rxid=a&0x1FFFFFFF,txid=b&0x1FFFFFFF),a&0x1FFFFFFF,extended

@contextmanager
def _connect_bus(bus,address):
    import can
    import isotp
    from udsoncan.connections import PythonIsoTpConnection
    error=Event()
    with ExitStack() as stack:
        notifier=can.Notifier(bus,[],timeout=.1)
        stack.callback(notifier.stop,timeout=2)
        layer=isotp.NotifierBasedCanStack(
            bus=bus,notifier=notifier,address=address,
            error_handler=lambda exc:error.set(),
            params={"tx_data_length":8,"max_frame_size":4095,"can_fd":False,
                    "blocking_send":True,"rx_flowcontrol_timeout":1000,
                    "rx_consecutive_frame_timeout":1000})
        conn=PythonIsoTpConnection(layer)
        conn.open()
        stack.callback(conn.close)
        yield ReadOnlyConnection(conn,error)

@contextmanager
def open_library_transport(interface,rx,tx):
    """Linux physical SocketCAN; preconfigured interface, no automatic bus probing."""
    import can
    if not isinstance(interface,str) or not re.fullmatch(r"[A-Za-z0-9_.-]{1,15}",interface):
        raise ValueError("Invalid SocketCAN interface")
    address,rxid,extended=_address(rx,tx)
    filters=[{"can_id":rxid,"can_mask":0x1FFFFFFF if extended else 0x7FF,"extended":extended}]
    with can.Bus(interface="socketcan",channel=interface,can_filters=filters) as bus:
        with _connect_bus(bus,address) as transport:
            yield transport
