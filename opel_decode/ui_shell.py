"""Application shell and design system. No diagnostic operations in this module."""
from html import escape
from functools import partial
from .i18n import translate
import streamlit as st
from . import __version__
from .ui_language import t
from .multibrand import verify_profile

HOME="Übersicht"
GROUPS=(
    ("Fahrzeug & Diagnose",":material/directions_car:",("Opel Vehicle Center","Opel Monitor Center","Vgate BLE Workshop Pro","Diagnose / ISO-TP")),
    ("Personalisierung",":material/tune:",("Opel Experience Studio","Opel Personalization Studio","Insignia A UDD Customizer","OPC & UDD Menu Studio","Opel Coding Database")),
    ("CAN & Engineering",":material/memory:",("CAN / DBC Studio","CAN Flight Recorder","Instrument Cluster Lab","ECU Binary Lab")),
    ("Lenkrad & Gesten",":material/gesture:",("Custom Shortcut Studio","Steering Button Learner","Steering Button Replay","Live Steering & Virtual IPC","IPC Gesture Lab")),
    ("Sicherung & Evidenz",":material/shield:",("IPC Vorher / Nachher & Undo","IPC Safety Vault","IPC Evidence Lab")),
    ("Hilfe",":material/info:",("Über das Tool",)),
)
PAGES=(HOME,)+tuple(page for _,_,pages in GROUPS for page in pages)
LABELS={
    "Opel Vehicle Center":("Fahrzeugprofile","Vehicle profiles"),
    "Opel Monitor Center":("Live-Monitor & DPF","Live monitor & DPF"),
    "Vgate BLE Workshop Pro":("Bluetooth-Werkstatt","Bluetooth workshop"),
    "Diagnose / ISO-TP":("OBD / UDS Diagnose","OBD / UDS diagnostics"),
    "Opel Experience Studio":("Experience & Lichtdesigner","Experience & light designer"),
    "Opel Personalization Studio":("Komfort & Ausstattung","Comfort & equipment"),
    "Insignia A UDD Customizer":("UDD Kombiinstrument","UDD instrument cluster"),
    "OPC & UDD Menu Studio":("OPC & Bordcomputer","OPC & trip computer"),
    "Opel Coding Database":("Codierungsdatenbank","Coding database"),
    "CAN / DBC Studio":("CAN / DBC Analyse","CAN / DBC analysis"),
    "CAN Flight Recorder":("CAN-Aufzeichnungen","CAN recordings"),
    "Instrument Cluster Lab":("Kombiinstrument-Labor","Instrument cluster lab"),
    "ECU Binary Lab":("Binärdatei-Analyse","Binary analysis"),
    "Custom Shortcut Studio":("Tastenkombinationen","Custom shortcuts"),
    "Steering Button Learner":("Lenkradtasten lernen","Learn steering buttons"),
    "Steering Button Replay":("Tasten-Wiedergabe","Button replay"),
    "Live Steering & Virtual IPC":("Live-Tasten & virtuelles IPC","Live buttons & virtual IPC"),
    "IPC Gesture Lab":("Gesten-Analyse","Gesture analysis"),
    "IPC Vorher / Nachher & Undo":("Vorher / Nachher & Undo","Before / after & undo"),
    "IPC Safety Vault":("Originalwert-Tresor","Original value vault"),
    "IPC Evidence Lab":("Evidenz & Archive","Evidence & archives"),
    "Über das Tool":("Über die Software","About the software"),
}
CSS="""
<style>
:root {--ods-line:#293441;--ods-panel:#151d27;--ods-muted:#9caebf;--ods-accent:#64d6cf;}
[data-testid="stAppViewContainer"] {background:radial-gradient(ellipse at 85% 0%,#172631 0%,#0c121a 43%);}
[data-testid="stHeader"] {background:rgba(12,18,26,.94);border-bottom:1px solid #202b36;}
[data-testid="stMainBlockContainer"], .main .block-container {max-width:1480px;padding-top:2.5rem;padding-bottom:3rem;padding-left:clamp(1rem,3vw,3rem);padding-right:clamp(1rem,3vw,3rem);}
[data-testid="stSidebar"] {background:#101820;border-right:1px solid var(--ods-line);}
[data-testid="stSidebar"] [data-testid="stSidebarContent"] {padding-top:.7rem;}
[data-testid="stSidebar"] [data-testid="stVerticalBlock"] {gap:.55rem;}
[data-testid="stSidebar"] details {border:1px solid #26323e;border-radius:9px;background:#121b24;}
[data-testid="stSidebar"] details summary {font-weight:550;font-size:.87rem;}
[data-testid="stSidebar"] [data-testid="stButton"] button {justify-content:flex-start;text-align:left;min-height:2.1rem;border-radius:6px;font-size:.82rem;padding:.28rem .65rem;}
[data-testid="stSidebar"] [data-testid="stButton"] button[kind="secondary"] {background:transparent;border-color:transparent;}
[data-testid="stSidebar"] [data-testid="stButton"] button[kind="secondary"]:hover {background:#1d2b37;border-color:#354555;}
[data-testid="stSidebar"] [data-testid="stButton"] button[kind="primary"] {background:#183c3c;border-color:#438a87;color:#c7f7f0;}
[data-testid="stSidebar"] [data-testid="stButton"] button[kind="primary"] p {color:#c7f7f0;}
[data-testid="stSidebar"] [data-testid="stSelectbox"] label {color:var(--ods-muted);}
[data-testid="stVerticalBlockBorderWrapper"],[data-testid="stMetric"] {border-color:var(--ods-line)!important;border-radius:12px;}
[data-testid="stMetric"] {background:var(--ods-panel);border:1px solid var(--ods-line);padding:1rem 1.15rem;min-height:94px;}
[data-testid="stMetricLabel"] {color:var(--ods-muted);}
[data-testid="stMetricValue"] {font-variant-numeric:tabular-nums;font-weight:600;letter-spacing:-.03em;}
[data-testid="stAlert"] {border-radius:8px;}
[data-testid="stDataFrame"] {border:1px solid var(--ods-line);border-radius:9px;overflow:hidden;}
[data-testid="stFileUploaderDropzone"] {border:1px dashed #425367;border-radius:9px;background:#151e29;}
[data-testid="stButton"] button,[data-testid="stDownloadButton"] button {border-radius:8px;}
[data-testid="stButton"] button:focus-visible,[data-testid="stDownloadButton"] button:focus-visible {outline:2px solid var(--ods-accent);outline-offset:3px;}
[data-testid="stMarkdownContainer"] h1,[data-testid="stHeading"] h1 {font-size:clamp(1.75rem,2.7vw,2.35rem);font-weight:650;letter-spacing:-.045em;}
[data-testid="stMarkdownContainer"] h2,[data-testid="stHeading"] h2 {font-size:clamp(1.35rem,2vw,1.8rem);font-weight:620;letter-spacing:-.03em;}
[data-testid="stMarkdownContainer"] h3,[data-testid="stHeading"] h3 {font-size:1.04rem;font-weight:620;letter-spacing:-.012em;}
.ods-brand{display:flex;align-items:center;gap:12px;margin:6px 0 15px;}
.ods-mark{display:grid;place-items:center;width:39px;height:39px;border-radius:10px;border:1px solid #477f7d;background:#173334;color:#9ce8de;font-size:17px;font-weight:750;letter-spacing:-.08em;}
.ods-brand-title{font-weight:650;font-size:1rem;letter-spacing:-.025em;color:#ecf4fa;line-height:1.2}
.ods-eyebrow{font-size:.65rem;letter-spacing:.13em;text-transform:uppercase;font-weight:650;color:#9caebf;}
.ods-topbar{display:flex;justify-content:space-between;align-items:center;gap:12px;flex-wrap:wrap;border-bottom:1px solid #293441;padding:.2rem 0 .85rem;margin-bottom:.3rem;}
.ods-crumb{font-size:.78rem;color:#a8b8c8;letter-spacing:.01em}
.ods-runtime{font-size:.72rem;color:#b1c2ce;display:flex;align-items:center;gap:8px;}
.ods-dot{display:inline-block;width:7px;height:7px;border-radius:50%;background:#64d6cf;}
.ods-hero{position:relative;overflow:hidden;border:1px solid #344757;background:linear-gradient(115deg,#182935,#17232e 55%,#111b24);padding:1.55rem 1.7rem;border-radius:14px;}
.ods-hero h1{color:#f2f7fa;margin:.35rem 0 .45rem;font-weight:650;font-size:clamp(1.8rem,3vw,2.65rem);letter-spacing:-.045em;}
.ods-hero p{color:#b6c8d6;max-width:46rem;font-size:.92rem;margin:0;}
.ods-card-kicker{font-size:.69rem;color:#8ebdbb;text-transform:uppercase;letter-spacing:.12em;font-weight:650;}
.ods-card-title{font-size:1.12rem;font-weight:640;color:#eaf1f7;margin:.35rem 0;}
.ods-card-copy{font-size:.83rem;color:#a5b6c6;line-height:1.55;min-height:3em;}
.ods-sidebar-note{margin-top:.7rem;padding:.65rem .1rem;border-top:1px solid #2b3742;font-size:.73rem;color:#9caebf;line-height:1.6;}
@media(max-width:700px){[data-testid="stMainBlockContainer"],.main .block-container{padding-top:2rem;padding-left:1rem;padding-right:1rem}.ods-hero{padding:1.1rem}.ods-card-copy{min-height:0}}
</style>
"""

def label(page,language=None):
    language=language or st.session_state.get("ui_language","de")
    pair=LABELS.get(page)
    return pair[1 if language=="en" else 0] if pair else translate(page,language)

def go(page):
    if page not in PAGES:
        raise ValueError("Unknown workspace")
    st.session_state["workspace_id"]=page

def shell():
    st.markdown(CSS,unsafe_allow_html=True)
    with st.sidebar:
        st.markdown('<div class="ods-brand"><div class="ods-mark">OD</div><div><div class="ods-brand-title">Opel Decode</div><div class="ods-eyebrow">Studio / '+escape(__version__)+'</div></div></div>',unsafe_allow_html=True)
        st.selectbox("Sprache / Language",["de","en"],format_func=lambda code:{"de":"Deutsch","en":"English"}[code],key="ui_language")
        page=st.selectbox(t("Arbeitsbereich suchen"),PAGES,format_func=partial(label,language=st.session_state.get("ui_language","de")),key="workspace_id")
        st.button(label(HOME),icon=":material/dashboard:",key="nav_home",type="primary" if page==HOME else "secondary",use_container_width=True,on_click=go,args=(HOME,))
        for group,icon,pages in GROUPS:
            with st.expander(t(group),expanded=page in pages):
                for target in pages:
                    st.button(label(target),key="nav_"+target,type="primary" if page==target else "secondary",use_container_width=True,on_click=go,args=(target,))
        st.markdown('<div class="ods-sidebar-note"><span class="ods-dot"></span> '+escape(t("Lokale Anwendung · Nur Lesen"))+'<br>'+escape(t("Keine ECU-Schreibzugriffe"))+'</div>',unsafe_allow_html=True)
    group=next((group for group,_,pages in GROUPS if page in pages),None)
    crumb=escape(t(group)+" / "+label(page) if group else label(page))
    st.markdown('<div class="ods-topbar"><div class="ods-crumb">STUDIO &nbsp;/&nbsp; '+crumb+'</div><div class="ods-runtime"><span class="ods-dot"></span>'+escape(t("Lokaler Arbeitsbereich"))+' &nbsp;·&nbsp; '+escape(t("Nur Lesen"))+'</div></div>',unsafe_allow_html=True)
    return page

def _tile(parent,kicker,title,copy,page,key):
    with parent.container(border=True):
        st.markdown('<div class="ods-card-kicker">'+escape(kicker)+'</div><div class="ods-card-title">'+escape(title)+'</div><div class="ods-card-copy">'+escape(copy)+'</div>',unsafe_allow_html=True)
        st.button(t("Öffnen"),key=key,icon=":material/arrow_forward:",use_container_width=True,on_click=go,args=(page,))

def dashboard():
    st.markdown('<section class="ods-hero"><div class="ods-eyebrow">AUTOMOTIVE WORKSPACE / '+escape(__version__)+'</div><h1>'+escape(t("Dein Opel. Dein Arbeitsbereich."))+'</h1><p>'+escape(t("Diagnose, Personalisierung und Fahrzeugdaten in einer lokalen Werkstatt. Wähle einen Bereich, um zu beginnen."))+'</p></section>',unsafe_allow_html=True)
    profile=st.session_state.get("experience_vehicle")
    if profile:
        try:
            profile=verify_profile(profile)
        except (ValueError,TypeError):
            profile=None
    cols=st.columns(3)
    cols[0].metric(t("Fahrzeugprofil"),profile["model"] if profile else t("Nicht gewählt"))
    cols[1].metric(t("Arbeitsbereiche"),len(PAGES)-1)
    cols[2].metric(t("Zugriffsmodus"),t("Nur Lesen"))
    if profile:
        st.caption(t("Aktives Sitzungsprofil")+": "+profile["alias"]+" · "+str(profile["year"]))
    else:
        st.caption(t("Noch kein aktives Fahrzeugprofil. Keine Live-Verbindung wird vorausgesetzt."))
    st.subheader(t("Schnellzugriff"))
    a,b=st.columns(2)
    _tile(a,"01 / DIAGNOSTICS",t("Diagnose & DPF"),t("Fehlerspeicher, Messwerte und DPF-Regenerationshistorie."),"Opel Monitor Center","home_monitor")
    _tile(b,"02 / PERSONALIZATION",t("Cockpit & Komfort"),t("UDD-Identifikation und dokumentierte Änderungswünsche für dein Kombiinstrument."),"Insignia A UDD Customizer","home_udd")
    a,b=st.columns(2)
    _tile(a,"03 / EXPERIENCE",t("Licht & Fahrzeugmodi"),t("Entwirf Lichtsequenzen, verwalte Fahrzeugprofile und prüfe Kompatibilität."),"Opel Experience Studio","home_experience")
    _tile(b,"04 / ENGINEERING",t("CAN & Steuergerätedaten"),t("Analysiere CAN-Aufzeichnungen, DBC-Signale und Diagnoseantworten."),"CAN / DBC Studio","home_can")
    st.subheader(t("Werkstatt & Originalwerte"))
    a,b=st.columns(2)
    _tile(a,"05 / CONNECTION",t("Bluetooth-Werkstatt"),t("Adapter suchen und dokumentierte Motor-Messwerte auslesen."),"Vgate BLE Workshop Pro","home_ble")
    _tile(b,"06 / EVIDENCE",t("Originalwerte & Sicherungen"),t("Lokale Originalwert-Berichte und Änderungsverläufe verwalten."),"IPC Safety Vault","home_vault")
    st.caption(t("Hinweis: Codierungsplanung und Lichtvorschau sind keine bestätigten Fahrzeug-Schreibfunktionen."))
