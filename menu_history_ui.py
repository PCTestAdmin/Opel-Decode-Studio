"""Before/after record UI, with explicit provenance and manual reversal notes."""
import json
import pandas as pd
import streamlit as st
from opel_decode.ui_language import t
from opel_decode import menu_history as h, menu_studio as m, customizer

LABELS={"enabled":"Aktiv","disabled":"Aus","unknown":"Unbekannt","conflict":"Widerspruch"}
DEFAULT=["performance","opc_gauges","boost","battery_voltage","eco","eco_consumers"]

def download(obj,name,label):
    st.download_button(t(label),json.dumps(obj,ensure_ascii=False,indent=2),name,"application/json",key="history_dl_"+name)

def record(stage):
    storage="history_snapshot_"+stage
    title="Original / Vorher" if stage=="before" else "Kontrolle / Nachher"
    st.subheader(t(title))
    current=st.session_state.get(storage)
    if current:
        p=h.verify(current)
        st.caption(f'{p["captured_utc"]} · {p["source"]} · {len(p["records"])} {t("Einträge")}')
        st.code(current["sha256"],language=None)
        st.dataframe(pd.DataFrame([{t("Menü"):t(m.CATALOG[k][0]),**r} for k,r in p["records"].items()]),hide_index=True)
        download(current,f"udd_{stage}.json","Snapshot als Datei sichern")
        if st.button(t("Aus der Sitzung entfernen (Datei bleibt erhalten)"),key="history_remove_"+stage):
            st.session_state.pop(storage,None)
            st.rerun()
        return current
    f=st.file_uploader(t("Gespeicherten Snapshot laden"),type=["json"],key="history_load_"+stage)
    if f and st.button(t("Snapshot prüfen und übernehmen"),key="history_import_"+stage):
        if f.size>h.LIMIT:
            raise ValueError("Snapshot zu groß")
        st.session_state[storage]=h.loads(f.getvalue())
        st.rerun()
    st.caption(t("Oder Originalzustand aus einer autorisierten Auslesung bzw. vom realen Display dokumentieren. Keine Schätzwerte eintragen."))
    alias=st.text_input(t("Privates Fahrzeugkürzel (keine FIN)"),key="history_alias_"+stage)
    source=st.radio(t("Herkunft der Werte"),["manual_observation","documented_readback"],
                    format_func=lambda x:t("Manuell am Tacho beobachtet") if x=="manual_observation" else t("Aus autorisiertem Diagnoseexport übertragen"),key="history_source_"+stage)
    ident=st.file_uploader(t("IPC-Identifikation (optional)"),type=["json"],key="history_ident_"+stage)
    identity=None
    if ident:
        if ident.size>h.LIMIT:
            raise ValueError("Identifikationsbericht zu groß")
        identity=json.loads(ident.getvalue())
        customizer.verify_snapshot(identity)
    features=st.multiselect(t("Zu dokumentierende Menüs"),list(m.CATALOG),default=DEFAULT,
                            format_func=lambda k:t(m.CATALOG[k][0]),key="history_features_"+stage)
    values={}
    for key in features:
        with st.expander(t(m.CATALOG[key][0]),expanded=True):
            state=st.selectbox(t("Beobachteter Zustand"),list(m.STATES),index=2,
                               format_func=lambda v:t(LABELS[v]),key=f"history_{stage}_{key}_state")
            parameter=st.text_input(t("Exakter dokumentierter Menüparameter (optional)"),key=f"history_{stage}_{key}_param")
            raw=st.text_input(t("Originaler Rohwert als Text (optional; z. B. 0x00, ohne Umrechnung)"),key=f"history_{stage}_{key}_raw")
            values[key]={"state":state,"parameter":parameter or None,"raw_value":raw or None}
    ready=st.checkbox(t("Die Angaben stammen aus der genannten Quelle, nicht aus der Wunschkonfiguration."),key="history_ready_"+stage)
    if st.button(t("Snapshot festhalten"),disabled=not (alias.strip() and features and ready),key="history_capture_"+stage):
        st.session_state[storage]=h.snapshot(values,alias,source,identity)
        st.rerun()
    return None

def render_menu_history():
    st.header(t("IPC Vorher / Nachher & Undo"))
    st.warning(t("Dokumentiert tatsächliche Beobachtungen und dokumentierte Rohwerte. Keine automatische ECU-Auslesung, Codierung oder Wiederherstellung."))
    st.caption(t("Speichere die Vorher-Datei vor jeder externen Codierung. Sie bleibt unverändert, auch wenn du später Sollwerte auswählst. Die Sitzungsdaten allein sind nicht dauerhaft."))
    before_tab,after_tab,diff_tab=st.tabs([t(x) for x in ["1 · Vorher sichern","2 · Nachher sichern","3 · Vergleich & Undo"]])
    with before_tab:
        before=record("before")
    with after_tab:
        after=record("after")
    with diff_tab:
        st.subheader(t("Sollwerte (optional)"))
        requested={}
        for feature in DEFAULT:
            value=st.selectbox(t(m.CATALOG[feature][0]),["Unverändert","Aktivieren","Deaktivieren"],format_func=t,key="history_desired_"+feature)
            if value!="Unverändert":
                requested[feature]=value=="Aktivieren"
        with st.expander(t("Weitere Sollwerte")):
            for feature in m.CATALOG:
                if feature in DEFAULT:
                    continue
                value=st.selectbox(t(m.CATALOG[feature][0]),["Unverändert","Aktivieren","Deaktivieren"],format_func=t,key="history_desired_"+feature)
                if value!="Unverändert":
                    requested[feature]=value=="Aktivieren"
        if not before or not after:
            st.info(t("Beide Snapshots erfassen oder aus Dateien laden."))
            return
        r=h.compare(before,after,requested)
        relevant=[x for x in r["rows"] if x["feature"] in before["records"] or x["feature"] in after["records"] or x["feature"] in requested]
        a,b,c=st.columns(3)
        a.metric(t("Geänderte Einträge"),sum(x["change"]=="changed" for x in relevant))
        b.metric(t("Nicht wie gewünscht"),sum(x["outcome"]=="not_as_requested" for x in relevant))
        c.metric(t("Nicht angeforderte Änderungen"),sum(x["unrequested_change"] for x in relevant))
        if r["identity_conflict"]:
            st.error(t("Hardware-/Software-Kennungen widersprechen sich. Rückgängig-Plan blockiert."))
        elif not r["identity_match"]:
            st.warning(t("Steuergeräteidentität nicht vollständig bestätigt. Alle Einträge sind nur manuelle Prüfhilfe."))
        else:
            st.caption(t("Hardware-/Software-Kernkennungen stimmen überein; das beweist nicht dieselbe Konfiguration."))
        st.dataframe(pd.DataFrame(relevant),hide_index=True,use_container_width=True)
        st.subheader(t("Rückgängig-Plan (manuell)"))
        if r["reversal_work_order"]:
            st.dataframe(pd.DataFrame(r["reversal_work_order"]),hide_index=True)
        else:
            st.info(t("Keine belastbar dokumentierten Änderungen für einen Rückgängig-Plan."))
        st.caption(t("Unbekannte Originalzustände werden nicht geraten. Rohwerte werden nur bei identischem dokumentiertem Parameternamen als Rückgängig-Hinweis übernommen. Keine direkt nutzbare Codierdatei."))
        download({"before":before,"after":after,"comparison":r},"udd_change_journal.json","Komplettes Änderungsprotokoll mit Originalen")
        download(r,"udd_undo_work_order.json","Vergleich und manuellen Rückgängig-Plan sichern")
