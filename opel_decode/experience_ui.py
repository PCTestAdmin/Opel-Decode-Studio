"""Experience Edition: shared local profile, light timeline and readiness."""
import json
import pandas as pd
import streamlit as st
from . import experience as e, light_sequences as lights, multibrand as v, personalization as p
from .light_sequence_ui import _player
from .ui_language import t
from .innovation_ui import passport_ui, detective_ui, scenario_ui

def _download(data,name):
    st.download_button(t("JSON-Bericht speichern"),json.dumps(data,ensure_ascii=False,indent=2,allow_nan=False),name+".json","application/json",key=name)

def _profile():
    with st.expander(t("Meine Garage"),expanded="experience_vehicle" not in st.session_state):
        file=st.file_uploader(t("Fahrzeugprofil laden (JSON)"),type=["json"],key="exp_profile_upload")
        if file and st.button(t("Profil übernehmen"),key="exp_profile_import"):
            st.session_state["experience_vehicle"]=v.verify_profile(v.loads(file.getvalue()))
        with st.form("experience_vehicle_form"):
            current=st.session_state.get("experience_vehicle",{})
            model=st.selectbox(t("Opel-Baureihe"),v.MODELS,index=v.MODELS.index(current.get("model","Insignia A")))
            year=int(st.number_input(t("Modelljahr"),1980,2100,current.get("year",2017)))
            fuels=("diesel","petrol","hybrid","electric","other")
            fuel=st.selectbox(t("Antrieb"),fuels,index=fuels.index(current.get("powertrain","diesel")))
            alias=st.text_input(t("Privates Fahrzeugkürzel"),current.get("alias",""),max_chars=64)
            if st.form_submit_button(t("Fahrzeugprofil speichern")):
                st.session_state["experience_vehicle"]=v.make_profile("Opel",model,year,fuel,alias)
        profile=st.session_state.get("experience_vehicle")
        if profile:
            _download(profile,"experience_vehicle_profile")
    return st.session_state.get("experience_vehicle")

def _tracks():
    st.subheader(t("Light Designer Pro"))
    st.caption(t("Jede Zeile ist eine virtuelle Leuchte. Jede Spalte ist ein Zeitschritt."))
    cols=st.columns(3)
    count=int(cols[0].number_input(t("Anzahl Schritte"),1,32,8,key="exp_tracks_count"))
    ms=int(cols[1].number_input(t("Dauer (ms)"),100,5000,500,50,key="exp_tracks_ms"))
    repeat=int(cols[2].number_input(t("Wiederholungen"),1,8,1,key="exp_tracks_repeat"))
    en=st.session_state.get("ui_language")=="en"
    label=lambda k: lights.LAMPS[k][1 if en else 0]
    names=[str(i+1) for i in range(count)]
    matrix=pd.DataFrame({"lamp":[label(k) for k in lights.LAMPS],
        **{n:[False]*len(lights.LAMPS) for n in names}})
    edited=st.data_editor(matrix,disabled=["lamp"],hide_index=True,num_rows="fixed",
        column_config={"lamp":st.column_config.TextColumn(t("Leuchte")),
                       **{n:st.column_config.CheckboxColumn(n,default=False) for n in names}},
        key="exp_tracks_"+str(count)+"_"+("en" if en else "de"))
    project=e.from_tracks({k:[bool(edited.iloc[i][n]) for n in names]
                          for i,k in enumerate(lights.LAMPS)},ms,repeat)
    st.metric(t("Gesamtdauer"),f'{project["duration_ms"]/1000:.2f} s')
    _player(project)
    _download(project,"experience_light_sequence")
    return project

def render():
    st.header("Opel Experience Studio")
    st.warning(t("Entwurf und Evidenzprüfung. Keine ECU-Schreibzugriffe oder realen Lichtshows."))
    profile=_profile()
    if not profile:
        st.info(t("Zuerst ein Fahrzeugprofil speichern oder importieren."))
        return
    st.write(f'{profile["alias"]} · {profile["model"]} · {profile["year"]}')
    mode=st.radio(t("Werkzeug"),["Experience Profiles","Light Designer Pro","BCM Explorer","Compatibility Center","ECU Passport","Coding Detective","Scenario Lab"],horizontal=True,key="exp_workspace")
    if mode=="ECU Passport":
        passport_ui(profile)
        return
    if mode=="Coding Detective":
        detective_ui(profile)
        return
    if mode=="Scenario Lab":
        scenario_ui(profile)
        return
    if mode=="Light Designer Pro":
        try:
            project=_tracks()
        except ValueError as exc:
            st.warning(str(exc))
            return
        if st.button(t("Lichtentwurf übernehmen"),key="exp_sequence_accept"):
            st.session_state["experience_sequence"]={"profile_sha":profile["sha256"],"sequence":project}
            st.success(t("Lichtentwurf übernommen."))
        return
    if mode=="BCM Explorer":
        st.caption(t("Historische Stellgliedlisten sind keine bestätigten Ausgänge am eigenen Fahrzeug."))
        st.dataframe(pd.DataFrame(e.capability_catalog(profile)),hide_index=True)
        for label,url,kind,scope in e.REFERENCES:
            st.markdown(f"[{label}]({url}) · {scope} · {kind}")
        return
    if mode=="Experience Profiles":
        preset=st.selectbox(t("Fahrzeugmodus"),e.MODES,key="exp_mode")
        goals=st.multiselect(t("Gewünschte Funktionen"),e.GOALS,default=e.MODE_GOALS[preset],format_func=lambda k:t(p.CATALOG[k][1]),key="exp_goals_"+preset)
        trigger=st.selectbox(t("Auslöser (Konzept)"),e.TRIGGERS,format_func=t,key="exp_trigger")
        saved=st.session_state.get("experience_sequence",{})
        sequence=saved.get("sequence") if saved.get("profile_sha")==profile["sha256"] else None
        if sequence:
            include=st.checkbox(t("Übernommenen Lichtentwurf einbinden"),value=True,key="exp_include_lights")
            if not include:
                sequence=None
        project=e.build(profile,preset,sequence,trigger,goals)
        _download(project,"experience_project")
        if st.button(t("Entwurf für Prüfung übernehmen"),key="exp_project_accept"):
            st.session_state["experience_project"]=project
            st.success(t("Entwurf übernommen."))
        return
    file=st.file_uploader(t("Experience-Projekt laden (JSON)"),type=["json"],key="exp_project_import")
    project=e.verify(v.loads(file.getvalue())) if file else st.session_state.get("experience_project")
    if project is None:
        st.info(t("Zuerst einen Experience-Entwurf übernehmen oder laden."))
        return
    if project["profile"]["sha256"]!=profile["sha256"]:
        st.warning(t("Projekt gehört zu einem anderen Fahrzeugprofil."))
        return
    result=e.readiness(project)
    st.write(project["mode"])
    st.dataframe(pd.DataFrame(result["checks"]),hide_index=True)
    st.write(t("Benötigte Steuergeräte"),result["required_modules"])
    if result["channels"]:
        st.dataframe(pd.DataFrame(result["channels"]),hide_index=True)
    _download(result,"experience_readiness")
