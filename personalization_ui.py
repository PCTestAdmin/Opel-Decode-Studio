"""Basic and expert Opel configuration planning, entirely offline."""
import json
import pandas as pd
import streamlit as st
from opel_decode import personalization as p, multibrand as v
from opel_decode.ui_language import t, option_formatter
from opel_decode.light_sequence_ui import render_light_sequences

LIMIT=16*1024*1024

def raw(file,limit):
    if file.size>limit:
        raise ValueError(t("Datei zu groß"))
    return file.getvalue()

def load_json(file):
    # Reuse duplicate-key rejection without the 1 MiB profile limit.
    from opel_decode.audit_vault import parse_json
    return parse_json(raw(file,LIMIT))

def download(value,name,key):
    st.download_button(t("JSON-Bericht speichern"),json.dumps(value,ensure_ascii=False,indent=2,allow_nan=False),name,"application/json",key=key)

def new_backup():
    profile=st.file_uploader(t("Fahrzeugprofil laden (JSON)"),type=["json"],key="personal_profile")
    source=st.file_uploader(t("Unveränderter Originalexport (max. 2 MiB)"),key="personal_source")
    records=st.file_uploader(t("Dokumentierte Parameterliste (JSON)"),type=["json"],key="personal_records")
    module=st.selectbox(t("Steuergerät"),list(p.MODULES),format_func=lambda x:x+" · "+p.MODULES[x],key="personal_module")
    hardware=st.text_input(t("Hardwarekennung"),max_chars=128,key="personal_hw")
    software=st.text_input(t("Softwarekennung"),max_chars=128,key="personal_sw")
    confirmed=st.checkbox(t("Parameter, Originalwerte und Auswahlwerte wurden aus der autorisierten Dokumentation übernommen."),key="personal_confirm")
    st.caption(t("Parameterliste ist ein eigenes Austauschformat, kein nativer Opel-Codierexport."))
    download([{"parameter":"SYNTHETIC_OPTION","original":"off","choices":["off","on"],"feature":None}],"synthetic_parameter_example.json","personal_template")
    if st.button(t("Originaldatei und Werte sichern"),disabled=not (profile and source and records and hardware.strip() and software.strip() and confirmed),key="personal_create"):
        st.session_state.pop("personal_backup",None)
        original=raw(source,p.MAX_SOURCE)
        obs=p.make_observation(v.verify_profile(v.loads(raw(profile,v.MAX_FILE))),module,hardware,software,load_json(records),original)
        st.session_state["personal_backup"]=p.backup(obs,original)
    b=st.session_state.get("personal_backup")
    if b:
        st.caption(t("Zuletzt erstellte Sicherung"))
        st.warning(t("Sicherung enthält private Originaldaten und ist nicht verschlüsselt."))
        obs,original=p.open_backup(b)
        st.write(obs["profile"]["model"],obs["module"],obs["hardware"],obs["software"])
        st.code(obs["source_sha256"],language=None)
        download(b,"opel_module_backup.json","personal_save")
        st.download_button(t("Originaldatei herunterladen"),original,"original_module_export.bin","application/octet-stream",key="personal_original")

def choose(obs,mode,prefix):
    desired={}
    for i,r in enumerate(obs["records"]):
        if mode=="Basic" and r["feature"] is None:
            continue
        label=t(p.CATALOG[r["feature"]][1]) if mode=="Basic" else r["parameter"]
        value=st.selectbox(label,r["choices"],index=r["choices"].index(r["original"]),key=prefix+str(i))
        st.caption(t("Originalwert")+": "+r["original"])
        if value!=r["original"]:
            desired[r["parameter"]]=value
    return desired

def render_personalization():
    st.header("Opel Personalization Studio")
    st.warning(t("Offline-Planung. Keine ECU-Codierung oder automatische Wiederherstellung."))
    mode=st.radio(t("Werkzeug"),["Funktionskatalog","Original sichern","Basic","Expert","Nachher vergleichen","Lichtsequenz-Editor"],format_func=option_formatter(),key="personal_mode")
    if mode=="Lichtsequenz-Editor":
        render_light_sequences()
        return
    if mode=="Funktionskatalog":
        model=st.selectbox(t("Opel-Baureihe"),v.MODELS,format_func=option_formatter(),key="personal_model")
        module=st.selectbox(t("Steuergerät"),list(p.MODULES),format_func=lambda x:x+" · "+p.MODULES[x],key="personal_catalog_module")
        rows=[{**r,"label":t(r["label"]),"evidence":t(r["evidence"])} for r in p.catalog(model) if r["module"]==module]
        st.dataframe(pd.DataFrame(rows),hide_index=True)
        st.caption(t("Anbieterhinweis ist keine Bestätigung der Funktion am ausgewählten Steuergerät."))
        return
    if mode=="Original sichern":
        new_backup()
        return
    f=st.file_uploader(t("Original-Sicherung (JSON)"),type=["json"],key="personal_before")
    if not f:
        st.info(t("Zuerst die Original-Sicherung laden."))
        return
    b=load_json(f)
    obs,original=p.open_backup(b)
    st.write(obs["profile"]["model"],obs["module"],obs["hardware"],obs["software"])
    st.code(b["sha256"],language=None)
    if mode=="Basic" and not any(r["feature"] for r in obs["records"]):
        st.info(t("Keine dokumentierten Funktionszuordnungen; Expert zeigt die Parameterliste."))
        return
    desired=choose(obs,mode,"personal_choice_"+b["sha256"]+mode)
    order=p.plan(b,desired)
    if order["changes"]:
        st.dataframe(pd.DataFrame(order["changes"]),hide_index=True)
    else:
        st.info(t("Keine Änderungen ausgewählt."))
    download(order,"opel_personalization_work_order.json","personal_order")
    if mode=="Nachher vergleichen":
        after=st.file_uploader(t("Unabhängige Nachher-Sicherung (JSON)"),type=["json"],key="personal_after")
        if after:
            report=p.compare(b,load_json(after),desired)
            st.dataframe(pd.DataFrame(report["rows"]),hide_index=True)
            download(report,"opel_personalization_comparison.json","personal_diff")
    st.caption(t("Rückgängig-Werte sind dokumentierte Hinweise für eine manuelle Prüfung, keine Schreibbefehle."))
