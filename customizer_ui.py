"""UDD customization workflow: real read-only acquisition and request export."""
import json
import streamlit as st
from opel_decode import customizer as c

def render_customizer():
    st.header("Insignia A · UDD IPC Customizer")
    st.caption("2017 · 4,2 Zoll · 2.0 CDTI 170 PS")
    st.warning("Entwicklungsstand: echte Identifikationsauslese über Linux SocketCAN, aber keine verifizierte UDD-Codierung. Keine Änderungen am Fahrzeug.")
    st.markdown("**1. Kombiinstrument identifizieren**")
    mode=st.radio("Quelle",["UDS-Antworten importieren","Linux SocketCAN (live)","Identifikationsbericht laden"],key="udd_source")
    if mode=="UDS-Antworten importieren":
        text=st.text_area("Eine vollständige 62-DID-Antwort je Zeile (keine FIN/Seriennummer)",key="udd_payloads")
        if st.button("Identifikation auswerten",key="udd_import"):
            st.session_state["udd_snapshot"]=c.import_payloads(text)
    elif mode=="Linux SocketCAN (live)":
        st.info("Nur mit einem bereits eingerichteten, kompatiblen Linux-CAN-Interface. USB-/Bluetooth-ELM327 ohne SocketCAN wird hier nicht unterstützt. Keine automatische Bus- oder Adressensuche.")
        iface=st.text_input("Interface",value="can0",key="udd_iface")
        tx=st.text_input("Dokumentierte physische IPC-Request-ID (Hex)",key="udd_tx")
        rx=st.text_input("Dokumentierte IPC-Response-ID (Hex)",key="udd_rx")
        ready=st.checkbox("Fahrzeug steht sicher, Motor aus, Zündung an; Interface, Bus und Adressen wurden für dieses IPC bestätigt.",key="udd_ready")
        if st.button("IPC-Identifikation lesen",disabled=not (ready and rx and tx),key="udd_live"):
            with st.spinner("Identifikation wird gelesen …"):
                with c.open_transport(iface,rx,tx) as s:
                    result=c.acquire(s)
                st.session_state["udd_snapshot"]=c.snapshot(result,"live SocketCAN "+iface)
    else:
        f=st.file_uploader("Identifikationsbericht (JSON)",type=["json"],key="udd_file")
        if f and st.button("Integrität prüfen und laden",key="udd_load"):
            if f.size>1024*1024:
                raise ValueError("JSON file too large")
            data=json.loads(f.getvalue())
            c.verify_snapshot(data)
            st.session_state["udd_snapshot"]=data
    data=st.session_state.get("udd_snapshot")
    if not data:
        st.info("Zuerst einen Identifikationsbericht erstellen. Ohne Hardware- und Softwarestand ist kein belastbares Profil möglich.")
        return
    c.verify_snapshot(data)
    st.json(c.inventory(data))
    with st.expander("Antworten und Fehlerdetails"):
        st.json(data["records"])
    st.caption("Dieser Bericht ist ein Integritäts-gesicherter Identifikationsabzug, kein vollständiges Konfigurationsbackup. SHA-256 beweist keine Authentizität.")
    st.download_button("IPC-Identifikationsbericht speichern",json.dumps(data,ensure_ascii=False,indent=2),"ipc_identification.json","application/json",key="udd_save")
    if st.button("Identifikationsbericht aus Sitzung entfernen",key="udd_clear"):
        del st.session_state["udd_snapshot"]
        st.rerun()
    st.markdown("**2. Gewünschte Anzeigen zusammenstellen**")
    st.caption("Wunschliste; Unterstützung durch das konkrete UDD ist noch nicht bestätigt.")
    requested={}
    for feature,label in c.FEATURES.items():
        state=st.selectbox(label,["Unverändert","Aktivieren","Deaktivieren"],key="udd_feature_"+feature)
        if state!="Unverändert":
            requested[feature]=state=="Aktivieren"
    plan=c.prepare(data,requested)
    st.markdown("**3. Kompatibilitätsprüfung**")
    if plan["identity_complete"]:
        st.success("Eindeutige Software-Nummer, Software-Version und Hardware-Nummer liegen vor.")
    else:
        st.warning("Identifikation unvollständig oder widersprüchlich.")
    for reason in plan["blocking_reasons"]:
        st.write("• "+reason)
    st.error("Schreiben gesperrt: Das firmware-spezifische UDD-Profil und ein geprüfter Wiederherstellungsweg fehlen.")
    st.download_button("Änderungswünsche als JSON speichern",json.dumps(plan,ensure_ascii=False,indent=2),"ipc_customization_request.json","application/json",key="udd_plan")
