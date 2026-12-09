"""Local workshop for BLE recording and comparison of UDD identities."""
import asyncio
import json
import pandas as pd
import plotly.express as px
import streamlit as st
from opel_decode.ui_language import t
from opel_decode import vgate_ble, workshop, customizer

def export(data,filename):
    st.download_button(t("JSON-Bericht speichern"),json.dumps(data,ensure_ascii=False,indent=2),
                       filename,"application/json",key=filename)

def read_report(file):
    if file.size>1024*1024:
        raise ValueError("Report exceeds 1 MiB")
    data=json.loads(file.getvalue())
    customizer.verify_snapshot(data)
    return data

def render_workshop():
    st.header("Vgate BLE Workshop Pro")
    st.caption(t("Insignia A · B20DTH-Zielprofil (Motorcode nicht verifiziert) · UDD 4,2 Zoll"))
    mode=st.radio(t("Werkstattmodus"),["Motor-Messwerte","IPC-Identitätsvergleich"],format_func=t,horizontal=True,key="workshop_mode")
    if mode=="Motor-Messwerte":
        st.info(t("Standardisierte Motor-OBD-Diagnose, keine Tacho-Programmierung. Messung nur am sicher abgestellten Fahrzeug. Keine IPC-Erreichbarkeit aus Motorantworten ableiten."))
        if st.button(t("BLE-Adapter suchen"),key="workshop_scan"):
            with st.spinner(t("Suche …")):
                st.session_state["workshop_devices"]=asyncio.run(vgate_ble.scan())
        devices=st.session_state.get("workshop_devices",[])
        if devices:
            dev=st.selectbox("Adapter",devices,format_func=lambda x:f'{x["name"]} · {x["rssi"]} dBm',key="workshop_device")
            selected=st.multiselect(t("Messwerte (max. 5)"),list(workshop.PIDS),
                    default=[0x05,0x0C,0x42,0x5C],format_func=lambda p:f'{p:02X} · {t(workshop.PIDS[p][0])}',max_selections=5)
            samples=st.slider(t("Messrunden"),1,20,5)
            ready=st.checkbox(t("Fahrzeug steht sicher, Zündung an; Standard-Motor-OBD über 11-Bit-CAN, 500 kbit/s ist bestätigt."),key="workshop_ready")
            if st.button(t("Messwerte aufzeichnen"),disabled=not (ready and selected),key="workshop_record"):
                st.session_state.pop("workshop_report",None)
                with st.spinner(t("Aufzeichnung läuft, danach wird Bluetooth getrennt …")):
                    st.session_state["workshop_report"]=asyncio.run(vgate_ble.run(dev["address"],recording=(selected,samples)))
        else:
            st.caption(t("Adapter einstecken, Bluetooth einschalten, andere OBD-Apps schließen und suchen."))
        data=st.session_state.get("workshop_report")
        if data:
            r=data["recording"]
            st.caption(f'Adapter: {data["version"]} · GATT: {data["profile"]}')
            a,b,c=st.columns(3)
            a.metric(t("Messwerte"),len(r["samples"]))
            b.metric(t("Messrunden"),r["completed_rounds"])
            c.metric(t("Aufnahmedauer"),f'{r["duration_s"]} s')
            st.write(t("Gemeldete PID-Unterstützung: ")+", ".join(r["supported"]))
            if r["samples"]:
                df=pd.DataFrame(r["samples"])
                for pid,g in df.groupby("pid",sort=False):
                    st.plotly_chart(px.line(g,x="seconds",y="value",markers=True,
                            title=f'{t(g["name"].iloc[0])} ({g["unit"].iloc[0]})'),use_container_width=True,key="workshop_plot_"+pid)
                st.dataframe(df,use_container_width=True,hide_index=True)
                st.download_button(t("Messwerte als CSV"),df.to_csv(index=False).encode(),"obd_recording.csv","text/csv")
            for issue in r["issues"]:
                st.warning(issue)
            st.subheader(t("Zusatzanzeigen: Motor-Signale als Indizien"))
            st.caption(t("Auch ein vorhandener Messwert beweist nicht, dass die entsprechende UDD-Seite freischaltbar ist."))
            st.dataframe(pd.DataFrame(r["feature_evidence"]),use_container_width=True,hide_index=True)
            export(data,"obd_workshop_report.json")
    else:
        st.info(t("Vergleicht zwei gespeicherte IPC-Identifikationsberichte. Auch identische Software-/Hardware-Kennungen beweisen keine identische Konfiguration."))
        a=st.file_uploader(t("IPC-Identifikationsbericht A"),type=["json"],key="workshop_a")
        b=st.file_uploader(t("IPC-Identifikationsbericht B"),type=["json"],key="workshop_b")
        if a and b:
            r=workshop.compare_identity(read_report(a),read_report(b))
            if r["key_identity_equal"]:
                st.success(t("Hardware-/Software-Kernkennungen stimmen überein."))
            else:
                st.warning(t("Kennungen fehlen, widersprechen sich oder unterscheiden sich."))
            st.dataframe(pd.DataFrame(r["records"]),use_container_width=True,hide_index=True)
            st.error(t("Schreibfreigabe bleibt gesperrt: Identifikation ist keine Tacho-Konfiguration."))
            export(r,"ipc_identity_comparison.json")
