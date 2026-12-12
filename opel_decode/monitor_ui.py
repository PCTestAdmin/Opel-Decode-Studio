"""Independent monitor workspace; explicit reads only."""
import json
import pandas as pd
import streamlit as st
from . import monitor as m, multibrand as v, personalization as p
from .audit_vault import parse_json
from .ui_language import t
from .dpf_pro_ui import render as render_dpf_pro

def save(report,name):
    st.download_button(t("JSON-Bericht speichern"),json.dumps(report,ensure_ascii=False,indent=2,allow_nan=False),name+".json","application/json",key="monitor_"+name)

def load(file,limit=v.MAX_FILE):
    if file.size>limit:
        raise ValueError("File exceeds size limit")
    return parse_json(file.getvalue()) if limit>v.MAX_FILE else v.loads(file.getvalue())

def profile_input():
    uploaded=st.file_uploader(t("Fahrzeugprofil laden (JSON)"),type=["json"],key="monitor_profile")
    profile=v.verify_profile(load(uploaded)) if uploaded else st.session_state.get("experience_vehicle")
    if profile:
        v.verify_profile(profile)
        st.caption(f'{profile["alias"]} · {profile["model"]} · {profile["year"]}')
    else:
        st.info(t("Zuerst ein Fahrzeugprofil speichern oder importieren."))
    return profile

def dpf():
    st.subheader("DPF Monitor")
    st.caption(t("Standardisierte SAE-OBD-Werte; keine bestätigten B20DTH-Spezialparameter."))
    mode=st.radio(t("Quelle"),["Antwortimport","Linux SocketCAN"],format_func=t,key="monitor_dpf_mode")
    if mode=="Antwortimport":
        raw=st.text_area(t("Vollständige positive OBD-Antworten (eine pro Zeile)"),key="monitor_dpf_raw",max_chars=32000)
        if not raw.strip():return
        lines=[x.strip() for x in raw.splitlines() if x.strip()]
        if len(lines)>100:raise ValueError("Maximum 100 responses")
        report={"schema":"opel-dpf-import-v1","samples":[{"round":i+1,**m.decode_dpf(m._raw(x))} for i,x in enumerate(lines)],"source_kind":"recorded_response","write_enabled":False}
    else:
        iface=st.text_input("SocketCAN",value="can0",key="monitor_dpf_iface")
        rounds=int(st.number_input(t("Messrunden"),1,5,1,key="monitor_dpf_rounds"))
        confirm=st.checkbox(t("Standard-Motorendpunkt 7E0/7E8 dokumentiert; Fahrzeug sicher abgestellt, geeignete Umgebung."),key="monitor_dpf_confirm")
        if st.button(t("DPF-Daten lesen"),disabled=not confirm,key="monitor_dpf_read"):
            st.session_state.pop("monitor_dpf_result",None)
            st.session_state["monitor_dpf_result"]={"interface":iface,"rounds":rounds,"report":m.read_dpf(iface,confirm,rounds)}
        cached=st.session_state.get("monitor_dpf_result",{})
        if cached.get("interface")!=iface or cached.get("rounds")!=rounds:return
        report=cached["report"]
        st.write(t("Gemeldete DPF-PIDs"),report["advertised_dpf_pids"])
    rows=[{"round":r["round"],"pid":r["pid"],**x} for r in report["samples"] for x in r["signals"]]
    if not rows:
        st.info(t("Keine DPF-PIDs gemeldet. Keine Aussage über den Filterzustand."))
    else:
        st.dataframe(pd.DataFrame(rows),hide_index=True)
        for signal in sorted({r["signal"] for r in rows if type(r["value"]) in (int,float)}):
            values=[{"round":r["round"],"value":r["value"]} for r in rows if r["signal"]==signal and type(r["value"]) in (int,float)]
            if len(values)>1:
                st.caption(signal)
                st.line_chart(pd.DataFrame(values).set_index("round"))
    st.warning(t("Regenerations-Trigger ist nicht automatisch Rußbeladung; mittlere Distanz ist nicht die Distanz seit letzter Regeneration."))
    save(report,"dpf_report")

def dtc():
    st.subheader(t("Steuergeräte-Fehlerspeicher"))
    profile=profile_input()
    if not profile:return
    modules=st.multiselect(t("Steuergeräte"),m.MODULES,default=["ECM","BCM","IPC"],key="monitor_dtc_modules")
    responses={}
    for module in modules:
        raw=st.text_area(module+" · UDS 59 02",key="monitor_dtc_"+module,max_chars=8192)
        if raw.strip():responses[module]=raw.strip()
    if responses:
        report=m.module_report(profile,responses)
        st.dataframe(pd.DataFrame([{"module":x["module"],"count":x["count"],"availability":x["availability"]} for x in report["modules"]]),hide_index=True)
        st.write(t("Nicht gemeldet"),report["not_reported"])
        st.dataframe(pd.DataFrame([{"module":x["module"],**r} for x in report["modules"] for r in x["records"]]),hide_index=True)
        save(report,"module_dtc_report")
    with st.expander(t("Einzelnes Steuergerät live lesen")):
        module=st.selectbox(t("Steuergerät"),m.MODULES,key="monitor_live_module")
        iface=st.text_input("SocketCAN",value="can0",key="monitor_live_iface")
        rx=st.text_input("RX CAN-ID",key="monitor_live_rx")
        tx=st.text_input("TX CAN-ID",key="monitor_live_tx")
        confirm=st.checkbox(t("Physischer Endpunkt und UDS-Dienst dokumentiert; Fahrzeug steht sicher, Motor aus."),key="monitor_live_confirm")
        if st.button(t("Fehlerspeicher lesen"),disabled=not (confirm and rx and tx),key="monitor_live_read"):
            st.session_state.pop("monitor_dtc_live",None)
            result=m.read_module_dtc(module,iface,rx,tx,confirm)
            st.session_state["monitor_dtc_live"]={"profile_sha":profile["sha256"],"result":result}
        cached=st.session_state.get("monitor_dtc_live",{})
        result=cached.get("result")
        if result and cached.get("profile_sha")==profile["sha256"] and result["module"]==module and result["endpoint"]=={"interface":iface,"rx":rx,"tx":tx}:
            st.json(result)
            save(result,"single_module_dtc")
    st.caption(t("Nur gemeldete DTCs im Antwortumfang; kein vollständiger Fahrzeugscan und kein Löschen."))

def hmi():
    st.subheader("HMI Personalization")
    st.caption(t("Nur dokumentierte Originalwerte und Auswahlwerte. Kein Schreiben."))
    f=st.file_uploader(t("Original-Sicherung (JSON)"),type=["json"],key="monitor_hmi_backup")
    if not f:return
    backup=load(f,16*1024*1024)
    obs,_=p.open_backup(backup)
    if obs["module"]!="HMI":
        raise ValueError("HMI backup required")
    rpo=st.selectbox("RPO",["IO5","IO6"],key="monitor_hmi_rpo")
    family=st.checkbox(t("HMI 2.5 und Ausstattung für gewählte Funktionen bestätigt."),key="monitor_hmi_confirm")
    desired={}
    for i,r in enumerate(obs["records"]):
        if r["feature"] not in m.HMI_FEATURES:continue
        choice=st.selectbox(t(p.CATALOG[r["feature"]][1]),r["choices"],index=r["choices"].index(r["original"]),key="monitor_hmi_"+backup["sha256"]+str(i))
        st.caption(t("Originalwert")+": "+r["original"])
        if choice!=r["original"]:desired[r["parameter"]]=choice
    if desired and family:
        report=m.hmi_plan(backup,desired,rpo,"HMI 2.5",True)
        st.dataframe(pd.DataFrame(report["changes"]),hide_index=True)
        save(report,"hmi_work_order")

def service():
    st.subheader(t("Ölservice"))
    profile=profile_input()
    if not profile:return
    day=st.date_input(t("Servicedatum"),key="monitor_oil_date")
    km=int(st.number_input(t("Abgelesener Kilometerstand (km)"),0,2000000,0,key="monitor_oil_km"))
    confirm=st.checkbox(t("Ölwechsel tatsächlich durchgeführt."),key="monitor_oil_confirm")
    if confirm and day:
        report=m.oil_service(profile,day.isoformat(),km,True)
        save(report,"oil_service")
    st.caption(t("Servicenachweis, kein Zurücksetzen des Ölzählers."))

def render():
    st.header("Opel Monitor Center")
    st.warning(t("Unabhängige Implementierung. Keine OPL-Monitor-Codeübernahme. Keine ECU-Schreibzugriffe."))
    mode=st.radio(t("Werkzeug"),["Funktionsübersicht","DPF Monitor","DPF Monitor Pro","Steuergeräte-Fehlerspeicher","HMI Personalization","Ölservice"],format_func=t,key="monitor_mode")
    if mode=="DPF Monitor Pro":render_dpf_pro()
    elif mode=="DPF Monitor":dpf()
    elif mode=="Steuergeräte-Fehlerspeicher":dtc()
    elif mode=="HMI Personalization":hmi()
    elif mode=="Ölservice":service()
    else:
        en=st.session_state.get("ui_language")=="en"
        st.dataframe(pd.DataFrame([{"module":r["module"],"feature":r["en" if en else "de"],"status":r["status"],"scope":r["scope"]} for r in m.catalog()]),hide_index=True)
        st.markdown("[OPL Monitor – public function reference](https://www.oplmonitor.eu/en/)")
