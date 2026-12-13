from opel_decode.i18n import translate, EN, LANGUAGES

def test_language_catalog():
    assert set(LANGUAGES)=={"de","en"}
    assert len(EN)>=280
    assert translate("Aktivieren","en")=="Enable"
    assert translate("Aktivieren","de")=="Aktivieren"
    assert translate("Engine RPM","de")=="Motordrehzahl"
    assert translate("Schreiben gesperrt: Das firmware-spezifische UDD-Profil und ein geprüfter Wiederherstellungsweg fehlen.","en").startswith("Writing locked")

def test_protocol_and_unknown_values_preserved():
    for value in ("22 F188","F188","0x00","performance","enabled","sha256",None,123):
        assert translate(value,"en")==value
        assert translate(value,"de")==value

def test_streamlit_language_switch():
    from pathlib import Path
    from streamlit.testing.v1 import AppTest
    app=AppTest.from_file(str(Path(__file__).resolve().parents[1]/"app.py"),default_timeout=30).run()
    assert not app.exception
    app.sidebar.selectbox(key="workspace_id").set_value("Über das Tool").run()
    assert any(h.value=="Über Opel Decode Studio" for h in app.header)
    app.sidebar.selectbox(key="ui_language").set_value("en").run()
    assert not app.exception
    assert any(h.value=="About Opel Decode Studio" for h in app.header)
    assert app.sidebar.selectbox(key="workspace_id").value=="Über das Tool"


def test_evidence_lab_modes():
    from pathlib import Path
    from streamlit.testing.v1 import AppTest
    app=AppTest.from_file(str(Path(__file__).resolve().parents[1]/"app.py"),default_timeout=30).run()
    app.sidebar.selectbox(key="workspace_id").set_value("IPC Evidence Lab").run()
    assert not app.exception and not app.error
    app.sidebar.selectbox(key="ui_language").set_value("en").run()
    assert not app.exception and not app.error
    for mode in ("Archiv verschlüsseln","Archiv prüfen"):
        app.radio(key="evidence_mode").set_value(mode).run()
        assert not app.exception and not app.error


def test_gesture_lab_navigation():
    from pathlib import Path
    from streamlit.testing.v1 import AppTest
    app=AppTest.from_file(str(Path(__file__).resolve().parents[1]/"app.py"),default_timeout=30).run()
    app.sidebar.selectbox(key="workspace_id").set_value("IPC Gesture Lab").run()
    assert not app.exception and not app.error
    assert any(h.value=="IPC Gesture Lab" for h in app.header)
    app.sidebar.selectbox(key="ui_language").set_value("en").run()
    assert not app.exception and not app.error
    assert any("Recorded data analysis only" in w.value for w in app.warning)


def test_flight_recorder_demo():
    from pathlib import Path
    from streamlit.testing.v1 import AppTest
    app=AppTest.from_file(str(Path(__file__).resolve().parents[1]/"app.py"),default_timeout=30).run()
    app.sidebar.selectbox(key="workspace_id").set_value("CAN Flight Recorder").run()
    assert not app.exception and not app.error
    assert any(h.value=="CAN Flight Recorder" for h in app.header)
    app.sidebar.selectbox(key="ui_language").set_value("en").run()
    assert not app.exception and not app.error
    assert any(x.label=="Events" for x in app.metric)


def test_button_learner_navigation():
    from pathlib import Path
    from streamlit.testing.v1 import AppTest
    app=AppTest.from_file(str(Path(__file__).resolve().parents[1]/"app.py"),default_timeout=30).run()
    app.sidebar.selectbox(key="workspace_id").set_value("Steering Button Learner").run()
    assert not app.exception and not app.error
    assert any(h.value=="Steering Button Learner" for h in app.header)
    app.sidebar.selectbox(key="ui_language").set_value("en").run()
    assert not app.exception and not app.error
    assert any("All five captures are required." in x.value for x in app.info)


def test_button_replay_navigation():
    from pathlib import Path
    from streamlit.testing.v1 import AppTest
    app=AppTest.from_file(str(Path(__file__).resolve().parents[1]/"app.py"),default_timeout=30).run()
    app.sidebar.selectbox(key="workspace_id").set_value("Steering Button Replay").run()
    assert not app.exception and not app.error
    assert any(h.value=="Steering Button Replay" for h in app.header)
    app.sidebar.selectbox(key="ui_language").set_value("en").run()
    assert not app.exception and not app.error
    assert any("Load button profiles from the Learner" in x.value for x in app.info)


def test_live_steering_navigation():
    from pathlib import Path
    from streamlit.testing.v1 import AppTest
    app=AppTest.from_file(str(Path(__file__).resolve().parents[1]/"app.py"),default_timeout=30).run()
    app.sidebar.selectbox(key="workspace_id").set_value("Live Steering & Virtual IPC").run()
    assert not app.exception and not app.error
    assert any(h.value=="Live Steering & Virtual IPC" for h in app.header)
    app.sidebar.selectbox(key="ui_language").set_value("en").run()
    assert not app.exception and not app.error
    assert any("Load button profiles from the Learner first." in x.value for x in app.info)


def test_udd_readiness_navigation():
    from pathlib import Path
    from streamlit.testing.v1 import AppTest
    app=AppTest.from_file(str(Path(__file__).resolve().parents[1]/"app.py"),default_timeout=30).run()
    app.sidebar.selectbox(key="workspace_id").set_value("Live Steering & Virtual IPC").run()
    app.radio(key="live_mode").set_value("UDD-Bereitschaft").run()
    assert not app.exception
    assert any("nicht verfügbar" in x.value for x in app.error)
    app.sidebar.selectbox(key="ui_language").set_value("en").run()
    assert not app.exception
    assert any("Actual UDD coding and menu navigation are unavailable." in x.value for x in app.error)


def test_opel_center_navigation():
    from pathlib import Path
    from streamlit.testing.v1 import AppTest
    app=AppTest.from_file(str(Path(__file__).resolve().parents[1]/"app.py"),default_timeout=30).run()
    app.sidebar.selectbox(key="workspace_id").set_value("Opel Vehicle Center").run()
    assert not app.exception and not app.error
    assert any(h.value=="Opel Vehicle Center" for h in app.header)
    models=app.selectbox(key="opel_model").options
    assert "Insignia A" in models and "Astra K" in models and "Corsa F" in models and "Golf" not in models
    app.sidebar.selectbox(key="ui_language").set_value("en").run()
    assert not app.exception and not app.error
    assert any("Enter a vehicle alias first." in x.value for x in app.info)


def test_personalization_navigation():
    from pathlib import Path
    from streamlit.testing.v1 import AppTest
    app=AppTest.from_file(str(Path(__file__).resolve().parents[1]/"app.py"),default_timeout=30).run()
    app.sidebar.selectbox(key="workspace_id").set_value("Opel Personalization Studio").run()
    assert not app.exception
    assert any(h.value=="Opel Personalization Studio" for h in app.header)
    app.sidebar.selectbox(key="ui_language").set_value("en").run()
    assert not app.exception
    app.radio(key="personal_mode").set_value("Basic").run()
    assert any("Load the original backup first." in x.value for x in app.info)


def test_coding_database_navigation():
    from pathlib import Path
    from streamlit.testing.v1 import AppTest
    app=AppTest.from_file(str(Path(__file__).resolve().parents[1]/"app.py"),default_timeout=30).run()
    app.sidebar.selectbox(key="workspace_id").set_value("Opel Coding Database").run()
    assert not app.exception and not app.error
    assert any(h.value=="Opel Coding Database" for h in app.header)
    assert any(x.value=="18" for x in app.metric)
    app.sidebar.selectbox(key="ui_language").set_value("en").run()
    assert not app.exception and not app.error
    app.radio(key="coding_mode").set_value("DID-Explorer").run()
    assert not app.exception and not app.error


def test_research_reference_navigation():
    from pathlib import Path
    from streamlit.testing.v1 import AppTest
    app=AppTest.from_file(str(Path(__file__).resolve().parents[1]/"app.py"),default_timeout=30).run()
    app.sidebar.selectbox(key="workspace_id").set_value("Opel Coding Database").run()
    app.radio(key="coding_mode").set_value("Forschungsreferenzen").run()
    assert not app.exception and not app.error
    app.selectbox(key="coding_profile").set_value("Astra J 2014 IPC").run()
    assert not app.exception and not app.error
    app.radio(key="coding_mode").set_value("DID-Originalsicherung").run()
    assert not app.exception and not app.error


def test_shortcut_studio_navigation():
    from pathlib import Path
    from streamlit.testing.v1 import AppTest
    app=AppTest.from_file(str(Path(__file__).resolve().parents[1]/"app.py"),default_timeout=30).run()
    app.sidebar.selectbox(key="workspace_id").set_value("Custom Shortcut Studio").run()
    assert not app.exception and not app.error
    assert any(h.value=="Custom Shortcut Studio" for h in app.header)
    app.sidebar.selectbox(key="ui_language").set_value("en").run()
    assert not app.exception and not app.error
    app.radio(key="shortcut_mode").set_value("Live-Tastenbeobachtung").run()
    assert not app.exception and not app.error
