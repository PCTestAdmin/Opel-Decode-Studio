"""Innovation Lab UI. No automatic hardware access or physical control."""
import json
import pandas as pd
import streamlit as st
from . import innovation as lab, experience as e, light_sequences as lights, multibrand as v, personalization as p
from .api import OpelLighting, PhysicalEndpoint
from .ui_language import t
from .audit_vault import parse_json

def _save(value,name):
    st.download_button(t("JSON-Bericht speichern"),json.dumps(value,ensure_ascii=False,indent=2,allow_nan=False),name+".json","application/json",key=name)

def _load(file,limit=v.MAX_FILE):
    if file.size>limit:
        raise ValueError("File exceeds size limit")
    return parse_json(file.getvalue()) if limit>v.MAX_FILE else v.loads(file.getvalue())

def passport_ui(profile):
    st.subheader("ECU Passport")
    st.caption(t("Importierte Identitäten sind keine automatisch erkannten Steuergeräte."))
    if profile["model"]!="Insignia A" or profile["year"]!=2017:
        st.info(t("Steuergerätepass derzeit für Insignia A MY2017."))
        return
    ip=st.file_uploader(t("IPC-Live-Originalsicherung (JSON)"),type=["json"],key="passport_ipc")
    bc=st.file_uploader(t("BCM-Identifikation (JSON)"),type=["json"],key="passport_bcm")
    with st.expander(t("BCM-Identifikation live lesen (Linux SocketCAN)")):
        st.caption(t("Nur drei dokumentierte Identifikations-DIDs. Keine Stellgliedtests."))
        iface=st.text_input("SocketCAN",value="can0",key="passport_iface")
        rx=st.text_input("RX CAN-ID",key="passport_rx")
        tx=st.text_input("TX CAN-ID",key="passport_tx")
        confirmed=st.checkbox(t("BCM-Endpunkt und DID-Unterstützung dokumentiert; Fahrzeug steht sicher, Motor aus."),key="passport_confirm_read")
        if st.button(t("BCM lesen"),disabled=not (confirmed and rx and tx),key="passport_read"):
            st.session_state.pop("passport_live",None)
            report=OpelLighting().read_bcm_identity(PhysicalEndpoint(iface,rx,tx),confirmed=confirmed)
            st.session_state["passport_live"]={"profile_sha":profile["sha256"],"report":report}
        saved=st.session_state.get("passport_live",{})
        live=saved.get("report") if saved.get("profile_sha")==profile["sha256"] else None
        if live:
            _save(live,"bcm_identity")
    use_live=st.checkbox(t("Letzte BCM-Auslesung verwenden"),disabled=not bool(live) or bc is not None,key="passport_use_live")
    agree=st.checkbox(t("Alle importierten Berichte gehören zu diesem Fahrzeug."),key="passport_association")
    if (ip or bc or use_live) and not agree:
        st.info(t("Fahrzeugzuordnung bestätigen."))
        return
    report=lab.passport(profile,_load(ip) if ip else None,_load(bc) if bc else live if use_live else None,agree)
    st.dataframe(pd.DataFrame(report["rows"]),hide_index=True)
    st.warning(t("Private Originaldaten im Pass; nicht öffentlich teilen."))
    _save(report,"ecu_passport")
    previous=st.file_uploader(t("Älteren Steuergerätepass laden"),type=["json"],key="passport_previous")
    if previous:
        diff=lab.compare_passports(_load(previous),report)
        st.dataframe(pd.DataFrame(diff["rows"]),hide_index=True)
        _save(diff,"ecu_passport_diff")

def detective_ui(profile):
    st.subheader("Coding Detective")
    st.caption(t("Fünf unabhängige Originalexporte A/B/A/B/A vergleichen. Nur eine dokumentierte Komfort- oder Anzeigefunktion über einen unterstützten Weg ändern. Keine Codierung durch dieses Werkzeug."))
    features=("welcome_lights","follow_me_home","unlock_feedback","digital_speed","trip_pages","performance","eco","voltage")
    feature=st.selectbox(t("Gewünschte Funktion"),features,format_func=lambda x:t(p.CATALOG[x][1]),key="detective_feature")
    files=[st.file_uploader(label,type=["json"],key="detective_"+str(i)) for i,label in enumerate(("A1","B1","A2","B2","A3"))]
    confirm=st.checkbox(t("Nur diese Funktion wurde bewusst verändert; alle Berichte gehören zum gleichen Fahrzeug."),key="detective_confirm")
    if not all(files) or not confirm:
        st.info(t("Fünf Sicherungen aus Personalization Studio laden und Versuchsablauf bestätigen."))
        return
    backups=[_load(x,16*1024*1024) for x in files]
    if any(p.open_backup(x)[0]["profile"]["sha256"]!=profile["sha256"] for x in backups):
        raise ValueError("Backup vehicle profile mismatch")
    result=lab.detective(backups,feature)
    st.metric(t("Wiederholte Zusammenhänge"),len(result["candidates"]))
    st.metric(t("Störfaktoren"),len(result["confounders"]))
    st.caption(t("Zusammenhang ist kein Beweis für einen schreibbaren Parameter."))
    st.dataframe(pd.DataFrame(result["rows"]),hide_index=True)
    _save(result,"coding_detective")

def scenario_ui(profile):
    st.subheader("Scenario Lab")
    st.caption(t("Virtuelle Ereignisse; keine Fahrzeugzustände oder echten Lichtbefehle."))
    file=st.file_uploader(t("Experience-Projekt laden (JSON)"),type=["json"],key="scenario_project")
    project=e.verify(_load(file)) if file else st.session_state.get("experience_project")
    if not project or project["profile"]["sha256"]!=profile["sha256"] or project["sequence"] is None:
        st.info(t("Experience-Projekt mit Lichtentwurf laden oder übernehmen."))
        return
    trigger={"unlock_concept":"unlock","lock_concept":"lock","manual_preview":"manual"}[project["trigger_concept"]]
    variant=st.selectbox(t("Testszenario"),["normal","moving","ignition","unknown","repeated_trigger","blocked"],key="scenario_variant")
    events=[{"ms":0,"event":"parked"},{"ms":100,"event":"ignition_off"},{"ms":200,"event":trigger}]
    if variant=="blocked":
        events=[{"ms":0,"event":trigger},{"ms":100,"event":"tick"}]
    elif variant=="normal":
        events.append({"ms":200+project["sequence"]["duration_ms"],"event":"tick"})
    else:
        event={"moving":"moving","ignition":"ignition_on","unknown":"unknown","repeated_trigger":trigger}[variant]
        events.append({"ms":250,"event":event})
        events.append({"ms":200+project["sequence"]["duration_ms"],"event":"tick"})
    result=lab.scenario(project,events)
    st.dataframe(pd.DataFrame(result["rows"]),hide_index=True)
    st.caption(t("Am Replay-Ende wird die virtuelle Ausgabe beendet."))
    _save(result,"scenario_result")
