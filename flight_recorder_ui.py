"""Bilingual offline flight recorder workspace."""
import hashlib
import json
import pandas as pd
import plotly.express as px
import streamlit as st
from opel_decode import flight_recorder as f, canlog, cluster
from opel_decode.ui_language import t, option_formatter

def read(file,limit):
    if file.size>limit:
        raise ValueError(t("Datei zu groß"))
    return file.getvalue()

def decode_log(raw):
    frames,errors,total=canlog.parse(raw.decode("utf-8-sig"))
    if total:
        raise ValueError(t("Parser- oder DBC-Fehler: Auswertung gesperrt."))
    return frames

def export(data,name):
    st.download_button(t("JSON-Bericht speichern"),json.dumps(data,ensure_ascii=False,indent=2,allow_nan=False),
                       name+".json","application/json",key=name)

def render_flight_recorder(root):
    st.header("CAN Flight Recorder")
    st.caption(t("Offline-Aufzeichnungsanalyse: CAN-Timing, Sitzungsvergleich und Messwert-Ereignisse. Keine Live-Aufnahme oder Fahrzeugsteuerung."))
    demo=st.checkbox(t("Synthetische Tacho-Demo"),value=True,key="flight_demo")
    a,b=st.columns(2)
    fa=a.file_uploader(t("Aufzeichnung A"),type=["log","txt"],key="flight_a")
    fb=b.file_uploader(t("Aufzeichnung B (optional)"),type=["log","txt"],key="flight_b")
    dbc=st.file_uploader(t("Passende DBC"),type=["dbc"],key="flight_dbc")
    if not fa and not demo:
        st.info(t("Eine CAN-Aufzeichnung laden."))
        return
    raw=read(fa,canlog.MAX_LOG) if fa else (root/"examples"/"cluster_demo.log").read_bytes()
    if not fa:
        st.warning(t("Synthetische Demo – keine tatsächliche Opel-CAN-Belegung."))
    frames=decode_log(raw)
    stats=f.timing(frames)
    report={"schema":"can-flight-recorder-v1","a_sha256":hashlib.sha256(raw).hexdigest(),
            "a_source":"user" if fa else "synthetic","timing_a":stats,"write_enabled":False}
    tabs=st.tabs([t("CAN-Zeitprofil"),t("Sitzungsvergleich"),t("Signal & Ereignisse")])
    with tabs[0]:
        a,b,c=st.columns(3)
        a.metric("Frames",len(frames))
        b.metric("CAN IDs",len(stats))
        c.metric(t("Zeitprofile gültig"),sum(x["timing_valid"] for x in stats))
        df=pd.DataFrame(stats)
        valid=df[df["rate_hz"].notna()].sort_values("rate_hz",ascending=False).head(30)
        if not valid.empty:
            st.plotly_chart(px.bar(valid,x="channel",y="rate_hz",title=t("Nachrichtenfrequenz (Hz)")),key="flight_rates")
        st.dataframe(df,use_container_width=True,hide_index=True)
        st.caption(t("Lange Abstände: über dem Dreifachen des Medianintervalls. Kein Nachweis eines Busfehlers oder verlorener Nachrichten."))
    with tabs[1]:
        if fb:
            rb=read(fb,canlog.MAX_LOG)
            other=f.timing(decode_log(rb))
            comparison=f.compare_sessions(stats,other)
            report.update({"b_sha256":hashlib.sha256(rb).hexdigest(),"timing_b":other,"comparison":comparison})
            st.dataframe(pd.DataFrame(comparison),use_container_width=True,hide_index=True)
            st.caption(t("Vergleicht identische Interface-/CAN-ID-Bezeichner. Unterschiedliche Aufnahmedauer oder Betriebsbedingungen können Unterschiede erklären."))
        else:
            st.info(t("Für den Sitzungsvergleich eine zweite Aufzeichnung laden."))
    with tabs[2]:
        if dbc or not fa:
            dbraw=read(dbc,2*1024*1024) if dbc else (root/"examples"/"cluster_demo.dbc").read_bytes()
            decoded=canlog.decode(frames,canlog.load_dbc(dbraw.decode("utf-8-sig")))
            if decoded["error_count"]:
                st.error(t("Parser- oder DBC-Fehler: Auswertung gesperrt."))
            elif decoded["signals"]:
                keys=sorted(cluster.channels(decoded["signals"]))
                key=st.selectbox(t("Messsignal"),keys,format_func=lambda x:" / ".join(x),key="flight_signal")
                samples=f.signal_series(decoded["signals"],key)
                summary=f.signal_summary(samples)
                a,b,c=st.columns(3)
                a.metric("Minimum",f'{summary["min"]:g} {summary["unit"] or ""}')
                b.metric("Maximum",f'{summary["max"]:g} {summary["unit"] or ""}')
                c.metric(t("Mittelwert"),f'{summary["mean"]:g} {summary["unit"] or ""}')
                threshold=st.number_input(t("Eigener Grenzwert"),value=float(summary["mean"]),key="flight_threshold")
                fmt=option_formatter()
                direction=st.radio(t("Ereignisbedingung"),["above","below"],format_func=lambda x:fmt("Ab Grenzwert" if x=="above" else "Bis Grenzwert"),key="flight_direction")
                gap=st.number_input(t("Maximaler Signalabstand (s)"),min_value=0.1,max_value=60.0,value=1.0,step=0.1,key="flight_gap")
                events=f.threshold_events(samples,threshold,direction,gap)
                # Plot points only. Connecting across gaps could suggest missing measurements.
                data=pd.DataFrame(samples)
                fig=px.scatter(data,x="seconds",y="value",hover_data=["line","timestamp"],title=" / ".join(key))
                fig.add_hline(y=threshold,line_dash="dash")
                if events["events"]:
                    for item in events["events"][:100]:
                        if item["event"] in ("enter","exit","gap","observed_active"):
                            fig.add_vline(x=item["seconds"],line_width=1,line_dash="dot")
                st.plotly_chart(fig,key="flight_timeline")
                st.metric(t("Ereignisse"),events["event_count"])
                if events["events"]:
                    st.dataframe(pd.DataFrame(events["events"]),hide_index=True)
                if events["truncated"]:
                    st.warning(t("Ereignisliste auf 500 Einträge begrenzt."))
                st.caption(t("Grenzwerte sind selbst gewählt, keine Opel-Sollwerte. Keine Interpolation oder automatische Fehlerdiagnose."))
                st.download_button(t("Messwerte als CSV"),data.to_csv(index=False).encode(),"flight_signal.csv","text/csv",key="flight_csv")
                report.update({"dbc_sha256":hashlib.sha256(dbraw).hexdigest(),"signal":list(key),"signal_summary":summary,"event_analysis":events})
            else:
                st.info(t("Keine passenden DBC-Signale."))
        else:
            st.info(t("Für physikalische Messwerte eine passende DBC laden."))
    export(report,"can_flight_recorder")
