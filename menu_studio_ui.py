"""Focused OPC/UDD menu audit and service work-order UI."""
import json
import pandas as pd
import streamlit as st
from opel_decode.ui_language import t
from opel_decode import menu_studio as m, customizer

def render_menu_studio():
    st.header("OPC & UDD Menu Studio")
    st.caption(t("Insignia A 2017 · UDD 4,2 Zoll · 2.0 CDTI 170 PS"))
    st.warning(t("Offline-Analyse und Werkstattauftrag. Keine echte Freischaltung, kein Fahrzeug-Schreibzugriff."))
    a,b=st.columns(2)
    f=a.file_uploader(t("Autorisierter IPC-XML-Export (optional)"),type=["xml"],key="menu_xml")
    identity_file=b.file_uploader(t("IPC-Identifikation (optional)"),type=["json"],key="menu_identity")
    identity=None
    observed={}
    if identity_file:
        if identity_file.size>1024*1024:
            raise ValueError("Identifikationsbericht zu groß")
        identity=json.loads(identity_file.getvalue())
        st.write(t("Hardware-/Software-Kennungen"),customizer.inventory(identity))
    if f:
        if f.size>m.LIMIT:
            raise ValueError("XML zu groß")
        report=m.inspect_xml(f.getvalue())
        observed=report["states"]
        st.caption(t("XML-Treffer sind Hinweise aus anderen GM-Varianten, nicht bestätigte UDD-Zustände."))
        st.dataframe(pd.DataFrame(report["matches"]),hide_index=True)
        st.download_button(t("XML-Prüfbericht"),json.dumps(report,ensure_ascii=False,indent=2),
                           "ipc_xml_inspection.json","application/json")
    st.subheader(t("Menüs und Zusatzseiten"))
    st.caption(t("Aktuellen Zustand am Fahrzeug oder im dokumentierten Export prüfen. Unbekannte Werte bleiben unbekannt."))
    requested={}
    confirmed={}
    for category in ("Performance","ECO","Bordcomputer","Design"):
        with st.expander(t(category),expanded=category=="Performance"):
            for key,(title,group,note) in m.CATALOG.items():
                if group!=category:
                    continue
                x,y,z=st.columns([2,1,1])
                x.write(t(title))
                x.caption(t(note))
                old=y.selectbox(t("Ist"),list(m.STATES),index=m.STATES.index(observed.get(key,"unknown")),
                    format_func=lambda v:t({"enabled":"Aktiv","disabled":"Aus","unknown":"Unbekannt","conflict":"Widerspruch"}[v]),
                    key="menu_actual_"+key)
                desired=z.selectbox(t("Soll"),["Unverändert","Aktivieren","Deaktivieren"],format_func=t,key="menu_desired_"+key)
                confirmed[key]=old
                if desired!="Unverändert":
                    requested[key]=desired=="Aktivieren"
    report=m.plan(confirmed,requested,identity)
    st.subheader(t("Änderungsliste"))
    if report["changes"]:
        st.dataframe(pd.DataFrame(report["changes"]),hide_index=True)
    else:
        st.info(t("Wähle mindestens eine gewünschte Menüänderung."))
    st.error(t("Codierung nicht verfügbar: exakte UDD-Parameter, vollständiges Backup und Wiederherstellung sowie geeigneter Adapter nicht verifiziert."))
    st.download_button(t("Werkstattauftrag als JSON"),json.dumps(report,ensure_ascii=False,indent=2),
                       "udd_menu_work_order.json","application/json",disabled=not requested)
    st.markdown(t("[OPL Monitor Dashboard Options](https://www.oplmonitor.eu/en/) · [Insignia-A-Funktionsübersicht](https://opelbordcomputer.de/insignia_a.php)"))
    st.caption(t("Öltemperatur kann laut Freischaltanbieter bei Dieselmotoren falsch angezeigt werden. Alle Funktionen bleiben ausstattungs- und softwareabhängig."))
