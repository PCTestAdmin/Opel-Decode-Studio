from pathlib import Path
import pytest
from opel_decode import cluster, canlog
ROOT=Path(__file__).resolve().parents[1]

def test_identity():
    r=cluster.identity("62 F187 44 45 4D 4F")
    assert r["text"]=="DEMO" and r["did"]=="F187"
    assert cluster.identity("62 F190 "+b"1M8GDM9AXKP042788".hex())["text"]=="1M8GDM9AXKP042788"
    assert cluster.identity("62 F190 31")["text"] is None
    assert cluster.identity("62 1234 4142")["text"] is None
    with pytest.raises(ValueError): cluster.identity("22 F187")
def test_capture():
    log=(ROOT/"examples/cluster_demo.log").read_text()
    r=cluster.capture_identity(log,"456")
    assert r["selected_frames"]==3
    assert [x["text"] for x in r["records"]]==["DEMO","DEMO-SW1"]
    assert not r["transport_errors"]
    assert cluster.capture_identity(log,"457")["records"]==[]
def test_replay():
    frames,_,_=canlog.parse((ROOT/"examples/cluster_demo.log").read_text())
    db=canlog.load_dbc((ROOT/"examples/cluster_demo.dbc").read_text())
    rows=canlog.decode(frames,db)["signals"]
    assert len(rows)==48
    key=("can0:123","SyntheticGauges","VehicleSpeed")
    assert cluster.replay(rows,{"speed":key},2)["speed"]["value"]==30
    assert cluster.replay(rows,{"speed":key},4)["speed"]["value"]==90
    assert cluster.replay(rows,{"missing":("x","y","z")},1)["missing"] is None
    assert len(cluster.summarize(rows))==8
def test_dump():
    r=cluster.dump_report(b"DEMO-CLUSTER\0"+bytes(500))
    assert r["strings"][0]["text"]=="DEMO-CLUSTER"
    assert len(r["sha256"])==64
