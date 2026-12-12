"""Local Streamlit workbench. Run with streamlit run app.py."""
import json
from pathlib import Path
import pandas as pd
import plotly.express as px
import streamlit as st
from opel_decode.ui_language import t
from opel_decode import binary, canlog, diagnostics, cluster
from cluster_ui import render_cluster
from customizer_ui import render_customizer
from workshop_ui import render_workshop
from menu_studio_ui import render_menu_studio
from menu_history_ui import render_menu_history
from audit_vault_ui import render_audit_vault
from evidence_ui import render_evidence_lab
from gesture_ui import render_gesture_lab
from flight_recorder_ui import render_flight_recorder
from button_learner_ui import render_button_learner
from button_replay_ui import render_button_replay
from live_buttons_ui import render_live_buttons
from opel_center_ui import render_opel_center
from personalization_ui import render_personalization
from coding_database_ui import render_coding_database
from shortcut_ui import render_shortcuts
from opel_decode.experience_ui import render as render_experience
from opel_decode.monitor_ui import render as render_monitor

st.set_page_config(page_title="Opel Decode Studio 5.3", page_icon="⚡", layout="wide")
st.title("⚡ Opel Decode Studio 5.3")
st.caption("AUTOMOTIVE DATA WORKBENCH · LOCAL · READ-ONLY")
st.sidebar.selectbox("Sprache / Language",["de","en"],format_func=lambda code:{"de":"Deutsch","en":"English"}[code],key="ui_language")
st.sidebar.header(t("Analyse-Module"))
page=st.sidebar.radio(t("Workspace"),["CAN / DBC Studio","Opel Vehicle Center","Opel Monitor Center","Opel Experience Studio","Opel Personalization Studio","Opel Coding Database","Diagnose / ISO-TP","ECU Binary Lab","Instrument Cluster Lab","Insignia A UDD Customizer","OPC & UDD Menu Studio","IPC Vorher / Nachher & Undo","IPC Safety Vault","IPC Evidence Lab","IPC Gesture Lab","Custom Shortcut Studio","Steering Button Learner","Steering Button Replay","Live Steering & Virtual IPC","CAN Flight Recorder","Vgate BLE Workshop Pro","Über das Tool"],format_func=t,key="workspace_id")
st.sidebar.info(t("Optionaler lesender IPC-Zugriff über Vgate BLE oder Linux SocketCAN; keine ECU-Schreibfunktionen. Nur eigene oder autorisiert bereitgestellte Dateien verarbeiten."))
ROOT=Path(__file__).parent

def export(data,name):
    st.download_button(t("JSON exportieren"),json.dumps(data,ensure_ascii=False,indent=2,allow_nan=False),name+".json","application/json",key=name+"_json")

def table(rows,name):
    if not rows:
        st.info(t("Keine Datensätze.")); return
    df=pd.DataFrame(rows)
    st.dataframe(df.head(5000),use_container_width=True,hide_index=True)
    st.caption(t("{count} Datensätze · Ansicht max. 5.000").format(count=f"{len(df):,}"))
    st.download_button(t("CSV exportieren"),df.to_csv(index=False).encode("utf-8"),name+".csv","text/csv",key=name+"_csv")

def upload(file,limit):
    if file.size>limit:
        raise ValueError(t("Datei größer als {limit} Bytes").format(limit=limit))
    return file.getvalue()

def text_file(file,limit):
    return upload(file,limit).decode("utf-8-sig")

def metrics(items):
    for col,(label,value) in zip(st.columns(len(items)),items):
        col.metric(t(label),value)

def demo_log():
    return (ROOT/"examples"/"demo.log").read_text(encoding="utf-8")

def plot_signals(rows):
    if not rows:
        return
    df=pd.DataFrame(rows)
    df["series"]=df["id"]+" / "+df["signal"]
    series=st.selectbox(t("Messsignal"),sorted(df.series.unique()),key="series_choice")
    d=df[df.series==series].copy()
    x="timestamp" if d.timestamp.notna().all() and d.timestamp.is_monotonic_increasing else "line"
    st.plotly_chart(px.line(d,x=x,y="value",markers=len(d)<100,
                            labels={"value":str(d.unit.iloc[0] or t("Wert"))}),use_container_width=True)
    metrics([("Minimum",f"{d.value.min():.3f}"),("Maximum",f"{d.value.max():.3f}"),
             ("Mittelwert",f"{d.value.mean():.3f}")])

try:
    if page=="CAN / DBC Studio":
        st.header("CAN / DBC Signal Studio")
        st.caption(t("DBC-Definitionen liefern die Signalpositionen, Byte-Reihenfolge, Skalierung und Einheiten. Keine Opel-Signalbelegung wird geraten."))
        demo=st.checkbox(t("Synthetische Demo-Daten verwenden"),value=True)
        a,b=st.columns(2)
        logfile=a.file_uploader("candump-Log",type=["log","txt"])
        dbcfile=b.file_uploader(t("DBC-Datei"),type=["dbc"])
        if logfile or demo:
            log=text_file(logfile,canlog.MAX_LOG) if logfile else demo_log()
            frames,errors,total=canlog.parse(log)
            stat=canlog.statistics(frames)
            metrics([("Frames",stat["frames"]),("CAN-IDs",stat["unique_ids"]),
                     ("Parserfehler",total),("Zeitfenster (s)",round(stat["duration_s"],3) if stat["duration_s"] is not None else "–")])
            if stat["frames_by_id"]:
                d=pd.DataFrame(list(stat["frames_by_id"].items()),columns=["CAN ID","Frames"]).head(30)
                st.plotly_chart(px.bar(d,x="CAN ID",y="Frames",title="Top 30 CAN-IDs"),use_container_width=True)
            with st.expander(t("Frame-Tabelle / Parserfehler")):
                table([{"line":f.line,"timestamp":f.timestamp,"id":canlog.key(f),"data":f.data.hex(" ").upper()} for f in frames],"frames")
                st.json(errors)
            export({**stat,"errors":errors,"error_count":total},"can_statistics")
            if dbcfile or (demo and not logfile):
                dbc=text_file(dbcfile,2*1024*1024) if dbcfile else (ROOT/"examples"/"demo.dbc").read_text()
                db=canlog.load_dbc(dbc)
                result=canlog.decode(frames,db)
                metrics([("DBC-Nachrichten",len(db.messages)),("Dekodierte Frames",result["decoded_frames"]),
                         ("Unbekannte Frames",result["unknown_frames"]),("Dekodierfehler",result["error_count"])])
                plot_signals(result["signals"])
                table(result["signals"],"signals")
                export(result,"dbc_decode")
                with st.expander(t("Dekodierfehler")):
                    st.json(result["errors"])
            else:
                st.info(t("Eigene DBC laden, um physikalische Signale zu dekodieren."))
    elif page=="Diagnose / ISO-TP":
        st.header(t("Diagnose Payload Inspector"))
        payload=st.text_input(t("OBD / UDS Antwort (Hex)"),"41 0C 1A F8")
        if payload.strip():
            r=diagnostics.decode(payload)
            if r["type"]=="signal":
                st.metric(t(r["name"]),f'{r["value"]:.3f} {r["unit"]}')
            st.json(r)
            export(r,"payload")
        st.divider()
        f=st.file_uploader(t("CAN-Diagnoselog"),type=["log","txt"],key="diag_log")
        raw=st.text_area(t("Oder Log einfügen"),demo_log(),height=170)
        result=diagnostics.analyze_log(text_file(f,canlog.MAX_LOG) if f else raw)
        metrics([("Antworten",len(result["responses"])),("Parserfehler",result["parse_error_count"]),
                 ("Transportfehler (Anzeige)",len(result["transport_errors"]))])
        table(result["responses"],"diagnostic_responses")
        with st.expander(t("Transport-/Parserfehler")):
            st.json({"parser":result["parse_errors"],"transport":result["transport_errors"]})
        export(result,"diagnostics")
    elif page=="Opel Coding Database":
        render_coding_database()
    elif page=="Opel Monitor Center":
        render_monitor()
    elif page=="Opel Experience Studio":
        render_experience()
    elif page=="Opel Personalization Studio":
        render_personalization()
    elif page=="Opel Vehicle Center":
        render_opel_center()
    elif page=="Custom Shortcut Studio":
        render_shortcuts()
    elif page=="Live Steering & Virtual IPC":
        render_live_buttons()
    elif page=="Steering Button Replay":
        render_button_replay()
    elif page=="Steering Button Learner":
        render_button_learner()
    elif page=="CAN Flight Recorder":
        render_flight_recorder(ROOT)
    elif page=="IPC Gesture Lab":
        render_gesture_lab()
    elif page=="IPC Evidence Lab":
        render_evidence_lab()
    elif page=="IPC Safety Vault":
        render_audit_vault()
    elif page=="IPC Vorher / Nachher & Undo":
        render_menu_history()
    elif page=="OPC & UDD Menu Studio":
        render_menu_studio()
    elif page=="Vgate BLE Workshop Pro":
        render_workshop()
    elif page=="Insignia A UDD Customizer":
        render_customizer()
    elif page=="Instrument Cluster Lab":
        render_cluster(ROOT)
    elif page=="ECU Binary Lab":
        st.header("ECU Binary Lab")
        a,b=st.columns(2)
        fa=a.file_uploader(t("Originaldatei A (max. 32 MiB)"),key="a")
        fb=b.file_uploader(t("Vergleichsdatei B (optional)"),key="b")
        block=st.select_slider(t("Entropie-Blockgröße"),options=[256,512,1024,4096,16384,65536],value=4096)
        if fa:
            data=upload(fa,binary.LIMIT)
            report=binary.analyze(data,block)
            metrics([("Bytes",len(data)),("Entropie",round(report["entropy"],4)),
                     ("00-Anteil",f'{report["zero_percent"]:.2f}%'),("FF-Anteil",f'{report["ff_percent"]:.2f}%')])
            st.code(report["sha256"],language=None)
            st.caption(t("CRC32 der gesamten Datei: ")+report["crc32"]+t(" (kein ECU-interner Prüfsummenalgorithmus)"))
            st.plotly_chart(px.line(pd.DataFrame(report["blocks"]),x="offset",y="entropy",title=t("Block-Entropie"),range_y=[0,8]),use_container_width=True)
            st.plotly_chart(px.bar(x=list(range(256)),y=report["histogram"],labels={"x":t("Bytewert"),"y":t("Häufigkeit")},title=t("Byte-Histogramm")),use_container_width=True)
            offset_text=st.text_input("Hex-Offset","0")
            try:
                offset=int(offset_text,16)
                st.code(binary.hexdump(data,offset,256),language=None)
            except ValueError as exc:
                st.warning(str(exc))
            with st.expander(t("ASCII-Strings (keine verifizierte ECU-ID)")):
                report["strings"]=binary.strings(data)
                table(report["strings"],"ascii_strings")
            if fb:
                diff=binary.compare(data,upload(fb,binary.LIMIT))
                metrics([("Geänderte Bytes",diff["changed_bytes"]),("Abweichung",f'{diff["changed_percent"]:.3f}%'),("Differenzbereiche",diff["region_count"])])
                st.caption(t("Vergleich gleicher Offsets; keine automatische Ausrichtung bei Verschiebungen."))
                table(diff["regions"],"diff_regions")
                if diff["truncated"]:
                    st.warning(t("Regionenliste gekürzt; Gesamtzahl bleibt vollständig."))
                report["diff"]=diff
            export(report,"binary_analysis")
        else:
            st.info(t("Eine eigene BIN-Datei auswählen. Sie bleibt im Speicher des lokalen Python-Prozesses."))
    else:
        st.header(t("Über Opel Decode Studio"))
        st.markdown(t("**Version 5.3** · Python-Analyse-Engine, CLI und Streamlit-Workbench. Die bisherige HTML-Version bleibt separat verfügbar."))
        st.warning(t("Keine Herstellerdatenbank, keine ECU-Kennfeldidentifikation, keine Flash-/Codierfunktionen. Die Demo ist synthetisch und stellt keine tatsächliche Opel-CAN-Belegung dar."))
except Exception as exc:
    st.error(str(exc))
