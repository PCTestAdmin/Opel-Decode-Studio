from datetime import datetime, timedelta, timezone
import pytest
from opel_decode import innovation as lab, multibrand as v, personalization as p, experience as e, light_sequences as lights
from opel_decode.api import OpelInnovation

def profile():
    return v.make_profile("Opel","Insignia A",2017,"diesel","demo")

def bcm(value="53",day=1):
    fields={"F188":value,"F189":"31","F191":"48"}
    body={"schema":"opel-bcm-identity-v1","module_label":"BCM","endpoint":{"interface":"can0","rx":"456","tx":"123"},"identity":fields,
          "fingerprint":v.digest(fields),"captured_utc":f"2026-01-{day:02d}T00:00:00+00:00","physical_identity_verified":False,"write_enabled":False}
    return {**body,"sha256":v.digest(body)}

def test_passport_comparison():
    with pytest.raises(PermissionError):
        lab.passport(profile(),bcm_report=bcm())
    a=OpelInnovation.passport(profile(),bcm_report=bcm(),association_confirmed=True)
    b=lab.passport(profile(),bcm_report=bcm("54",2),association_confirmed=True)
    assert lab.verify_passport(a)==a
    rows=lab.compare_passports(a,b)["rows"]
    assert rows[0]["status"]=="missing_report"
    assert rows[1]["status"]=="identity_changed"
    a["write_enabled"]=True
    with pytest.raises(ValueError):lab.verify_passport(a)

def backups(confounded=False):
    results=[]
    for i in range(5):
        val="on" if i%2 else "off"
        records=[{"parameter":"SYNTHETIC_OPTION","original":val,"choices":["off","on"],"feature":"welcome_lights"},
                 {"parameter":"SYNTHETIC_OTHER","original":"on" if confounded and i==3 else "off","choices":["off","on"],"feature":None}]
        raw=str(records).encode()
        obs=p.make_observation(profile(),"BCM","TEST-HW","TEST-SW",records,raw)
        obs["captured_utc"]=(datetime(2026,1,1,tzinfo=timezone.utc)+timedelta(seconds=i)).isoformat()
        obs["sha256"]=v.digest({k:x for k,x in obs.items() if k!="sha256"})
        results.append(p.backup(obs,raw))
    return results

def test_detective_repeated_association():
    a=lab.detective(backups(),"welcome_lights")
    assert a["status"]=="isolated_association"
    assert a["candidates"]==["SYNTHETIC_OPTION"]
    assert not a["causality_verified"] and not a["write_enabled"]
    b=lab.detective(backups(True),"welcome_lights")
    assert b["status"]=="inconclusive"
    assert b["confounders"]==["SYNTHETIC_OTHER"]
    with pytest.raises(ValueError):lab.detective(backups()[::-1],"welcome_lights")

def test_virtual_trigger_and_cancel():
    project=e.build(profile(),"Show Mode",lights.preset("alternating_indicators"),"unlock_concept")
    events=[{"ms":0,"event":"unlock"},{"ms":100,"event":"parked"},{"ms":200,"event":"ignition_off"},
            {"ms":300,"event":"unlock"},{"ms":350,"event":"unlock"},{"ms":400,"event":"moving"},
            {"ms":500,"event":"unlock"}]
    result=lab.scenario(project,events)
    assert [r["status"] for r in result["rows"]]==["blocked","no_change","no_change","started","already_running","cancelled","blocked"]
    assert result["rows"][3]["virtual_lamps"] and not result["rows"][5]["virtual_lamps"]
    assert result["end_of_replay_lamps"]==[]
    with pytest.raises(ValueError):lab.scenario(project,events[::-1])

def test_innovation_navigation():
    from pathlib import Path
    from streamlit.testing.v1 import AppTest
    app=AppTest.from_file(str(Path(__file__).resolve().parents[1]/"app.py"),default_timeout=30).run()
    app.sidebar.selectbox(key="workspace_id").set_value("Opel Experience Studio").run()
    app.session_state["experience_vehicle"]=profile()
    app.run()
    for mode in ("ECU Passport","Coding Detective","Scenario Lab"):
        app.radio(key="exp_workspace").set_value(mode).run()
        assert not app.exception and not app.error,[x.value for x in app.error]
    app.session_state["experience_project"]=e.build(profile(),"Show Mode",lights.preset("welcome"),"unlock_concept")
    app.run()
    assert not app.exception and not app.error,[x.value for x in app.error]
    app.selectbox(key="scenario_variant").set_value("moving").run()
    assert not app.exception and not app.error,[x.value for x in app.error]
