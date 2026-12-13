import json
import pytest
from opel_decode import experience as e, light_sequences as lights, multibrand as v
from opel_decode.api import OpelExperience

def profile(model="Insignia A"):
    return v.make_profile("Opel",model,2017,"diesel","demo")

def test_experience_track_conversion():
    tracks={k:[False,False,False] for k in lights.LAMPS}
    tracks["indicator_fl"]=[True,False,False]
    tracks["indicator_fr"]=[False,True,False]
    tracks["interior"]=[True,True,True]
    sequence=OpelExperience.from_tracks(tracks,500,2)
    assert sequence["duration_ms"]==3000
    assert lights.sample(sequence,0)["lamps"]==["indicator_fl","interior"]
    assert lights.sample(sequence,500)["lamps"]==["indicator_fr","interior"]
    assert lights.sample(sequence,3000)["finished"]
    project=OpelExperience.build(profile(),"Show Mode",sequence,"unlock_concept")
    assert OpelExperience.verify(json.loads(json.dumps(project)))==project
    report=OpelExperience.readiness(project)
    assert report["required_modules"]==["BCM"]
    assert all(not x["target_verified"] for x in report["channels"])
    assert report["write_enabled"] is False

def test_other_model_does_not_inherit_reference():
    rows=e.capability_catalog(profile("Astra K"))
    assert all(row["status"]=="not_documented" and row["source"] is None for row in rows)
    rows=e.capability_catalog(profile())
    assert next(row for row in rows if row["channel"]=="fog_l")["status"]=="group_test_listed_MY2014"

def test_no_executable_import():
    project=e.build(profile(),"OPC Experience")
    assert e.readiness(project)["required_modules"]==["IPC"]
    project["write_enabled"]=True
    with pytest.raises(ValueError):
        e.verify(project)
    with pytest.raises(ValueError):
        e.from_tracks({k:[1,0] for k in lights.LAMPS})
    with pytest.raises(ValueError):
        e.build(profile(),"Show Mode",trigger="live_unlock")

def test_experience_navigation():
    from pathlib import Path
    from streamlit.testing.v1 import AppTest
    app=AppTest.from_file(str(Path(__file__).resolve().parents[1]/"app.py"),default_timeout=30).run()
    app.sidebar.selectbox(key="workspace_id").set_value("Opel Experience Studio").run()
    assert not app.exception and not app.error, [x.value for x in app.error]
    assert any(h.value=="Opel Experience Studio" for h in app.header)
    app.session_state["experience_vehicle"]=profile()
    app.run()
    assert not app.exception and not app.error, [x.value for x in app.error]
    app.radio(key="exp_workspace").set_value("BCM Explorer").run()
    assert not app.exception and not app.error, [x.value for x in app.error]
    app.radio(key="exp_workspace").set_value("Light Designer Pro").run()
    assert not app.exception and not app.error, [x.value for x in app.error]
    assert any(x.value=="4.00 s" for x in app.metric)
