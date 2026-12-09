"""Instrument cluster workbench for offline CAN playback and identification."""
import json
import pandas as pd
import plotly.graph_objects as go
import plotly.express as px
import streamlit as st
from opel_decode.ui_language import t
from opel_decode import cluster, canlog, binary

def read(f, limit, text=False):
    if f.size > limit:
        raise ValueError("File exceeds size limit")
    data = f.getvalue()
    return data.decode("utf-8-sig") if text else data

def export(data, name):
    st.download_button(t("JSON-Bericht"), json.dumps(data, ensure_ascii=False, indent=2, allow_nan=False),
                       name+".json", "application/json", key=name)

def gauge(name, sample):
    if sample is None:
        st.metric(t(name), "–")
        return
    value, unit = sample["value"], sample["unit"] or ""
    bounds = {"Geschwindigkeit": (0, 260, {"km/h"}), "Drehzahl": (0, 8000, {"rpm", "1/min"}),
              "Tank": (0, 100, {"%"}), "Kühlmittel": (-40, 150, {"°C", "degC"})}
    lo, hi, units = bounds[name]
    if unit not in units or not lo <= value <= hi:
        st.metric(t(name), f"{value:g} {unit}")
    else:
        fig = go.Figure(go.Indicator(mode="gauge+number", value=value, number={"suffix":" "+unit},
                         title={"text": t(name)}, gauge={"axis":{"range":[lo,hi]},
                         "bar":{"color":"#FFDF29"}}))
        fig.update_layout(height=220, margin={"l":24,"r":24,"t":35,"b":15})
        st.plotly_chart(fig,use_container_width=True,key="cluster_gauge_"+name)
    st.caption(t("Quelle: Zeile")+" "+str(sample["source_line"])+" · "+sample["signal"])

def render_cluster(root):
    st.header("Instrument Cluster Lab")
    st.caption(t("IPC / Kombiinstrument · aufgezeichnete Signale · Diagnose-Identifikation · Dump-Fingerprints"))
    mode = st.radio(t("Analyse"), ["Virtueller Tacho", "IPC Identifikation", "Tacho-Dump"],format_func=t, horizontal=True,key="cluster_mode")
    if mode == "Virtueller Tacho":
        demo = st.checkbox(t("Synthetische Tacho-Demo"), value=True)
        a,b = st.columns(2)
        log = a.file_uploader(t("CAN-Aufzeichnung"), type=["log","txt"], key="cluster_log")
        dbc = b.file_uploader(t("Passende DBC"), type=["dbc"], key="cluster_dbc")
        if not (log and dbc) and not (demo and not log and not dbc):
            st.info(t("Für echte Daten sind eine CAN-Aufzeichnung und eine passende DBC erforderlich."))
            return
        if log and dbc:
            text = read(log, canlog.MAX_LOG, True)
            dbtext = read(dbc, 2*1024*1024, True)
        else:
            st.warning(t("Synthetische Demo – keine tatsächliche Opel-CAN-Belegung."))
            text = (root/"examples"/"cluster_demo.log").read_text()
            dbtext = (root/"examples"/"cluster_demo.dbc").read_text()
        frames, errors, count = canlog.parse(text)
        result = canlog.decode(frames, canlog.load_dbc(dbtext))
        rows = result["signals"]
        groups = cluster.channels(rows)
        if not groups:
            st.warning(t("Keine passenden DBC-Signale."))
            return
        choices = [None] + list(groups)
        labels = {"Geschwindigkeit":"VehicleSpeed","Drehzahl":"EngineRPM","Kühlmittel":"Coolant",
                  "Tank":"Fuel","Blinker links":"LeftIndicator","Blinker rechts":"RightIndicator",
                  "Fernlicht":"HighBeam","Motorkontrollleuchte":"MIL"}
        mapping = {}
        with st.expander(t("Signalzuordnung"), expanded=bool(log)):
            st.caption(t("Ordne die tatsächlich dokumentierten Signale manuell zu. Lampen: nur 0/1, 1 = aktiv."))
            for label, default in labels.items():
                idx = next((i for i,k in enumerate(choices) if k and k[2]==default),0)
                picked = st.selectbox(t(label), choices, index=idx,
                                      format_func=lambda k: t("Nicht zugeordnet") if k is None else " / ".join(k),
                                      key="ipc_map_"+label)
                if picked is not None:
                    mapping[label] = picked
        end = max(r["line"] for r in rows)
        pos = st.slider(t("Wiedergabeposition (Log-Zeile)"),1,end,1,key="ipc_position") if end>1 else 1
        snapshot = cluster.replay(rows,mapping,pos)
        st.caption(t("Letzter bekannter Messwert bis zur gewählten Zeile; keine Live-Daten oder Interpolation."))
        cols = st.columns(4)
        for col,name in zip(cols,list(labels)[:4]):
            with col:
                gauge(name,snapshot.get(name))
        cols = st.columns(4)
        for col,name in zip(cols,list(labels)[4:]):
            sample = snapshot.get(name)
            state = "Unbekannt" if sample is None or sample["value"] not in (0,1) else "AKTIV" if sample["value"]==1 else "Aus"
            col.metric(t(name),t(state))
        summary = cluster.summarize(rows)
        st.dataframe(pd.DataFrame(summary),hide_index=True,use_container_width=True)
        channel = st.selectbox(t("Signalverlauf"),list(groups),format_func=lambda k:" / ".join(k))
        df=pd.DataFrame(groups[channel])
        x="timestamp" if df.timestamp.notna().all() and df.timestamp.is_monotonic_increasing else "line"
        st.plotly_chart(px.line(df,x=x,y="value",markers=len(df)<100),use_container_width=True,key="ipc_timeline")
        export({"position":pos,"snapshot":snapshot,"summary":summary,
                "parse_error_count":count,"decode_error_count":result["error_count"],
                "source":"user files" if log else "synthetic demo"},"cluster_replay")
        st.download_button(t("Signale als CSV"),pd.DataFrame(rows).to_csv(index=False).encode(),
                           "cluster_signals.csv","text/csv")
        with st.expander(t("Parser- und DBC-Fehler")):
            st.json({"parser":errors,"decoder":result["errors"]})
    elif mode == "IPC Identifikation":
        st.caption(t("Standardisierte UDS-Identifikationsantworten; proprietäre Datenformate werden nicht geraten."))
        payload=st.text_input(t("Vollständige 62-DID-Antwort"),"62 F187 44 45 4D 4F")
        if payload.strip():
            r=cluster.identity(payload)
            st.json(r)
            export(r,"cluster_identity")
        f=st.file_uploader(t("Aufgezeichnete Diagnoseantworten"),type=["log","txt"],key="ipc_diag")
        demo=st.checkbox(t("Synthetische Diagnose-Demo"),value=False)
        if f or demo:
            response=st.text_input(t("Bekannte Antwort-CAN-ID (3 oder 8 Hexstellen)"),"456" if demo and not f else "")
            iface=st.text_input(t("Interface (optional)"),"")
            if response:
                r=cluster.capture_identity(read(f,canlog.MAX_LOG,True) if f else
                        (root/"examples"/"cluster_demo.log").read_text(), response, iface or None)
                st.dataframe(pd.DataFrame(r["records"]),use_container_width=True)
                st.json({"selected_frames":r["selected_frames"],"transport_errors":r["transport_errors"],
                         "parse_error_count":r["parse_error_count"]})
                export(r,"cluster_identity_capture")
    else:
        st.caption(t("Read-only-Fingerprints vorhandener Tacho-/EEPROM-Dumps. Keine proprietäre Layout-Erkennung."))
        a=st.file_uploader(t("Tacho-Dump"),key="ipc_dump_a")
        b=st.file_uploader(t("Vergleichsdump (optional)"),key="ipc_dump_b")
        if a:
            data=read(a,binary.LIMIT)
            report=cluster.dump_report(data)
            c1,c2,c3=st.columns(3)
            c1.metric(t("Dateigröße"),report["size"])
            c2.metric(t("Entropie"),round(report["entropy"],4))
            c3.metric(t("FF-Anteil"),f'{report["ff_percent"]:.2f}%')
            st.code(report["sha256"],language=None)
            st.plotly_chart(px.line(pd.DataFrame(report["blocks"]),x="offset",y="entropy",range_y=[0,8]),use_container_width=True)
            st.dataframe(pd.DataFrame(report["strings"]),use_container_width=True)
            if b:
                diff=binary.compare(data,read(b,binary.LIMIT))
                # Aggregate summary only in cluster workspace.
                report["comparison"]={k:v for k,v in diff.items() if k not in ("regions","truncated")}
                st.metric(t("Abweichende Bytes"),diff["changed_bytes"])
                st.metric(t("Abweichung"),f'{diff["changed_percent"]:.3f}%')
            export(report,"cluster_dump_report")
