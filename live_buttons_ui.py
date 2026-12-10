"""Live observations and virtual menu replay; never controls the original IPC."""
import asyncio
import json
import pandas as pd
import streamlit as st
from opel_decode import live_buttons as l, button_profiles as p, ble_monitor, vgate_ble, canlog, cluster
from opel_decode.ui_language import t, option_formatter
import hashlib
from opel_decode import socketcan_monitor

GUARDS={"light_off":"Lichtschalter AUS (1 = AUS)","ignition_on":"Zündung (1 = an)",
        "cruise_active":"Tempomat aktiv (1 = aktiv)","parking_brake":"Feststellbremse (1 = angezogen)",
        "speed":"Geschwindigkeit (km/h)","rpm":"Motordrehzahl (rpm)"}

def read(file,limit):
    if file.size>limit:
        raise ValueError(t("Datei zu groß"))
    return file.getvalue()

def render_live(profiles):
    st.warning(t("Experimenteller BLE-Monitor. Nur nach unabhängiger Prüfung des Silent-Modus und des richtigen CAN-Netzes am sicher abgestellten Fahrzeug verwenden."))
    if st.button(t("BLE-Adapter suchen"),key="live_button_scan"):
        st.session_state["live_button_devices"]=asyncio.run(vgate_ble.scan())
    devices=st.session_state.get("live_button_devices",[])
    if not devices:
        return
    dev=st.selectbox(t("Adapter"),devices,format_func=lambda x:x["name"]+" · "+x["address"],key="live_button_device")
    rate=st.selectbox(t("Bestätigte CAN-Bitrate"),[None,500,250],format_func=lambda x:str(x) if x else "—",key="live_button_rate")
    seconds=st.slider(t("Beobachtungsdauer (s)"),4,8,8,key="live_button_seconds")
    ready=st.checkbox(t("Fahrzeug steht sicher; Adapter-Silent-Modus und Bus wurden unabhängig verifiziert."),key="live_button_ready")
    if st.button(t("Live-Beobachtung starten"),disabled=not (ready and rate),key="live_button_start"):
        engine=l.LiveButtons(profiles)
        st.session_state.pop("live_button_report",None)
        view=st.empty()
        st.caption(t("Vorläufige Beobachtungen. BLE-Empfangszeit ist keine CAN-Zeit; keine Haltezeitsteuerung."))
        def observe(frames,now):
            for frame in frames:
                engine.feed(frame,now)
            engine.tick(now)
            view.table(pd.DataFrame([{"button":k,"state":v} for k,v in engine.report()["states"].items()]))
        try:
            asyncio.run(ble_monitor.capture(dev["address"],rate,seconds,observe))
        finally:
            engine.close(engine.clock if engine.clock is not None else 0)
            view.table(pd.DataFrame([{"button":k,"state":v} for k,v in engine.report()["states"].items()]))
        st.session_state["live_button_report"]=engine.report()
    report=st.session_state.get("live_button_report")
    if report and report.get("profile_sha256")==[x["sha256"] for x in profiles]:
        st.caption(t("Letzte abgeschlossene Beobachtung; alle aktuellen Zustände sind unbekannt."))
        st.dataframe(pd.DataFrame(report["events"]),hide_index=True)
        st.download_button(t("JSON-Bericht speichern"),json.dumps(report,indent=2),"live_button_observation.json","application/json",key="live_button_download")

def render_gesture(profiles):
    st.caption(t("Virtuelles Zusatzmenü aus SET/RES-Profilen und sechs dokumentierten DBC-Signalen. Nur zeitgestempelte Aufzeichnungen."))
    if len(profiles)<2:
        st.info(t("Zwei unterschiedliche Tastenprofile laden."))
        return
    labels=[x["label"] for x in profiles]
    a,b=st.columns(2)
    set_label=a.selectbox("SET",labels,key="bridge_set")
    res_label=b.selectbox("RES",labels,index=1,key="bridge_res")
    if set_label==res_label:
        st.warning(t("SET und RES müssen verschiedene Profile sein."))
        return
    log=st.file_uploader(t("CAN-Aufzeichnung"),type=["log","txt"],key="bridge_log")
    dbc=st.file_uploader(t("Passende DBC"),type=["dbc"],key="bridge_dbc")
    if not (log and dbc):
        return
    frames,_,errors=canlog.parse(read(log,canlog.MAX_LOG).decode("utf-8-sig"))
    decoded=canlog.decode(frames,canlog.load_dbc(read(dbc,2*1024*1024).decode("utf-8-sig")))
    if errors or decoded["error_count"]:
        raise ValueError(t("Parser- oder DBC-Fehler: Auswertung gesperrt."))
    channels=[None]+sorted(cluster.channels(decoded["signals"]))
    mapping={}
    for role,label in GUARDS.items():
        key=st.selectbox(t(label),channels,format_func=lambda x:t("Nicht zugeordnet") if x is None else " / ".join(x),key="bridge_"+role)
        if key is not None:
            mapping[role]=key
    approved=st.checkbox(t("Die Zuordnung und 0/1-Bedeutungen stammen aus der tatsächlichen Signaldokumentation."),key="bridge_confirm")
    if not approved or len(mapping)!=6:
        return
    lookup={x["label"]:x for x in profiles}
    report=l.gesture_replay(frames,decoded["signals"],lookup[set_label],lookup[res_label],mapping)
    report["log_sha256"]=hashlib.sha256(log.getvalue()).hexdigest()
    report["dbc_sha256"]=hashlib.sha256(dbc.getvalue()).hexdigest()
    events=report["events"]
    position=st.slider(t("Ereignisposition"),0,len(events),len(events),key="bridge_position") if events else 0
    opened=bool(position and events[position-1]["event"]=="open")
    st.subheader(t("Virtuelles Zusatzmenü"))
    if opened:
        st.success(t("Offen"))
        st.write("OPC / Performance · ECO · Bordcomputer")
    else:
        st.info(t("Geschlossen"))
    st.caption(t("Nur Wiedergabe des gewählten Zeitpunkts. Keine Änderung am originalen Tacho."))
    st.dataframe(pd.DataFrame(events),hide_index=True)
    st.download_button(t("JSON-Bericht speichern"),json.dumps(report,indent=2),"profile_gesture_replay.json","application/json",key="bridge_export")

def render_socketcan(profiles):
    st.warning(t("Linux SocketCAN: nur mit geeignetem, bereits eingerichtetem und unabhängig geprüftem Listen-only-Interface. Kein automatischer Buswechsel."))
    interface=st.text_input(t("CAN-Interface"),value="can0",key="socketcan_interface")
    seconds=st.slider(t("Beobachtungsdauer (s)"),10,300,30,key="socketcan_seconds")
    if st.button(t("Interface prüfen"),key="socketcan_check"):
        st.json(socketcan_monitor.inspect(interface))
    ready=st.checkbox(t("Fahrzeug steht sicher; Adapter-Silent-Modus und Bus wurden unabhängig verifiziert."),key="socketcan_ready")
    if st.button(t("Live-Beobachtung starten"),disabled=not ready,key="socketcan_start"):
        st.session_state.pop("socketcan_report",None)
        view=st.empty()
        def observe(report):
            view.table(pd.DataFrame([{"button":k,"state":v} for k,v in report["states"].items()]))
        report=socketcan_monitor.monitor(interface,profiles,seconds,observe)
        st.session_state["socketcan_report"]=report
    report=st.session_state.get("socketcan_report")
    if report and report.get("profile_sha256")==[x["sha256"] for x in profiles] and report["interface_check"]["interface"]==interface:
        st.caption(t("Letzte abgeschlossene Beobachtung; alle aktuellen Zustände sind unbekannt."))
        st.write("Frames:",report["frames_received"],"End:",report["end_reason"])
        st.dataframe(pd.DataFrame(report["events"]),hide_index=True)
        st.download_button(t("JSON-Bericht speichern"),json.dumps(report,indent=2),"socketcan_button_observation.json","application/json",key="socketcan_export")

def render_readiness():
    st.subheader(t("Bereitschaft für originales UDD"))
    st.error(t("Echte UDD-Codierung und Menünavigation sind nicht verfügbar."))
    st.caption("Insignia A 2017 · UDD 4.2 · 2.0 CDTI 170 PS · Vgate iCar Pro BLE")
    st.table(pd.DataFrame([
        {"item":t("Tastenprofile"),"status":t("Am Fahrzeug zu prüfen"),"evidence":t("Nur nach eigener Messung aussagekräftig.")},
        {"item":t("IPC-Identifikation"),"status":t("Am Fahrzeug zu prüfen"),"evidence":"F188 / F189 / F191"},
        {"item":t("Passender Adapter und Bus"),"status":t("Am Fahrzeug zu prüfen"),"evidence":t("iCar Pro nicht für OPL Dashboard Options ausgewiesen.")},
        {"item":t("UDD-Menü-Navigationsprotokoll"),"status":t("Nicht verifiziert"),"evidence":t("Kein belegter fahrzeugspezifischer Weg.")},
        {"item":t("Vollständiges ECU-Backup und Recovery"),"status":t("Nicht verifiziert"),"evidence":t("Safety Vault ist kein vollständiges Steuergerätebackup.")},
    ]))
    st.markdown("[OPL Monitor Dashboard Options](https://www.oplmonitor.eu/en/) · [SocketCAN](https://docs.kernel.org/networking/can.html)")
    st.caption(t("Diese Übersicht ist eine Entwicklungs-Checkliste, keine Schreibfreigabe."))

def render_live_buttons():
    st.header("Live Steering & Virtual IPC")
    st.warning(t("Keine Steuerung des originalen Kombiinstruments oder anderer Fahrzeugfunktionen."))
    files=st.file_uploader(t("Gespeicherte Tastenprofile (JSON)"),type=["json"],accept_multiple_files=True,key="live_profiles")
    mode=st.radio(t("Quelle"),["Live-Beobachtung (experimentell)","Linux SocketCAN","Virtuelle Menü-Wiedergabe","UDD-Bereitschaft"],format_func=option_formatter(),key="live_mode")
    if mode=="UDD-Bereitschaft":
        render_readiness()
        return
    if not files:
        st.info(t("Zuerst Tastenprofile aus dem Learner laden."))
        return
    if len(files)>p.MAX_PROFILES:
        raise ValueError("Too many profiles")
    profiles=[p.loads(read(f,p.LIMIT)) for f in files]
    l.bindings(profiles)
    if mode=="Live-Beobachtung (experimentell)":
        render_live(profiles)
    elif mode=="Linux SocketCAN":
        render_socketcan(profiles)
    else:
        render_gesture(profiles)
