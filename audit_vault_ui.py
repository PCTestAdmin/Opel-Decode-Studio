"""Local IPC audit vault UI."""
import json
import pandas as pd
import streamlit as st
from opel_decode import audit_vault as v, menu_history as h, menu_studio as m

def uploaded(file,limit):
    if file.size>limit:
        raise ValueError("File exceeds size limit")
    return file.getvalue()

def render_audit_vault():
    st.header("IPC Safety Vault")
    st.caption("Lokale, fortlaufende Originalwert- und Änderungshistorie")
    st.warning("Dokumentationsarchiv, kein ECU-Backup und keine Codierfunktion. Daten werden lokal unverschlüsselt gespeichert. Nur auf einem vertrauenswürdigen Einzelplatzrechner nutzen.")
    db=v.Vault()
    st.caption("Speicherort: "+str(db.path))
    with st.expander("Neuen Vorgang mit gesperrtem Original anlegen",expanded=not bool(db.cases())):
        current=st.session_state.get("history_snapshot_before")
        f=st.file_uploader("Vorher-Snapshot (JSON)",type=["json"],key="vault_before")
        base=h.loads(uploaded(f,h.LIMIT)) if f else current
        if base:
            h.verify(base)
            st.write("Fahrzeugkürzel:",base["vehicle_alias"])
            st.caption("Original SHA-256: "+base["sha256"])
            chosen=st.multiselect("Gewünschte Änderungen",list(m.CATALOG),format_func=lambda k:m.CATALOG[k][0],key="vault_features")
            requested={}
            for key in chosen:
                requested[key]=st.radio(m.CATALOG[key][0],["Aktivieren","Deaktivieren"],horizontal=True,key="vault_target_"+key)=="Aktivieren"
            if requested:
                blockers=v._validate_baseline(base,requested)
                for reason in blockers:
                    st.warning(reason)
            confirmed=st.checkbox("Originaldaten stammen aus der angegebenen Quelle; sie werden unverändert archiviert.",key="vault_confirm")
            if st.button("Original und Sollwerte dauerhaft sperren",disabled=not (requested and confirmed),key="vault_create"):
                cid=db.create(base,requested)
                st.session_state["vault_selected"]=cid
                st.rerun()
        else:
            st.info("Erstelle zuerst unter IPC Vorher / Nachher & Undo einen Original-Snapshot oder lade eine gespeicherte Datei.")
    with st.expander("Archiv aus unabhängiger Sicherung wiederherstellen"):
        f=st.file_uploader("Safety-Vault-Export (JSON)",type=["json"],key="vault_restore")
        if f and st.button("Integrität prüfen und Archiv importieren",key="vault_restore_button"):
            cid=db.restore(uploaded(f,v.MAX_EXPORT))
            st.session_state["vault_selected"]=cid
            st.rerun()
    cases=db.cases()
    if not cases:
        return
    selected=st.session_state.get("vault_selected")
    if selected not in cases:
        st.session_state["vault_selected"]=cases[0]
    cid=st.selectbox("Gespeicherter Vorgang",cases,key="vault_selected")
    events=db.read(cid)
    r=v.review(events)
    st.subheader("Gesperrter Originalzustand")
    st.write("Fahrzeugkürzel:",r["baseline"]["vehicle_alias"])
    st.caption("Stand: "+r["baseline"]["captured_utc"])
    st.dataframe(pd.DataFrame([{"Menü":m.CATALOG[k][0],**x} for k,x in r["baseline"]["records"].items()]),hide_index=True)
    st.write("Festgeschriebene Sollwerte:",{m.CATALOG[k][0]:("Aktiv" if val else "Aus") for k,val in r["requested"].items()})
    st.success(f'Lokale Integritätsprüfung bestanden · {r["event_count"]} Ereignisse')
    st.caption("Aktueller Kettenkopf SHA-256")
    st.code(r["head_sha256"],language=None)
    anchor=st.text_input("Optional: extern gesicherter Kettenkopf (aktueller Stand)",key="vault_anchor_"+cid)
    anchor_conflict=bool(anchor and not any(e["sha256"]==anchor.strip() for e in events))
    if anchor:
        if anchor.strip()==r["head_sha256"]:
            st.success("Externer Kettenkopf stimmt überein.")
        elif any(e["sha256"]==anchor.strip() for e in events):
            st.info("Externer Kettenkopf gehört zu einem älteren Stand dieser Historie.")
        else:
            st.error("Externer Kettenkopf fehlt in dieser Historie. Unabhängige Sicherung prüfen.")
    st.download_button("Vollständiges Archiv unabhängig sichern",v.export_case(events),
                       "udd_audit_"+cid+".json","application/json",key="vault_export")
    st.subheader("Neue unabhängige Nachher-Auslesung")
    f=st.file_uploader("Nachher-Snapshot (JSON)",type=["json"],key="vault_after_"+cid)
    latest=st.session_state.get("history_snapshot_after")
    snap=h.loads(uploaded(f,h.LIMIT)) if f else latest
    if snap:
        st.caption("Auslesung: "+snap["captured_utc"]+" · "+snap["source"])
        confirmed=st.checkbox("Diese Werte wurden nach dem Original unabhängig erfasst.",key="vault_after_confirm_"+cid)
        if st.button("Als neue Revision anhängen",disabled=not confirmed,key="vault_append_"+cid):
            db.append(cid,snap,r["head_sha256"])
            st.rerun()
    st.subheader("Änderungshistorie")
    st.dataframe(pd.DataFrame([{"Revision":e["seq"],"Zeit UTC":e["utc"],"Ereignis":e["kind"],
                                "SHA-256":e["sha256"]} for e in events]),hide_index=True)
    if r["comparison"]:
        relevant=[x for x in r["comparison"]["rows"] if x["feature"] in r["baseline"]["records"] or x["feature"] in r["latest"]["records"] or x["feature"] in r["requested"]]
        st.subheader("Original / Soll / letzte Auslesung")
        st.dataframe(pd.DataFrame(relevant),hide_index=True)
    st.subheader("Strenge Rückgängig-Prüfung")
    if anchor_conflict:
        st.error("Rückgängig-Hinweise gesperrt: externer Kettenkopf nicht bestätigt.")
    elif r["rollback_blockers"]:
        for reason in r["rollback_blockers"]:
            st.warning(reason)
    elif r["rollback_hints"]:
        st.dataframe(pd.DataFrame(r["rollback_hints"]),hide_index=True)
        st.caption("Nur manuelle Prüfhilfe, keine Schreibfreigabe. Gleiche Hardware-/Software-Nummern beweisen nicht dieselbe physische Einheit.")
    else:
        st.info("Keine vergleichbaren geänderten Rohwerte.")
    st.error("ECU-Schreiben und automatische Wiederherstellung bleiben gesperrt.")
