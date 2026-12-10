"""Configure learned button chords and replay recorded signals safely."""
import hashlib
import json
import pandas as pd
import streamlit as st
from opel_decode import shortcuts as s, button_profiles as bp, canlog, gesture_lab as g, live_buttons as live
from opel_decode.ui_language import t, option_formatter
from live_buttons_ui import GUARDS, render_live, render_socketcan

def read(f,limit):
    if f.size>limit:
        raise ValueError(t("Datei zu groß"))
    return f.getvalue()

def save(value,name):
    st.download_button(t("JSON-Bericht speichern"),json.dumps(value,ensure_ascii=False,indent=2,allow_nan=False),name+".json","application/json",key=name)

def render_shortcuts():
    st.header("Custom Shortcut Studio")
    st.caption(t("Eigene Tastenkombinationen für das virtuelle IPC-Menü; keine Fahrzeugsteuerung."))
    mode=st.radio(t("Werkzeug"),["Tastenkombination konfigurieren","Live-Tastenbeobachtung","Linux SocketCAN"],format_func=option_formatter(),key="shortcut_mode")
    files=st.file_uploader(t("Angelernte Tastenprofile (JSON)"),type=["json"],accept_multiple_files=True,key="shortcut_profiles")
    if not files:
        st.info(t("Zuerst Tastenprofile aus dem Learner laden."))
        return
    if len(files)>bp.MAX_PROFILES:
        raise ValueError("Too many profiles")
    profiles=[bp.loads(read(f,bp.LIMIT)) for f in files]
    live.bindings(profiles)
    if mode=="Live-Tastenbeobachtung":
        render_live(profiles)
        return
    if mode=="Linux SocketCAN":
        render_socketcan(profiles)
        return
    if len(profiles)<2:
        st.info(t("Zwei unterschiedliche Tastenprofile laden."))
        return
    labels=[p["label"] for p in profiles]
    suffix=bp.digest([p["sha256"] for p in profiles])
    original=st.file_uploader(t("Tastenkombination laden (JSON)"),type=["json"],key="shortcut_config_file")
    if original:
        from opel_decode.multibrand import loads
        cfg=s.verify_config(loads(read(original,bp.LIMIT)),profiles)
        st.json(cfg)
    else:
        a,b=st.columns(2)
        default_open=next((x for x in labels if x.strip().casefold()=="set"),labels[0])
        default_close=next((x for x in labels if x.strip().casefold()=="res" and x!=default_open),next(x for x in labels if x!=default_open))
        opening=a.multiselect(t("Menü öffnen"),labels,default=[default_open],max_selections=3,key="shortcut_open_"+suffix)
        closing=b.multiselect(t("Menü schließen"),labels,default=[default_close],max_selections=3,key="shortcut_close_"+suffix)
        hold_open=a.slider(t("Haltedauer Öffnen (s)"),1.0,5.0,2.0,.25,key="shortcut_hold_open_"+suffix)
        hold_close=b.slider(t("Haltedauer Schließen (s)"),1.0,5.0,2.0,.25,key="shortcut_hold_close_"+suffix)
        try:
            cfg=s.make_config(profiles,opening,closing,hold_open,hold_close)
        except ValueError as exc:
            st.warning(str(exc))
            return
    st.success(t("Tastenkombinationen formal eindeutig. Fahrzeugfunktionen sind noch nicht verifiziert."))
    st.caption(t("Alle geladenen Tasten müssen beobachtet werden. Zusätzliche Tasten können die Kombination blockieren."))
    save(cfg,"opel_shortcut_profile")
    log=st.file_uploader(t("CAN-Aufzeichnung"),type=["log","txt"],key="shortcut_log")
    dbc=st.file_uploader(t("Passende DBC"),type=["dbc"],key="shortcut_dbc")
    if not (log and dbc):
        return
    rawlog,rawdbc=read(log,canlog.MAX_LOG),read(dbc,2*1024*1024)
    frames,_,errors=canlog.parse(rawlog.decode("utf-8-sig"))
    decoded=canlog.decode(frames,canlog.load_dbc(rawdbc.decode("utf-8-sig")))
    if errors or decoded["error_count"]:
        raise ValueError(t("Parser- oder DBC-Fehler: Auswertung gesperrt."))
    options=[None]+sorted({g.channel(r) for r in decoded["signals"]})
    mapping={}
    capture_id=hashlib.sha256(rawlog+b"\0"+rawdbc).hexdigest()
    for role,label in GUARDS.items():
        value=st.selectbox(t(label),options,format_func=lambda x:t("Nicht zugeordnet") if x is None else " / ".join(x),key="shortcut_guard_"+role+capture_id)
        if value is not None:
            mapping[role]=value
    approved=st.checkbox(t("Die Zuordnung und 0/1-Bedeutungen stammen aus der tatsächlichen Signaldokumentation."),key="shortcut_approved_"+capture_id)
    if not approved or len(mapping)!=6:
        return
    report=s.analyze(frames,decoded["signals"],profiles,cfg,mapping)
    report.update({"log_sha256":hashlib.sha256(rawlog).hexdigest(),"dbc_sha256":hashlib.sha256(rawdbc).hexdigest(),"guard_mapping":mapping})
    events=report["events"]
    if report["events_truncated"]:
        st.warning(t("Ereignisliste begrenzt; Vorschau zeigt nur gespeicherte Ereignisse."))
    pos=st.slider(t("Ereignisposition"),0,len(events),len(events),key="shortcut_pos_"+bp.digest(report)) if events else 0
    st.subheader(t("Virtuelles Zusatzmenü"))
    if pos and events[pos-1]["event"]=="open":
        st.success(t("Offen"))
        st.write("OPC / Performance · ECO · Bordcomputer")
    else:
        st.info(t("Geschlossen"))
    st.caption(t("Nur Wiedergabe. Live-Beobachtung zeigt Tasten, führt aber keine Tastenkombinationen aus."))
    st.dataframe(pd.DataFrame(events),hide_index=True)
    st.json(report["reason_counts"])
    save(report,"opel_shortcut_replay")
