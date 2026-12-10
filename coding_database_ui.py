"""Source-linked IPC research workspace."""
import json
import pandas as pd
import streamlit as st
from opel_decode import coding_database as c, customizer, multibrand, ipc_research as research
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
    mode=st.radio(t("Werkzeug"),["Parameterdatenbank","XML-Explorer","XML-Vergleich","DID-Explorer","Forschungsreferenzen","DID-Originalsicherung","DID-Blockvergleich"],format_func=option_formatter(),key="coding_mode")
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
    elif mode=="Forschungsreferenzen":
        st.caption(t("Referenzdateien und Erfahrungsberichte; keine Firmware-Kompatibilitätsbestätigung."))
        st.dataframe(pd.DataFrame(research.SOURCES),hide_index=True)
        st.subheader(t("Designvarianten aus Erfahrungsberichten"))
        st.dataframe(pd.DataFrame(research.VARIANTS),hide_index=True)
        if profile=="Astra J 2014 IPC":
            st.caption(t("Astra J: veröffentlichte XML-Standardwerte, keine Fahrzeugauslesung."))
            r=research.reference_comparison(profile)
            st.json(r)
        else:
            st.info(t("Astra-J-Referenzvergleich nur im Astra-J-Profil verfügbar."))
        save({"sources":list(research.SOURCES),"variant_reports":list(research.VARIANTS),"write_enabled":False},"ipc_research_sources")
    elif mode=="DID-Originalsicherung":
        st.caption(t("Nur bereits aufgezeichnete vollständige positive Antworten. Keine Live-Abfrage."))
        alias=st.text_input(t("Privates Fahrzeugkürzel (keine FIN)"),max_chars=128,key="did_alias")
        hw=st.text_input(t("Hardwarekennung"),max_chars=128,key="did_hw")
        sw=st.text_input(t("Softwarekennung"),max_chars=128,key="did_sw")
        payloads=st.text_area(t("Eine vollständige DID-Antwort je Zeile"),max_chars=24576,key="did_blocks")
        confirmed=st.checkbox(t("Antworten und Kennungen gehören laut meiner Dokumentation zum gleichen Fahrzeug und Steuergerät."),key="did_confirm")
        if st.button(t("Originalblöcke sichern"),disabled=not (alias.strip() and hw.strip() and sw.strip() and payloads.strip() and confirmed),key="did_save"):
            st.session_state.pop("did_snapshot",None)
            st.session_state["did_snapshot"]=research.snapshot(profile,alias,hw,sw,[x.strip() for x in payloads.splitlines() if x.strip()])
        r=st.session_state.get("did_snapshot")
        if r and r["profile"]==profile:
            st.caption(t("Zuletzt erstellte Sicherung"))
            st.warning(t("Sicherung enthält private Originaldaten und ist nicht verschlüsselt."))
            st.json(r)
            save(r,"ipc_recorded_blocks")
    elif mode=="DID-Blockvergleich":
        a,b=st.columns(2)
        fa=a.file_uploader(t("Original-Sicherung (JSON)"),type=["json"],key="did_before")
        fb=b.file_uploader(t("Unabhängige Nachher-Sicherung (JSON)"),type=["json"],key="did_after")
        if fa and fb:
            old,new=multibrand.loads(read(fa)),multibrand.loads(read(fb))
            if old.get("profile")!=profile or new.get("profile")!=profile:
                raise ValueError("Selected research profile differs from snapshots")
            r=research.compare(old,new)
            st.caption(t("Byteunterschiede ohne Zuordnung zu Codierfunktionen; keine Rückschreibdaten."))
            st.json(r)
            save(r,"ipc_recorded_block_diff")
    else:
        st.caption(t("Bereits aufgezeichnete vollständige 62-DID-Antwort untersuchen. Ohne Layout werden keine einzelnen Felder dekodiert."))
        payload=st.text_area(t("Vollständige 62-DID-Antwort"),max_chars=8192,key="coding_payload")
        if payload.strip():
            report=c.inspect_response(payload,profile)
            st.json({k:v for k,v in report.items() if k!="name_hints"})
            st.dataframe(pd.DataFrame(report["name_hints"]),hide_index=True)
            report["identity_evidence"]=identity
            save(report,"ipc_did_evidence")
