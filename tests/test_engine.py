from pathlib import Path
import pytest
from opel_decode import binary, canlog, diagnostics, isotp

ROOT=Path(__file__).resolve().parents[1]

def test_entropy_and_histogram():
    r=binary.analyze(bytes([0,255])*256,256)
    assert r["entropy"]==1
    assert r["zero_percent"]==50
    assert r["histogram"][255]==256
    assert len(r["blocks"])==2

def test_diff_and_length():
    r=binary.compare(b"abcde",b"axcdyz")
    assert r["changed_bytes"]==3
    assert r["regions"]==[{"start":1,"end_exclusive":2,"length":1},
                          {"start":4,"end_exclusive":6,"length":2}]

def test_diff_cap():
    r=binary.compare(b"aaaaa",b"bab ab".replace(b" ",b""),1)
    assert r["region_count"]==3
    assert r["truncated"]

def test_strings_dump():
    d=b"\x00BOSCH_TEST\x00"
    assert binary.strings(d)[0]["offset"]==1
    assert "BOSCH_TEST" in binary.hexdump(d)

def test_invalid_binary():
    with pytest.raises(ValueError): binary.analyze(b"")
    with pytest.raises(ValueError): binary.hexdump(b"a",1)

def test_parse_and_stats():
    frames,errors,count=canlog.parse("(1.0) can0 123#0102\n(2.0) can0 00000123#03\nbad")
    assert len(frames)==2 and count==1
    assert frames[1].extended
    assert canlog.statistics(frames)["unique_ids"]==2
    assert errors[0]["line"]==3

def test_dbc_real_library():
    db=canlog.load_dbc((ROOT/"examples"/"demo.dbc").read_text())
    frames,_,_=canlog.parse((ROOT/"examples"/"demo.log").read_text())
    r=canlog.decode(frames,db)
    assert r["decoded_frames"]==3
    assert r["unknown_frames"]==5
    assert r["signals"][0]["value"]==1726
    assert r["signals"][1]["value"]==83
    assert r["signals"][2]["value"]==60

def test_isotp_reassembly():
    frames,_,_=canlog.parse("can0 7E8#100A430403010302\ncan0 7E8#2103030304000000")
    result=isotp.reassemble(frames)
    assert not result["errors"]
    assert diagnostics.decode(result["messages"][0]["payload"])["codes"]==["P0301","P0302","P0303","P0304"]

def test_isotp_sequence_and_timeout():
    f,_,_=canlog.parse("can0 7E8#100A430403010302\ncan0 7E8#2203030304000000")
    assert isotp.reassemble(f)["errors"]
    f,_,_=canlog.parse("(1) can0 7E8#100A430403010302\n(5) can0 7E8#2103030304000000")
    assert not isotp.reassemble(f)["messages"]

def test_payload():
    assert diagnostics.decode("41 0C 1A F8")["value"]==1726
    assert diagnostics.decode("41 42 36 B0")["value"]==14
    assert diagnostics.decode("59 02 FF 12 34 56 09")["records"][0]["flags"]==["test_failed","confirmed"]
    with pytest.raises(ValueError): diagnostics.decode("43 02 03 01")

def test_demo_diagnostics():
    r=diagnostics.analyze_log((ROOT/"examples"/"demo.log").read_text())
    assert len(r["responses"])==4
    assert not r["transport_errors"]
