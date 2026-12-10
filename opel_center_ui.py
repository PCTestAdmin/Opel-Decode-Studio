"""Opel-only vehicle profiles and read-only emissions diagnostics."""
import asyncio
import hashlib
import json
import pandas as pd
import streamlit as st
from opel_decode import multibrand as m, vgate_ble, canlog
from opel_decode.ui_language import t, option_formatter

def save(value,name,key):
    st.download_button(t("JSON-Bericht speichern"),json.dumps(value,ensure_ascii=False,indent=2,allow_nan=False),name,"application/json",key=key)

def load(f,limit=m.MAX_FILE):
    if f.size>limit:
        raise ValueError(t("Datei zu groß"))
    return f.getvalue()

def profile_ui():
    f=st.file_uploader(t("Fahrzeugprofil laden (JSON)"),type=["json"],key="opel_profile_load")
    if f:
        return m.verify_profile(m.loads(load(f)))
    model=st.selectbox(t("Opel-Baureihe"),m.MODELS,format_func=option_formatter(),key="opel_model")
    year=st.number_input(t("Baujahr"),1980,2100,2017,key="opel_year")
    power=st.selectbox(t("Antriebsart"),["diesel","petrol","hybrid","electric","other"],format_func=option_formatter(),key="opel_power")
    alias=st.text_input(t("Privates Fahrzeugkürzel (keine FIN)"),max_chars=64,key="opel_alias")
    endpoint=st.selectbox(t("Dokumentierter physischer OBD-Endpunkt"),list(range(0x7e0,0x7e8)),format_func=lambda x:f"{x:03X} / {x+8:03X}",key="opel_endpoint")
    rate=st.selectbox(t("Bestätigte CAN-Bitrate"),[500,250],key="opel_rate")
    if alias.strip():
        return m.make_profile("Opel",model,year,power,alias,endpoint,rate)
    return None

def show_report(r):
    a,b,c=st.columns(3)
    for col,name,key in ((a,"Fehler gespeichert","stored"),(b,"Fehler ausstehend","pending"),(c,"Permanente Fehler","permanent")):
        col.metric(t(name),len(r["codes"][key]) if r["codes"][key] is not None else "—")
    st.caption(t("— bedeutet unbekannt, nicht fehlerfrei."))
    for name,codes in r["codes"].items():
        st.write(t(name), codes if codes is not None else t("Unbekannt"))
    if r["readiness"]:
        d=r["readiness"]
        st.write("MIL:",t("Aktiv") if d["mil_on"] else t("Aus"))
        st.caption(t("Abgasbezogene Prüfbereitschaft; keine HU/AU-Bescheinigung."))
        st.dataframe(pd.DataFrame(d["monitors"]),hide_index=True)
    st.write(t("Gemeldete PID-Unterstützung: "),r["advertised_pids"])
    for issue in r["issues"]:
        st.warning(issue)
    save(r,"opel_obd_health.json","opel_report")

def render_opel_center():
    st.header("Opel Vehicle Center")
    st.warning(t("Nur Opel-Fahrzeugprofile. Baureihenauswahl ist keine bestätigte Hardwarekompatibilität. Standardisierte OBD-Diagnose, keine Codierung."))
    mode=st.radio(t("Werkzeug"),["Fahrzeug & Diagnose","Diagnosevergleich","Signalbibliothek"],format_func=option_formatter(),key="opel_mode")
    if mode=="Diagnosevergleich":
        a,b=st.columns(2)
        fa=a.file_uploader(t("Diagnosebericht A"),type=["json"],key="opel_a")
        fb=b.file_uploader(t("Diagnosebericht B"),type=["json"],key="opel_b")
        if fa and fb:
            r=m.compare(m.loads(load(fa)),m.loads(load(fb)))
            st.json(r["code_changes"])
            st.dataframe(pd.DataFrame(r["readiness_changes"]),hide_index=True)
            save(r,"opel_obd_comparison.json","opel_compare")
        return
    p=profile_ui()
    if not p:
        st.info(t("Zuerst ein Fahrzeugkürzel angeben."))
        return
    st.caption("Opel · "+p["model"]+" · "+str(p["year"]))
    save(p,"opel_vehicle_profile.json","opel_profile_save")
    if mode=="Signalbibliothek":
        st.caption(t("Eigene DBC prüfen und mit dem Fahrzeugprofil verknüpfen. Keine automatische OEM-Signalerkennung."))
        f=st.file_uploader(t("Passende DBC"),type=["dbc"],key="opel_dbc")
        if f:
            raw=load(f,2*1024*1024)
            db=canlog.load_dbc(raw.decode("utf-8-sig"))
            rows=[]
            for msg in db.messages:
                for sig in msg.signals:
                    if len(rows)>=200000:
                        raise ValueError("Signal limit exceeded")
                    rows.append({"message":msg.name,"id":f"{msg.frame_id:0{8 if msg.is_extended_frame else 3}X}","extended":msg.is_extended_frame,
                                 "signal":sig.name,"unit":sig.unit,"start":sig.start,"length":sig.length,
                                 "byte_order":sig.byte_order,"scale":sig.scale,"offset":sig.offset})
            st.dataframe(pd.DataFrame(rows[:5000]),hide_index=True)
            save({"schema":"opel-dbc-inventory-v1","profile":p,"dbc_sha256":hashlib.sha256(raw).hexdigest(),
                  "signals":rows,"verified_oem":False},"opel_signal_inventory.json","opel_inventory")
        return
    source=st.radio(t("Quelle"),["OBD-Antworten importieren","Vgate BLE (experimentell)"],format_func=option_formatter(),key="opel_source")
    if source=="OBD-Antworten importieren":
        st.caption(t("Vollständige OBD-Antworten ohne CAN-Header oder ISO-TP-PCI eingeben. Keine Rohbefehle senden."))
        records={}
        for cmd in ("0100","0120","0140","0101","03","07","0A"):
            value=st.text_input(cmd,max_chars=8192,key="opel_raw_"+cmd)
            if value.strip():
                records[cmd]=value.strip()
        if records:
            show_report(m.report(p,records))
        return
    if p["powertrain"]=="electric":
        st.info(t("Reine Elektrofahrzeuge benötigen eigene dokumentierte Diagnoseprofile; kein Standardscan angeboten."))
        return
    if st.button(t("BLE-Adapter suchen"),key="opel_scan"):
        st.session_state["opel_devices"]=asyncio.run(vgate_ble.scan())
    devices=st.session_state.get("opel_devices",[])
    if not devices:
        return
    dev=st.selectbox(t("Adapter"),devices,format_func=lambda x:x["name"]+" · "+x["address"],key="opel_device")
    confirmed=st.checkbox(t("Fahrzeug sicher abgestellt, Motor aus, Zündung an; Endpunkt und Bitrate für dieses Fahrzeug dokumentiert."),key="opel_confirm")
    if st.button(t("OBD-Gesundheitscheck starten"),disabled=not confirmed,key="opel_start"):
        st.session_state.pop("opel_report",None)
        with st.spinner(t("Lesende Diagnose läuft …")):
            r=asyncio.run(vgate_ble.run(dev["address"],health_profile=p))["health"]
        st.session_state["opel_report"]=r
    r=st.session_state.get("opel_report")
    if r and r["profile"]["sha256"]==p["sha256"]:
        show_report(r)
