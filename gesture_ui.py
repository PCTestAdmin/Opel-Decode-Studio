"""Read-only recorded gesture test; no vehicle menu control."""
import hashlib
import json
import pandas as pd
import streamlit as st
from opel_decode import gesture_lab as g, canlog, cluster
from opel_decode.ui_language import t

LABELS={
    "light_off":"Lichtschalter AUS (1 = AUS)",
    "set_pressed":"Tempomat SET (1 = gedrückt)",
    "res_pressed":"Tempomat RES (1 = gedrückt)",
    "ignition_on":"Zündung (1 = an)",
    "cruise_active":"Tempomat aktiv (1 = aktiv)",
    "parking_brake":"Feststellbremse (1 = angezogen)",
    "speed":"Geschwindigkeit (km/h)",
    "rpm":"Motordrehzahl (rpm)",
}

def render_gesture_lab():
    st.header("IPC Gesture Lab")
    st.warning(t("Nur Auswertung von Aufzeichnungen. Das originale UDD-Menü wird nicht gesteuert. Keine Verbindung zum Fahrzeug."))
    st.caption(t("SET/RES jeweils 2 Sekunden halten; Lichtschalter AUS, Zündung an, Motor aus, Fahrzeug steht, Feststellbremse angezogen, Tempomat inaktiv."))
    st.caption(t("Licht niemals für diese Funktion während der Fahrt ausschalten."))
    a,b=st.columns(2)
    log=a.file_uploader(t("CAN-Aufzeichnung"),type=["log","txt"],key="gesture_log")
    dbc=b.file_uploader(t("Passende DBC"),type=["dbc"],key="gesture_dbc")
    if not (log and dbc):
        st.info(t("Eine zeitgestempelte CAN-Aufzeichnung und eine passende, dokumentierte DBC laden."))
        return
    if log.size>canlog.MAX_LOG or dbc.size>2*1024*1024:
        raise ValueError(t("Datei zu groß"))
    raw_log,raw_dbc=log.getvalue(),dbc.getvalue()
    frames,errors,total=canlog.parse(raw_log.decode("utf-8-sig"))
    result=canlog.decode(frames,canlog.load_dbc(raw_dbc.decode("utf-8-sig")))
    if total or result["error_count"]:
        st.error(t("Parser- oder DBC-Fehler: Auswertung gesperrt."))
        return
    rows=result["signals"]
    choices=[None]+sorted(cluster.channels(rows))
    mapping={}
    for role in g.ROLES:
        selected=st.selectbox(t(LABELS[role]),choices,format_func=lambda x:t("Nicht zugeordnet") if x is None else " / ".join(x),key="gesture_map_"+role)
        if selected is not None:
            mapping[role]=selected
    approved=st.checkbox(t("Die Zuordnung und 0/1-Bedeutungen stammen aus der tatsächlichen Signaldokumentation."),key="gesture_mapping_confirmed")
    if not approved or len(mapping)!=len(g.ROLES):
        st.info(t("Alle acht Signale eindeutig zuordnen und ihre Bedeutung bestätigen."))
        return
    report=g.analyze(rows,mapping)
    report["log_sha256"]=hashlib.sha256(raw_log).hexdigest()
    report["dbc_sha256"]=hashlib.sha256(raw_dbc).hexdigest()
    a,b,c=st.columns(3)
    a.metric(t("Öffnen erkannt"),sum(x["event"]=="open" for x in report["events"]))
    b.metric(t("Schließen erkannt"),sum(x["event"]=="close" for x in report["events"]))
    c.metric(t("Letzter virtueller Menüzustand"),t("Offen") if report["virtual_menu_at_last_sample"]=="open" else t("Geschlossen"))
    st.caption(t("Auswertung endet mit der Aufzeichnung; kein aktueller Fahrzeugzustand."))
    if report["events"]:
        st.dataframe(pd.DataFrame(report["events"]),hide_index=True)
    else:
        st.info(t("Keine gültige Tastenkombination erkannt."))
    st.download_button(t("JSON-Bericht speichern"),json.dumps(report,indent=2),"ipc_gesture_analysis.json","application/json",key="gesture_export")
