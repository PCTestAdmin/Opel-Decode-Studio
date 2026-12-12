"""DPF Pro: BLE live observations, transitions and portable local history."""
import asyncio
import json
import pandas as pd
import streamlit as st
from . import dpf_pro as d, vgate_ble as ble, multibrand as v
from .api import OpelMonitor
from .ui_language import t
from .audit_vault import parse_json

def _save(data,name):
    st.download_button(t("JSON-Bericht speichern"),json.dumps(data,ensure_ascii=False,indent=2,allow_nan=False),name+".json","application/json",key="dpf_pro_"+name)

def _status(result):
    state=result["last_observed_regeneration"]
    return t("Aktiv") if state is True else t("Inaktiv") if state is False else t("Unbekannt")

def render():
    st.subheader("DPF Monitor Pro")
    st.caption(t("iCar Pro BLE / ELM327 · Nur lesende Motordiagnose."))
    st.info(t("OPL Monitor am Insignia A B20DTH mit iCar Pro erfolgreich getestet (Nutzerbericht). Eigene Messung noch nicht hardwarevalidiert."))
    file=st.file_uploader(t("Fahrzeugprofil laden (JSON)"),type=["json"],key="dpf_pro_profile")
    profile=v.verify_profile(v.loads(file.getvalue())) if file else st.session_state.get("experience_vehicle")
    if profile is None:
        alias=st.text_input(t("Privates Fahrzeugkürzel"),key="dpf_pro_alias",max_chars=64)
        if alias.strip():
            profile=v.make_profile("Opel","Insignia A",2017,"diesel",alias)
    if profile is None:
        st.info(t("Zuerst ein Fahrzeugprofil speichern oder importieren."))
        return
    v.verify_profile(profile)
    if profile["powertrain"]!="diesel" or profile["endpoint"]!=0x7E0 or profile["rate"]!=500:
        st.warning(t("DPF Pro benötigt ein Dieselprofil mit dokumentiertem Standard-Motorendpunkt."))
        return
    st.caption(f'{profile["alias"]} · {profile["model"]} · {profile["year"]}')
    all_reports=st.session_state.setdefault("dpf_pro_history",{})
    recordings=all_reports.get(profile["sha256"],[])
    if st.button(t("BLE-Adapter suchen"),key="dpf_pro_scan"):
        st.session_state["dpf_pro_devices"]=asyncio.run(ble.scan())
    devices=st.session_state.get("dpf_pro_devices",[])
    if devices:
        dev=st.selectbox("Adapter",devices,format_func=lambda x:f'{x["name"]} · {x["rssi"]} dBm',key="dpf_pro_device")
        cols=st.columns(2)
        seconds=cols[0].selectbox(t("Aufnahmedauer (s)"),[15,30,60,120,180,300],index=2,key="dpf_pro_seconds")
        interval=cols[1].selectbox(t("Messintervall (s)"),[2,5,10,15],index=1,key="dpf_pro_interval")
        candidate_ok=profile["model"]=="Insignia A" and profile["year"] in (2016,2017)
        candidates=st.checkbox(t("Experimentelle B20DTH-Referenzabfragen"),disabled=not candidate_ok,key="dpf_pro_candidates") and candidate_ok
        if candidates:
            st.warning(t("Community-Hinweise: Distanz nur als Kandidat, Ruß nur als Rohwert. Keine bestätigte Umrechnung."))
        confirm=st.checkbox(t("Standard-Motorendpunkt bestätigt; Fahrzeug sicher abgestellt, geeignete Belüftung. Andere OBD-Apps geschlossen."),key="dpf_pro_confirm")
        if st.button(t("DPF-Aufzeichnung starten"),disabled=not confirm,key="dpf_pro_start"):
            panel=st.empty()
            last_events=0
            def update(result):
                nonlocal last_events
                latest={}
                for row in result["signals"]:
                    latest[row["signal"]]=row
                with panel.container():
                    st.metric(t("Zuletzt gemeldete Regeneration"),_status(result))
                    st.dataframe(pd.DataFrame(list(latest.values())),hide_index=True)
                if len(result["events"])>last_events:
                    for event in result["events"][last_events:]:
                        if event["event"] in ("regeneration_started","regeneration_ended"):
                            st.toast(t(event["event"]))
                    last_events=len(result["events"])
            report=asyncio.run(OpelMonitor.record_dpf_ble(dev["address"],profile,seconds,interval,candidates,confirmed=confirm,on_sample=update))
            panel.empty()
            recordings=d.history(profile,recordings[-49:]+[report])["recordings"]
            all_reports[profile["sha256"]]=recordings
    else:
        st.caption(t("Adapter einstecken, Bluetooth einschalten, andere OBD-Apps schließen und suchen."))
    imported=st.file_uploader(t("DPF-Aufzeichnungen oder Historie laden"),type=["json"],accept_multiple_files=True,key="dpf_pro_import")
    if imported and st.button(t("Aufzeichnungen übernehmen"),key="dpf_pro_import_button"):
        if len(imported)>50:raise ValueError("Maximum 50 files")
        incoming=[]
        for f in imported:
            if f.size>16*1024*1024:raise ValueError("File exceeds 16 MiB")
            value=parse_json(f.getvalue())
            if not isinstance(value,dict):raise ValueError("Invalid history file")
            if value.get("schema")=="opel-dpf-pro-history-v1":
                if value.get("profile",{}).get("sha256")!=profile["sha256"]:raise ValueError("Vehicle profile mismatch")
                if not isinstance(value.get("recordings"),list) or len(value["recordings"])>50:raise ValueError("Invalid history recording list")
                incoming.extend(value["recordings"])
            else:incoming.append(value)
            if len(incoming)>50:raise ValueError("Maximum 50 incoming recordings")
        merged={r["sha256"]:r for r in recordings+[d.verify(r) for r in incoming]}
        recordings=d.history(profile,list(merged.values()))["recordings"]
        all_reports[profile["sha256"]]=recordings
    if not recordings:return
    history=d.history(profile,recordings)
    selected=st.selectbox(t("Aufzeichnung"),list(range(len(recordings))),index=len(recordings)-1,format_func=lambda i:recordings[i]["captured_utc"],key="dpf_pro_selection_"+profile["sha256"])
    report=recordings[selected]
    result=d.analyze(report["samples"])
    st.metric(t("Zuletzt gemeldete Regeneration"),_status(result))
    st.caption(t("Gespeicherte Messung, kein aktueller Fahrzeugstatus."))
    st.write(t("Gemeldete DPF-PIDs"),report["advertised_pids"])
    if result["signals"]:
        df=pd.DataFrame(result["signals"])
        st.dataframe(df,hide_index=True)
        for signal,g in df.groupby("signal"):
            values=[{"seconds":r["seconds"],"value":r["value"]} for r in result["signals"] if r["signal"]==signal and type(r["value"]) in (int,float)]
            if values:
                st.caption(signal+" · "+str(g["unit"].iloc[0]))
                st.line_chart(pd.DataFrame(values).set_index("seconds"))
        st.download_button(t("Messwerte als CSV"),df.to_csv(index=False).encode(),"dpf_pro.csv","text/csv",key="dpf_pro_csv")
    for issue in report["issues"]:st.warning(issue)
    st.subheader(t("Regenerationshistorie"))
    st.caption(t("Dauer = beobachteter aktiver Zeitraum, nicht zwingend vollständige Regeneration. Messlücken gelten als unbekannt."))
    if history["events"]:st.dataframe(pd.DataFrame(history["events"]),hide_index=True)
    if history["episodes"]:st.dataframe(pd.DataFrame(history["episodes"]),hide_index=True)
    _save(report,"dpf_recording")
    _save(history,"dpf_history")
    st.caption(t("Historie lokal als JSON speichern und später wieder laden. Keine Hintergrundüberwachung."))
