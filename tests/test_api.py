import json
from contextlib import contextmanager
import pytest
from opel_decode.api import (API_VERSION, OpelIPC, PhysicalEndpoint, analyze_can,
                             vehicle_profile, models)
from opel_decode import api

def test_public_offline_api():
    ipc = OpelIPC()
    identity = ipc.import_identity("62 F188 53\n62 F189 31\n62 F191 48")
    assert ipc.fingerprint(identity)["identity"]["F188"] == "53"
    raw = b'<ipc-definition schema="1" profile="Insignia A UDD" f188="53" f189="31" f191="48"><parameter name="P_TEST" did="00A3" default="0"><rule all="UDD" value="1"/></parameter></ipc-definition>'
    result = ipc.assess(raw, identity=identity, rpos=b"UDD", rpos_complete=True)
    assert result["status"] == "declared_identity_match_only"
    assert result["write_enabled"] is False
    assert result["preview"]["rows"][0]["computed_reference"] == "1"
    json.dumps(result, allow_nan=False)
    assert API_VERSION == "1.0"
    assert "Insignia A" in models()
    assert vehicle_profile("Insignia A", 2017, "diesel", "test")["brand"] == "Opel"
    assert analyze_can("can0 123#0102")["frames"] == 1

def test_endpoint_and_live_confirmation(monkeypatch):
    endpoint = PhysicalEndpoint("can0", "456", "123")
    for rx, tx in [("123", "123"), ("7DF", "456"), ("123", "18DA10F1")]:
        with pytest.raises(ValueError):
            PhysicalEndpoint("can0", rx, tx)
    calls = []

    @contextmanager
    def transport(*args):
        calls.append(args)
        yield object()

    def acquire(t, alias, ep):
        return {"alias": alias, "endpoint": ep, "write_enabled": False}

    monkeypatch.setattr(api.transport_uds, "open_library_transport", transport)
    monkeypatch.setattr(api.ipc_live_baseline, "acquire", acquire)
    ipc = OpelIPC()
    with pytest.raises(PermissionError):
        ipc.read_baseline(endpoint, alias="test")
    with pytest.raises(ValueError):
        OpelIPC("Astra K UDD").read_baseline(endpoint, alias="test", confirmed=True)
    assert calls == []
    result = ipc.read_baseline(endpoint, alias="test", confirmed=True)
    assert calls == [("can0", "456", "123")]
    assert result["endpoint"] == endpoint.as_dict()
    assert not result["write_enabled"]

def test_recorded_identity_is_revalidated():
    ipc = OpelIPC()
    identity = ipc.import_identity("62 F188 53\n62 F189 31\n62 F191 48")
    identity["records"][0]["hex"] = "00"
    with pytest.raises(ValueError):
        ipc.fingerprint(identity)
    with pytest.raises(ValueError):
        ipc.assess(b"<root/>", rpos_complete=True)
