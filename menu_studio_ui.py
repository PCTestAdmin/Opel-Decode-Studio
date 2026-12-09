"""Focused OPC/UDD menu audit and service work-order UI."""
import json
import pandas as pd
import streamlit as st
from opel_decode import menu_studio as m, customizer

def render_menu_studio():
    st.header("OPC & UDD Menu Studio")
    st.caption("Insignia A 2017 · UDD 4,2 Zoll · 2.0 CDTI 170 PS")
    st.warning("Offline-Analyse und Werkstattauftrag. Keine echte Freischaltung, kein Fahrzeug-Schreibzugriff.")
    a,b=st.columns(2)
    f=a.file_uploader("Autorisierter IPC-XML-Export (optional)",type=["xml"],key="menu_xml")
    identity_file=b.file_uploader("IPC-Identifikation (optional)",type=["json"],key="menu_identity")
    identity=None
    observed={}
    if identity_file:
        if identity_file.size>1024*1024:
            raise ValueError("Identifikationsbericht zu groß")
        identity=json.loads(identity_file.getvalue())
        st.write("Hardware-/Software-Kennungen",customizer.inventory(identity))
    if f:
        if f.size>m.LIMIT:
            raise ValueError("XML zu groß")
        report=m.inspect_xml(f.getvalue())
        observed=report["states"]
        st.caption("XML-Treffer sind Hinweise aus anderen GM-Varianten, nicht bestätigte UDD-Zustände.")
        st.dataframe(pd.DataFrame(report["matches"]),hide_index=True)
        st.download_button("XML-Prüfbericht",json.dumps(report,ensure_ascii=False,indent=2),
                           "ipc_xml_inspection.json","application/json")
    st.subheader("Menüs und Zusatzseiten")
    st.caption("Aktuellen Zustand am Fahrzeug oder im dokumentierten Export prüfen. Unbekannte Werte bleiben unbekannt.")
    requested={}
    confirmed={}
    for category in ("Performance","ECO","Bordcomputer","Design"):
        with st.expander(category,expanded=category=="Performance"):
            for key,(title,group,note) in m.CATALOG.items():
                if group!=category:
                    continue
                x,y,z=st.columns([2,1,1])
                x.write(title)
                x.caption(note)
                old=y.selectbox("Ist",list(m.STATES),index=m.STATES.index(observed.get(key,"unknown")),
                    format_func=lambda v:{"enabled":"Aktiv","disabled":"Aus","unknown":"Unbekannt","conflict":"Widerspruch"}[v],
                    key="menu_actual_"+key)
                desired=z.selectbox("Soll",["Unverändert","Aktivieren","Deaktivieren"],key="menu_desired_"+key)
                confirmed[key]=old
                if desired!="Unverändert":
                    requested[key]=desired=="Aktivieren"
    report=m.plan(confirmed,requested,identity)
    st.subheader("Änderungsliste")
    if report["changes"]:
        st.dataframe(pd.DataFrame(report["changes"]),hide_index=True)
    else:
        st.info("Wähle mindestens eine gewünschte Menüänderung.")
    st.error("Codierung nicht verfügbar: exakte UDD-Parameter, vollständiges Backup und Wiederherstellung sowie geeigneter Adapter nicht verifiziert.")
    st.download_button("Werkstattauftrag als JSON",json.dumps(report,ensure_ascii=False,indent=2),
                       "udd_menu_work_order.json","application/json",disabled=not requested)
    st.markdown("[OPL Monitor Dashboard Options](https://www.oplmonitor.eu/en/) · [Insignia-A-Funktionsübersicht](https://opelbordcomputer.de/insignia_a.php)")
    st.caption("Öltemperatur kann laut Freischaltanbieter bei Dieselmotoren falsch angezeigt werden. Alle Funktionen bleiben ausstattungs- und softwareabhängig.")
