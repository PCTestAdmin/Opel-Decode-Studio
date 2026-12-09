"""Offline steering button profile validation and replay."""
import json
import pandas as pd
import streamlit as st
from opel_decode import button_profiles as p, canlog
from opel_decode.ui_language import t

def render_button_replay():
    st.header("Steering Button Replay")
    st.warning(t("Nur Aufzeichnungen: keine Live-Erkennung, keine Fahrzeugsteuerung. Tastenprofile sind beobachtete Muster, keine bestätigten Opel-Signale."))
    files=st.file_uploader(t("Gespeicherte Tastenprofile (JSON)"),type=["json"],accept_multiple_files=True,key="button_replay_profiles")
    log=st.file_uploader(t("CAN-Aufzeichnung"),type=["log","txt"],key="button_replay_log")
    if not files or not log:
        st.info(t("Tastenprofile aus dem Learner und eine unabhängige Aufzeichnung laden."))
        return
    if len(files)>p.MAX_PROFILES or any(f.size>p.LIMIT for f in files) or log.size>canlog.MAX_LOG:
        raise ValueError(t("Datei zu groß"))
    profiles=[p.loads(f.getvalue()) for f in files]
    report=p.replay(log.getvalue().decode("utf-8-sig"),profiles)
    a,b,c=st.columns(3)
    a.metric(t("Tastenprofile"),len(profiles))
    b.metric(t("Ereignisse"),report["event_count"])
    c.metric(t("Zeitstempel"),t("Vorhanden") if report["timestamped"] else t("Nicht nutzbar"))
    st.caption(t("Letzter beobachteter Zustand, nicht der aktuelle Zustand im Fahrzeug."))
    st.dataframe(pd.DataFrame(report["buttons"]),hide_index=True)
    if not report["timestamped"]:
        st.warning(t("Keine nutzbaren CAN-Zeitstempel: nur Reihenfolge, keine Haltezeit oder Frischeprüfung."))
    if report["events"]:
        st.subheader(t("Tastenereignisse"))
        events=pd.DataFrame(report["events"])
        st.dataframe(events,hide_index=True,use_container_width=True)
        position=st.slider(t("Ereignisposition"),0,len(events)-1,0,key="button_replay_position") if len(events)>1 else 0
        event=report["events"][position]
        st.write(event["button"],event["event"])
        if event["observed_hold_s"] is not None:
            st.caption(t("Beobachteter Zeitabstand (s)")+f': {event["observed_hold_s"]:.3f}')
        st.download_button(t("Ereignisse als CSV"),events.to_csv(index=False).encode("utf-8"),"button_events.csv","text/csv",key="button_replay_csv")
    else:
        st.info(t("Keine passenden Tastenereignisse beobachtet."))
    if report["truncated"]:
        st.warning(t("Ereignisliste auf 5.000 Einträge begrenzt; Gesamtzahl bleibt vollständig."))
    st.download_button(t("JSON-Bericht speichern"),json.dumps(report,indent=2,ensure_ascii=False),
                       "button_replay.json","application/json",key="button_replay_json")
