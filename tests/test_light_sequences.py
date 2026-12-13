import json
import pytest
from opel_decode import light_sequences as s
from opel_decode.api import OpelLighting

def test_individual_channels_and_repeats():
    project=s.build([{"duration_ms":300,"lamps":["indicator_fr"]},
                     {"duration_ms":500,"lamps":["indicator_fl","tail_r"]},
                     {"duration_ms":200,"lamps":[]}],2)
    assert project["duration_ms"]==2000
    assert s.sample(project,299)["lamps"]==["indicator_fr"]
    assert s.sample(project,300)["lamps"]==["indicator_fl","tail_r"]
    assert s.sample(project,800)["lamps"]==[]
    assert s.sample(project,1000)["cycle"]==2
    assert s.sample(project,1999)["lamps"]==[]
    assert s.sample(project,2000)["finished"]
    assert s.verify(json.loads(json.dumps(project)))==project

@pytest.mark.parametrize("steps,repeat",[
    ([{"duration_ms":99,"lamps":[]}],1),
    ([{"duration_ms":500,"lamps":["missing"]}],1),
    ([{"duration_ms":500,"lamps":["drl_l","drl_l"]}],1),
    ([{"duration_ms":5000,"lamps":[]}],8),
    ([{"duration_ms":500,"lamps":[]}],True),
    ([{"duration_ms":500,"lamps":[],"can_id":"123"}],1),
])
def test_bad_input(steps,repeat):
    with pytest.raises(ValueError):s.build(steps,repeat)

def test_integrity_and_sdk():
    sdk=OpelLighting()
    project=sdk.sequence_preset("alternating_indicators")
    assert len(sdk.sequence_timeline(project))==6
    assert sdk.sample_sequence(project,0)["lamps"]==["indicator_fl","indicator_sl","indicator_rl"]
    assert sdk.sample_sequence(project,400)["lamps"]==["indicator_fr","indicator_sr","indicator_rr"]
    assert sdk.sample_sequence(project,2400)["finished"]
    assert sdk.verify_sequence(project)==project
    assert project["write_enabled"] is False
    project["write_enabled"]=True
    with pytest.raises(ValueError):sdk.verify_sequence(project)

def test_editor_navigation():
    from pathlib import Path
    from streamlit.testing.v1 import AppTest
    app=AppTest.from_file(str(Path(__file__).resolve().parents[1]/"app.py"),default_timeout=30).run()
    app.sidebar.selectbox(key="workspace_id").set_value("Opel Personalization Studio").run()
    app.radio(key="personal_mode").set_value("Lichtsequenz-Editor").run()
    assert not app.exception and not app.error
    assert any("2.40 s"==x.value for x in app.metric)
    app.sidebar.selectbox(key="ui_language").set_value("en").run()
    assert not app.exception and not app.error
    app.selectbox(key="light_seq_template").set_value("front_sweep").run()
    assert not app.exception and not app.error
    assert any("1.90 s"==x.value for x in app.metric)
