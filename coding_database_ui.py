"""Source-linked IPC research workspace."""
import json
import pandas as pd
import streamlit as st
from opel_decode import coding_database as c, customizer, multibrand
from opel_decode.ui_language import t, option_formatter

def read(f):
    if f.size>c.LIMIT:
        raise ValueError(t("Datei zu groß"))
    return f.getvalue()

def save(r,name):
    st.download_button(t("JSON-Bericht speichern"),json.dumps(r,ensure_ascii=False,indent=2),name+".json","application/json",key=name)

def render_coding_database():
    st.header("Opel Coding Database")
    st.warning(t("Öffentliche Recherchehinweise, keine verifizierten Codierdefinitionen. Kein Fahrzeug-Schreibzugriff."))
    profile=st.selectbox(t("Tacho-Rechercheprofil"),c.PROFILES,key="coding_profile")
    if profile=="Insignia A UDD":
        st.warning(t("Für UDD 4,2 Zoll ist keiner dieser Parameter am konkreten Softwarestand verifiziert."))
    identity=None
    if profile=="Insignia A UDD":
        f=st.file_uploader(t("IPC-Identifikation (optional)"),type=["json"],key="coding_identity")
        if f:
            snapshot=multibrand.loads(read(f))
            identity={"sha256":snapshot.get("sha256"),"fields":customizer.inventory(snapshot),"firmware_verified":False}
            st.json(identity)
            st.caption(t("Identifikation dokumentiert; kein passendes Firmware-Layout verifiziert."))
    mode=st.radio(t("Werkzeug"),["Parameterdatenbank","XML-Explorer","XML-Vergleich","DID-Explorer"],format_func=option_formatter(),key="coding_mode")
    if mode=="Parameterdatenbank":
        rows=c.catalog(profile)
        did=st.selectbox("DID",["All","00A1","00A3","00A5"],key="coding_did")
        query=st.text_input(t("Parameter suchen"),key="coding_search").casefold()
        only=st.checkbox(t("Nur Hinweise aus gewähltem Profil"),key="coding_only")
        rows=[r for r in rows if (did=="All" or r["did"]==did) and
              (not only or r["profile_match"]) and
              (query in r["parameter"].casefold() or query in r["label"].casefold() or query in t(r["label"]).casefold())]
        st.metric(t("Rechercheeinträge"),len(rows))
        st.dataframe(pd.DataFrame([{**r,"label":t(r["label"]),"source_status":t(r["source_status"])} for r in rows]),hide_index=True)
        st.markdown("[Insignia B: GMPROG]("+c.B+") · [Insignia A: 8-inch XML report]("+c.A+")")
        save({"target_profile":profile,"entries":rows,"write_enabled":False},"ipc_parameter_research")
    elif mode=="XML-Explorer":
        f=st.file_uploader(t("Autorisierter IPC-XML-Export (optional)"),type=["xml"],key="coding_xml")
        st.caption(t("Nur explizite Feldwerte; verschachtelte Konfigurationsvorgaben und Interpretationen sind keine Auslesewerte."))
        if f:
            report=c.inspect_xml(read(f),profile)
            st.code(report["source_sha256"],language=None)
            st.dataframe(pd.DataFrame(report["matches"]),hide_index=True)
            report["identity_evidence"]=identity
            save(report,"ipc_research_xml")
    elif mode=="XML-Vergleich":
        a,b=st.columns(2)
        fa=a.file_uploader(t("Original-XML"),type=["xml"],key="coding_before")
        fb=b.file_uploader(t("Nachher-XML"),type=["xml"],key="coding_after")
        if fa and fb:
            report=c.compare(read(fa),read(fb),profile)
            st.dataframe(pd.DataFrame(report["rows"]),hide_index=True)
            st.caption(t("Originalwerte sind Dateireferenzen, keine geprüften Rückschreibwerte."))
            report["identity_evidence"]=identity
            save(report,"ipc_research_diff")
    else:
        st.caption(t("Bereits aufgezeichnete vollständige 62-DID-Antwort untersuchen. Ohne Layout werden keine einzelnen Felder dekodiert."))
        payload=st.text_area(t("Vollständige 62-DID-Antwort"),max_chars=8192,key="coding_payload")
        if payload.strip():
            report=c.inspect_response(payload,profile)
            st.json({k:v for k,v in report.items() if k!="name_hints"})
            st.dataframe(pd.DataFrame(report["name_hints"]),hide_index=True)
            report["identity_evidence"]=identity
            save(report,"ipc_did_evidence")
