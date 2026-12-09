import pytest
from opel_decode import evidence_archive as e, audit_vault as v, menu_history as h

def audit(tmp_path):
    db=v.Vault(tmp_path/"audit.sqlite")
    snap=h.snapshot({"performance":{"state":"disabled","parameter":None,"raw_value":None}},
                    "local-case","manual_observation")
    case=db.create(snap,{"performance":True})
    return v.export_case(db.read(case))

PASSWORD="a long test-only password"

def test_archive_roundtrip(tmp_path):
    raw=audit(tmp_path)
    attachments={"original_export":b"\x00\x01 original\r\n","after_export":b"after"}
    blob=e.seal(raw,PASSWORD,attachments)
    r=e.open_archive(blob,PASSWORD)
    assert r["audit_bytes"]==raw and r["attachments"]==attachments
    assert r["event_count"]==1 and not r["write_enabled"]
    assert e.seal(raw,PASSWORD,attachments)!=blob

def test_authentication(tmp_path):
    blob=e.seal(audit(tmp_path),PASSWORD)
    with pytest.raises(ValueError,match="Wrong password or damaged archive"):
        e.open_archive(blob,"another long password")
    damaged=blob[:-1]+bytes([blob[-1]^1])
    with pytest.raises(ValueError,match="Wrong password or damaged archive"):
        e.open_archive(damaged,PASSWORD)
    with pytest.raises(ValueError):
        e.open_archive(blob[:10],PASSWORD)

def test_invalid_inputs(tmp_path):
    raw=audit(tmp_path)
    with pytest.raises(ValueError):e.seal(raw,"short")
    with pytest.raises(ValueError):e.seal(raw,PASSWORD,{"unknown":b"x"})
    with pytest.raises(ValueError):e.seal(raw,PASSWORD,{"original_export":b"x"*(e.MAX_ATTACHMENT+1)})
    with pytest.raises(ValueError):e.seal(b"{}",PASSWORD)
