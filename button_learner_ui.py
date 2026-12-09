"""Steering button learning from labeled captures, never controls the car."""
import asyncio
import hashlib
import json
import pandas as pd
import streamlit as st
from opel_decode import button_learner as b, button_profiles as profiles, ble_monitor, vgate_ble, canlog
from opel_decode.ui_language import t, option_formatter

PHASE_LABELS={
    "rest_a":"1 · Taste loslassen",
    "press_a":"2 · Taste gedrückt halten",
    "rest_b":"3 · Taste loslassen",
    "press_b":"4 · Taste erneut gedrückt halten",
    "rest_c":"5 · Taste wieder loslassen",
}

def load(file):
    if file.size>canlog.MAX_LOG:
        raise ValueError(t("Datei zu groß"))
    return file.getvalue().decode("utf-8-sig")

def render_button_learner():
    st.header("Steering Button Learner")
    st.warning(t("Nur am sicher abgestellten Fahrzeug: Motor aus, Feststellbremse angezogen. Keine Steuerung von Licht, Tempomat oder IPC."))
    label=st.text_input(t("Bezeichnung der getesteten Taste"),value="SET",max_chars=64,key="learn_label")
    mode=st.radio(t("Quelle"),["Dateien","Vgate BLE (experimentell)"],format_func=option_formatter(),key="learn_mode")
    st.caption(t("Nur eine Taste testen. Alle anderen Bedienelemente unverändert lassen. Kandidaten sind Korrelationen, keine bestätigten Opel-Signale."))
    captures={}
    live=mode=="Vgate BLE (experimentell)"
    ready=False
    if live:
        st.warning(t("BLE-Monitoring ist nicht am iCar Pro verifiziert. Nur nach unabhängiger Prüfung des lautlosen Adapterbetriebs und des korrekten Standard-CAN-Netzes verwenden. Keine SW-CAN-Unterstützung behauptet."))
        if st.button(t("BLE-Adapter suchen"),key="learn_scan"):
            st.session_state["learn_devices"]=asyncio.run(vgate_ble.scan())
        devices=st.session_state.get("learn_devices",[])
        if not devices:
            st.info(t("Zuerst Adapter suchen."))
            return
        dev=st.selectbox(t("Adapter"),devices,format_func=lambda x:x["name"]+" · "+x["address"],key="learn_device")
        rate=st.selectbox(t("Bestätigte CAN-Bitrate"),[None,500,250],format_func=lambda x:str(x) if x else "—",key="learn_rate")
        ready=st.checkbox(t("Fahrzeug steht sicher; Adapter-Silent-Modus und Bus wurden unabhängig verifiziert."),key="learn_ready")
        config=(dev["address"],rate,label)
        if st.session_state.get("learn_config")!=config:
            st.session_state["learn_config"]=config
            st.session_state["learn_captures"]={}
        captures=st.session_state.setdefault("learn_captures",{})
        st.caption(t("Vor jeder Aufnahme den angezeigten Tastenzustand herstellen und bis zum Ende halten. Die Messphase dauert vier Sekunden, zusätzlich zur Verbindungszeit."))
        if st.button(t("Lernaufnahmen zurücksetzen"),key="learn_reset"):
            captures.clear()
        for phase in b.PHASES:
            col,act=st.columns([2,1])
            col.write(t(PHASE_LABELS[phase]))
            if phase in captures:
                col.caption(t("Aufzeichnung vorhanden"))
                col.download_button(t("CAN-Aufzeichnung speichern"),captures[phase],phase+".log","text/plain",key="learn_dl_"+phase)
            if act.button(t("Aufnehmen"),disabled=not (ready and rate),key="learn_"+phase):
                captures.pop(phase,None)
                with st.spinner(t("Tastenzustand halten – Aufnahme läuft …")):
                    captures[phase]=asyncio.run(ble_monitor.capture(dev["address"],rate))
                st.rerun()
    else:
        for phase in b.PHASES:
            file=st.file_uploader(t(PHASE_LABELS[phase]),type=["log","txt"],key="learn_upload_"+phase)
            if file:
                captures[phase]=load(file)
    if set(captures)!=set(b.PHASES):
        st.info(t("Alle fünf Aufzeichnungen werden benötigt."))
        return
    report=b.analyze(captures)
    report["button_label"]=label
    report["source"]="experimental_ble" if live else "user_files"
    report["capture_sha256"]={p:hashlib.sha256(captures[p].encode()).hexdigest() for p in b.PHASES}
    a,c=st.columns(2)
    a.metric(t("Passende Kandidaten"),report["candidate_count"])
    c.metric(t("Vergleichbare Kanäle"),report["eligible_channels"])
    if not report["candidates"]:
        st.info(t("Kein wiederholbares Bitmuster gefunden. Das Signal könnte auf einem anderen Bus liegen oder anders kodiert sein."))
    else:
        st.dataframe(pd.DataFrame(report["candidates"]),hide_index=True)
        st.caption(t("Mehrere Kandidaten sind möglich. Eine weitere unabhängige Aufnahme kann einen Kandidaten prüfen, aber nicht seine OEM-Bedeutung beweisen."))
        indices=list(range(len(report["candidates"])))
        candidate=report["candidates"][st.selectbox(t("Kandidat prüfen"),indices,
            format_func=lambda i:f'{report["candidates"][i]["channel"]} / byte {report["candidates"][i]["byte_index"]} / bit {report["candidates"][i]["bit_index_lsb0"]}',key="learn_candidate")]
        f=st.file_uploader(t("Unabhängige Kontrollaufnahme"),type=["log","txt"],key="learn_check")
        if f:
            check=b.check_candidate(load(f),candidate)
            st.json(check)
        if live and st.button(t("Kontrollaufnahme starten"),disabled=not (ready and rate),key="learn_check_live"):
            with st.spinner(t("Tastenzustand halten – Aufnahme läuft …")):
                check=b.check_candidate(asyncio.run(ble_monitor.capture(dev["address"],rate)),candidate)
            st.json(check)
        with st.expander(t("Tastenprofil mit Kontrollaufnahmen erstellen")):
            st.caption(t("Drei zusätzliche, getrennt erfasste Aufnahmen: Ruhe, dieselbe Taste und eine andere Taste. Dateihashes allein beweisen keine unabhängige Erfassung."))
            alias=st.text_input(t("Privates Fahrzeugkürzel (keine FIN)"),max_chars=64,key="learn_profile_alias")
            other=st.text_input(t("Bezeichnung der anderen getesteten Taste"),max_chars=64,key="learn_other_label")
            control_rest=st.file_uploader(t("Kontrolle: keine Taste gedrückt"),type=["log","txt"],key="learn_profile_rest")
            control_press=st.file_uploader(t("Kontrolle: Zieltaste gedrückt"),type=["log","txt"],key="learn_profile_press")
            control_other=st.file_uploader(t("Kontrolle: nur andere Taste gedrückt"),type=["log","txt"],key="learn_profile_other")
            confirm=st.checkbox(t("Kontrollen stammen aus getrennten Aufnahmen unter vergleichbaren Bedingungen."),key="learn_profile_confirm")
            if all((control_rest,control_press,control_other,alias.strip(),other.strip(),confirm)):
                if other.strip().casefold()==label.strip().casefold():
                    st.error(t("Die andere Taste muss sich von der Zieltaste unterscheiden."))
                else:
                    try:
                        profile=profiles.make_profile(label,alias,candidate,captures,load(control_rest),load(control_press),load(control_other))
                    except ValueError as exc:
                        st.warning(str(exc))
                    else:
                        st.success(t("Kontrollmuster stimmen überein. OEM-Bedeutung weiterhin unbestätigt."))
                        st.download_button(t("Tastenprofil speichern"),json.dumps(profile,indent=2,ensure_ascii=False),"steering_button_profile.json","application/json",key="learn_profile_download")
    st.download_button(t("JSON-Bericht speichern"),json.dumps(report,indent=2,ensure_ascii=False),
                       "steering_button_candidates.json","application/json",key="learn_report")
