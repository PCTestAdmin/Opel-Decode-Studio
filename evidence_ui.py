"""Localized read-only evidence lab."""
import json
import pandas as pd
import streamlit as st
from opel_decode import audit_vault, config_diff, evidence_archive as e, menu_studio
from opel_decode.ui_language import t, option_formatter

def read(f,limit):
    if f.size>limit:
        raise ValueError(t("Datei zu groß"))
    return f.getvalue()

def render_diff():
    st.caption(t("Vergleicht bekannte Menüparameternamen aus zwei autorisierten XML-Exporten. Keine vollständige UDD-Konfigurationsanalyse."))
    a,b=st.columns(2)
    before=a.file_uploader(t("Original-XML"),type=["xml"],key="evidence_before")
    after=b.file_uploader(t("Nachher-XML"),type=["xml"],key="evidence_after")
    if not (before and after):
        return
    r=config_diff.compare(read(before,menu_studio.LIMIT),read(after,menu_studio.LIMIT))
    a,b,c=st.columns(3)
    a.metric(t("Zustand geändert"),r["counts"]["state_changed"])
    b.metric(t("Nur Darstellung geändert"),r["counts"]["representation_changed"])
    c.metric(t("Unklar"),r["counts"]["unresolved"])
    st.caption(t("Original SHA-256"))
    st.code(r["before_sha256"],language=None)
    st.caption(t("Nachher SHA-256"))
    st.code(r["after_sha256"],language=None)
    if r["identical_files"]:
        st.info(t("Dateien sind bytegleich."))
    if r["rows"]:
        st.dataframe(pd.DataFrame(r["rows"]),hide_index=True)
    else:
        st.info(t("Keine bekannten Menüparameternamen gefunden."))
    st.download_button(t("Vergleich als JSON speichern"),json.dumps(r,ensure_ascii=False,indent=2),
                       "udd_xml_comparison.json","application/json",key="evidence_diff_export")

def render_archive():
    st.caption(t("Verschlüsselt ein geprüftes Safety-Vault-Archiv und optional zwei unveränderte Exportdateien. Passwortverlust bedeutet Verlust des Zugriffs."))
    st.warning(t("Die lokale SQLite-Datenbank bleibt unverschlüsselt. Geöffnete Dateien befinden sich im Arbeitsspeicher. Keine automatische ECU-Wiederherstellung."))
    f=st.file_uploader(t("Safety-Vault-Export (JSON)"),type=["json"],key="evidence_audit")
    orig=st.file_uploader(t("Originalexport (optional, max. 2 MiB)"),key="evidence_original")
    after=st.file_uploader(t("Nachher-Export (optional, max. 2 MiB)"),key="evidence_after_file")
    password=st.text_input(t("Archivpasswort (mind. 12 Zeichen)"),type="password",key="evidence_password")
    confirm=st.text_input(t("Passwort wiederholen"),type="password",key="evidence_confirm")
    if st.button(t("Verschlüsseltes Archiv erstellen"),disabled=not (f and len(password)>=12 and password==confirm),key="evidence_seal"):
        st.session_state.pop("evidence_blob",None)
        attachments={}
        if orig:
            attachments["original_export"]=read(orig,e.MAX_ATTACHMENT)
        if after:
            attachments["after_export"]=read(after,e.MAX_ATTACHMENT)
        with st.spinner(t("Archiv wird verschlüsselt …")):
            blob=e.seal(read(f,audit_vault.MAX_EXPORT),password,attachments)
        st.session_state["evidence_blob"]=blob
    if "evidence_blob" in st.session_state:
        st.download_button(t("Verschlüsseltes Archiv herunterladen"),st.session_state["evidence_blob"],
                           "udd_evidence.odsafe","application/octet-stream",key="evidence_save")
        st.caption(t("Download enthält den zuletzt erfolgreich erstellten Stand."))
        if st.button(t("Archiv aus Sitzung entfernen"),key="evidence_clear_sealed"):
            st.session_state.pop("evidence_blob",None)
            st.rerun()

def render_verify():
    st.caption(t("Authentifiziert das Archiv, prüft die Audit-Hashkette und alle enthaltenen Dateiprüfsummen. Kein automatischer Import."))
    f=st.file_uploader(t("Verschlüsseltes Archiv (.odsafe)"),type=["odsafe"],key="evidence_open_file")
    password=st.text_input(t("Archivpasswort"),type="password",key="evidence_open_password")
    if st.button(t("Archiv öffnen und prüfen"),disabled=not (f and password),key="evidence_open"):
        st.session_state.pop("evidence_opened",None)
        with st.spinner(t("Archiv wird geprüft …")):
            st.session_state["evidence_opened"]=e.open_archive(read(f,e.MAX_ENCRYPTED),password)
    r=st.session_state.get("evidence_opened")
    if not r:
        return
    st.success(t("Letztes geöffnetes Archiv: Authentifizierung und Integritätsprüfung bestanden."))
    st.write("Case ID:",r["case_id"])
    st.code(r["head_sha256"],language=None)
    st.dataframe(pd.DataFrame(r["manifest"]),hide_index=True)
    st.download_button(t("Audit-JSON separat speichern"),r["audit_bytes"],"udd_audit_recovered.json","application/json",key="evidence_audit_recovered")
    for role,content in r["attachments"].items():
        st.download_button(t("Originaldatei herunterladen") if role=="original_export" else t("Nachher-Datei herunterladen"),
                           content,role+".bin","application/octet-stream",key="evidence_recovered_"+role)
    st.caption(t("Dateien werden bytegetreu exportiert. Die Endung .bin dient nur als neutraler Dateiname."))
    if st.button(t("Entschlüsselte Daten aus Sitzung entfernen"),key="evidence_clear_opened"):
        st.session_state.pop("evidence_opened",None)
        st.rerun()

def render_evidence_lab():
    st.header("IPC Evidence Lab")
    st.warning(t("Nur Offline-Analyse und Datensicherung. Kein Fahrzeug-Schreibzugriff."))
    mode=st.radio(t("Werkzeug"),["XML-Vergleich","Archiv verschlüsseln","Archiv prüfen"],format_func=option_formatter(),key="evidence_mode")
    if mode=="XML-Vergleich":
        render_diff()
    elif mode=="Archiv verschlüsseln":
        render_archive()
    else:
        render_verify()
