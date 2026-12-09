"""UDD customization workflow: real read-only acquisition and request export."""
import json
import asyncio
import streamlit as st
from opel_decode.ui_language import t
from opel_decode import customizer as c, vgate_ble

def render_customizer():
    st.header("Insignia A · UDD IPC Customizer")
    st.caption(t("2017 · 4,2 Zoll · 2.0 CDTI 170 PS"))
    st.warning(t("Entwicklungsstand: Identifikationsauslese über Vgate BLE oder Linux SocketCAN, aber keine verifizierte UDD-Codierung. Keine Änderungen am Fahrzeug."))
    st.markdown(t("**1. Kombiinstrument identifizieren**"))
    mode=st.radio(t("Quelle"),["Vgate iCar Pro BLE 4.0","UDS-Antworten importieren","Linux SocketCAN (live)","Identifikationsbericht laden"],format_func=t,key="udd_source")
    if mode=="Vgate iCar Pro BLE 4.0":
        st.info(t("Bluetooth am lokalen Rechner aktivieren, Adapter einstecken und andere OBD-Apps schließen. BLE-Scan und Adaptertest benötigen keine IPC-Adresse."))
        if st.button(t("BLE-Adapter suchen"),key="vgate_scan"):
            with st.spinner(t("Suche nach BLE-Adaptern …")):
                st.session_state["vgate_devices"]=asyncio.run(vgate_ble.scan())
                st.session_state.pop("vgate_info",None)
        devices=st.session_state.get("vgate_devices",[])
        if devices:
            dev=st.selectbox("Adapter",devices,format_func=lambda x:f'{x["name"]} · {x["address"]} · {x["rssi"]} dBm',key="vgate_device")
            if st.button(t("Adapterverbindung testen"),key="vgate_probe"):
                with st.spinner(t("BLE-Verbindung und ELM-Kommunikation testen …")):
                    st.session_state["vgate_info"]={"address":dev["address"],"report":asyncio.run(vgate_ble.run(dev["address"]))}
            info=st.session_state.get("vgate_info")
            if info and info["address"]==dev["address"]:
                st.success(t("ELM-kompatible Antwort empfangen"))
                st.json(info["report"])
            st.caption(t("IPC-Readout unterstützt ausschließlich dokumentiertes klassisches 11-Bit-CAN mit 250/500 kbit/s auf den Standard-CAN-Pins. Andere Netze werden nicht automatisch erreicht."))
            tx=st.text_input(t("Dokumentierte physische IPC-Request-ID (3 Hexstellen)"),key="vgate_tx")
            rx=st.text_input(t("Dokumentierte IPC-Response-ID (3 Hexstellen)"),key="vgate_rx")
            rate=st.selectbox(t("Bestätigte CAN-Bitrate"),[None,500,250],format_func=lambda x:t("Nicht bestätigt") if x is None else f"{x} kbit/s",key="vgate_rate")
            ready=st.checkbox(t("Fahrzeug steht sicher, Motor aus, Zündung an; Bus, Rate und IDs sind für dieses IPC bestätigt."),key="vgate_ready")
            if st.button(t("IPC-Identifikation über BLE lesen"),disabled=not (ready and rx and tx and rate and info and info["address"]==dev["address"]),key="vgate_read"):
                with st.spinner(t("IPC-Identifikation lesen …")):
                    report=asyncio.run(vgate_ble.run(dev["address"],(rx,tx,rate)))
                    st.session_state["udd_snapshot"]=c.snapshot(report["records"],"Vgate BLE identification")
        else:
            st.caption(t("Noch kein passender Adapter gefunden. Adapter aufwecken und erneut suchen."))
    elif mode=="UDS-Antworten importieren":
        text=st.text_area(t("Eine vollständige 62-DID-Antwort je Zeile (keine FIN/Seriennummer)"),key="udd_payloads")
        if st.button(t("Identifikation auswerten"),key="udd_import"):
            st.session_state["udd_snapshot"]=c.import_payloads(text)
    elif mode=="Linux SocketCAN (live)":
        st.info(t("Nur mit einem bereits eingerichteten, kompatiblen Linux-CAN-Interface. Für den Vgate iCar Pro BLE den separaten BLE-Modus wählen. Keine automatische Bus- oder Adressensuche."))
        iface=st.text_input("Interface",value="can0",key="udd_iface")
        tx=st.text_input(t("Dokumentierte physische IPC-Request-ID (Hex)"),key="udd_tx")
        rx=st.text_input(t("Dokumentierte IPC-Response-ID (Hex)"),key="udd_rx")
        ready=st.checkbox(t("Fahrzeug steht sicher, Motor aus, Zündung an; Interface, Bus und Adressen wurden für dieses IPC bestätigt."),key="udd_ready")
        if st.button(t("IPC-Identifikation lesen"),disabled=not (ready and rx and tx),key="udd_live"):
            with st.spinner(t("Identifikation wird gelesen …")):
                with c.open_transport(iface,rx,tx) as s:
                    result=c.acquire(s)
                st.session_state["udd_snapshot"]=c.snapshot(result,"live SocketCAN "+iface)
    else:
        f=st.file_uploader(t("Identifikationsbericht (JSON)"),type=["json"],key="udd_file")
        if f and st.button(t("Integrität prüfen und laden"),key="udd_load"):
            if f.size>1024*1024:
                raise ValueError("JSON file too large")
            data=json.loads(f.getvalue())
            c.verify_snapshot(data)
            st.session_state["udd_snapshot"]=data
    data=st.session_state.get("udd_snapshot")
    if not data:
        st.info(t("Zuerst einen Identifikationsbericht erstellen. Ohne Hardware- und Softwarestand ist kein belastbares Profil möglich."))
        return
    c.verify_snapshot(data)
    st.json(c.inventory(data))
    with st.expander(t("Antworten und Fehlerdetails")):
        st.json(data["records"])
    st.caption(t("Dieser Bericht ist ein Integritäts-gesicherter Identifikationsabzug, kein vollständiges Konfigurationsbackup. SHA-256 beweist keine Authentizität."))
    st.download_button(t("IPC-Identifikationsbericht speichern"),json.dumps(data,ensure_ascii=False,indent=2),"ipc_identification.json","application/json",key="udd_save")
    if st.button(t("Identifikationsbericht aus Sitzung entfernen"),key="udd_clear"):
        del st.session_state["udd_snapshot"]
        st.rerun()
    st.markdown(t("**2. Gewünschte Anzeigen zusammenstellen**"))
    st.caption(t("Wunschliste; Unterstützung durch das konkrete UDD ist noch nicht bestätigt."))
    requested={}
    for feature,label in c.FEATURES.items():
        state=st.selectbox(t(label),["Unverändert","Aktivieren","Deaktivieren"],format_func=t,key="udd_feature_"+feature)
        if state!="Unverändert":
            requested[feature]=state=="Aktivieren"
    plan=c.prepare(data,requested)
    st.markdown(t("**3. Kompatibilitätsprüfung**"))
    if plan["identity_complete"]:
        st.success(t("Eindeutige Software-Nummer, Software-Version und Hardware-Nummer liegen vor."))
    else:
        st.warning(t("Identifikation unvollständig oder widersprüchlich."))
    for reason in plan["blocking_reasons"]:
        st.write("• "+t(reason))
    st.error(t("Schreiben gesperrt: Das firmware-spezifische UDD-Profil und ein geprüfter Wiederherstellungsweg fehlen."))
    st.download_button(t("Änderungswünsche als JSON speichern"),json.dumps(plan,ensure_ascii=False,indent=2),"ipc_customization_request.json","application/json",key="udd_plan")
