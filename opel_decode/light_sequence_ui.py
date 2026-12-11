"""Local, screen-only individual lamp sequence editor."""
import json
import pandas as pd
import streamlit as st
import streamlit.components.v1 as components
from . import light_sequences as seq, multibrand as v
from .api import OpelLighting
from .ui_language import t

def _player(project):
    # Only validated numeric timing and allowlisted identifiers enter this local HTML.
    project=seq.verify(project)
    intervals=seq.timeline(project)
    payload=json.dumps({"steps":intervals,"total":project["duration_ms"]},ensure_ascii=True)
    layout={
        "drl_l":(74,49,"#d4f4ff"),"drl_r":(206,49,"#d4f4ff"),
        "low_l":(89,67,"#e4f5ff"),"low_r":(191,67,"#e4f5ff"),
        "fog_l":(78,88,"#f8f4dc"),"fog_r":(202,88,"#f8f4dc"),
        "indicator_fl":(61,62,"#ffaf31"),"indicator_fr":(219,62,"#ffaf31"),
        "indicator_sl":(55,125,"#ffaf31"),"indicator_sr":(225,125,"#ffaf31"),
        "indicator_rl":(63,246,"#ffaf31"),"indicator_rr":(217,246,"#ffaf31"),
        "tail_l":(83,260,"#ff4157"),"tail_r":(197,260,"#ff4157"),
        "plate":(140,278,"#ffffff"),"interior":(140,151,"#ffd778")}
    bulbs="".join(f'<circle id="{key}" cx="{x}" cy="{y}" r="8" fill="{color}" opacity=".13"/>' for key,(x,y,color) in layout.items())
    en=st.session_state.get("ui_language")=="en"
    play,pause,reset=("Play preview","Pause","Reset") if en else ("Vorschau abspielen","Pause","Zurücksetzen")
    html="""<!doctype html><meta charset="utf-8"><style>
    body{margin:0;background:#111720;color:#edf0f7;font:14px system-ui,sans-serif}
    .panel{padding:10px 16px;text-align:center}svg{height:290px;max-width:100%}
    button{background:#242d3b;color:#f5f6fa;border:1px solid #525d6d;border-radius:6px;padding:8px;margin:4px;cursor:pointer}
    input{width:95%;accent-color:#e9bb26}#info{font-variant-numeric:tabular-nums;padding:6px}
    </style><div class="panel"><svg viewBox="0 0 280 310" role="img" aria-label="Schematic lamp positions">
    <text x="140" y="16" fill="#afb9c6" font-size="12" text-anchor="middle">FRONT</text>
    <rect x="57" y="31" width="166" height="257" rx="45" fill="#495362" stroke="#a3aebc" stroke-width="2"/>
    <rect x="92" y="95" width="96" height="43" rx="11" fill="#202c39" stroke="#748091"/>
    <rect x="93" y="191" width="94" height="43" rx="11" fill="#202c39" stroke="#748091"/>
    <rect x="98" y="141" width="84" height="46" rx="8" fill="#2c3743"/>
    """+bulbs+"""<text x="140" y="306" fill="#afb9c6" font-size="12" text-anchor="middle">REAR</text></svg>
    <div id="info"></div><input id="seek" type="range" min="0" step="1" value="0" aria-label="Preview time">
    <div><button id="play">"""+play+"""</button><button id="pause">"""+pause+"""</button><button id="reset">"""+reset+"""</button></div></div>
    <script>
    const data="""+payload+""";
    const seek=document.getElementById('seek'),info=document.getElementById('info');
    const ids="""+json.dumps(list(layout))+""";
    let at=0,base=0,handle=null;
    seek.max=data.total;
    function draw(ms){
      at=Math.min(data.total,Math.max(0,Math.round(ms)));
      const step=data.steps.find(s=>s.start_ms<=at&&at<s.end_ms);
      const active=new Set(step?step.lamps:[]);
      ids.forEach(id=>{const el=document.getElementById(id);el.setAttribute('opacity',active.has(id)?'1':'.13');});
      seek.value=at;info.textContent=(at/1000).toFixed(2)+' / '+(data.total/1000).toFixed(2)+' s';
    }
    function stop(){if(handle!==null){cancelAnimationFrame(handle);handle=null;}}
    function tick(now){draw(now-base);if(at<data.total){handle=requestAnimationFrame(tick);}else{handle=null;}}
    document.getElementById('play').onclick=()=>{stop();if(at>=data.total)draw(0);base=performance.now()-at;handle=requestAnimationFrame(tick);};
    document.getElementById('pause').onclick=stop;
    document.getElementById('reset').onclick=()=>{stop();draw(0);};
    seek.oninput=()=>{stop();draw(Number(seek.value));};draw(0);
    </script>"""
    components.html(html,height=407,scrolling=False)

def render_light_sequences():
    st.subheader(t("Lichtsequenz-Editor"))
    st.warning(t("Nur Bildschirmvorschau. Keine CAN-Befehle, keine Fahrzeugansteuerung."))
    sdk=OpelLighting()
    en=st.session_state.get("ui_language")=="en"
    label=lambda key:seq.LAMPS[key][1 if en else 0]
    templates={"alternating_indicators":t("Blinker links / rechts"),"front_sweep":t("Tagfahrlicht links / rechts"),"welcome":t("Begrüßungslicht"),"custom":t("Eigene Sequenz")}
    preset=st.selectbox(t("Vorlage"),list(templates),format_func=templates.get,key="light_seq_template")
    base=sdk.sequence_preset(preset)
    upload=st.file_uploader(t("Lichtprojekt laden (JSON)"),type=["json"],key="light_seq_upload")
    if upload is not None:
        if upload.size>65536:
            raise ValueError("Light project exceeds 64 KiB")
        base=sdk.verify_sequence(v.loads(upload.getvalue()))
    key="light_seq_"+base["sha256"]
    left,right=st.columns(2)
    count=int(left.number_input(t("Anzahl Schritte"),min_value=1,max_value=seq.MAX_STEPS,value=len(base["steps"]),step=1,key=key+"_count"))
    repeat=int(right.number_input(t("Wiederholungen"),min_value=1,max_value=8,value=base["repeat"],step=1,key=key+"_repeat"))
    steps=[]
    for i in range(count):
        initial=base["steps"][i] if i<len(base["steps"]) else {"duration_ms":500,"lamps":[]}
        with st.expander(t("Schritt")+" "+str(i+1),expanded=i<2):
            cols=st.columns([1,3])
            ms=int(cols[0].number_input(t("Dauer (ms)"),100,5000,initial["duration_ms"],50,key=key+"_ms_"+str(i)))
            lamps=cols[1].multiselect(t("Aktive Leuchten"),list(seq.LAMPS),default=initial["lamps"],format_func=label,key=key+"_lamps_"+str(i))
            steps.append({"duration_ms":ms,"lamps":lamps})
    try:
        project=sdk.build_sequence(steps,repeat)
    except ValueError as exc:
        st.error(str(exc))
        return
    st.metric(t("Gesamtdauer"),f'{project["duration_ms"]/1000:.2f} s')
    _player(project)
    rows=[]
    for row in sdk.sequence_timeline(project):
        rows.append({t("Start (ms)"):row["start_ms"],t("Ende (ms)"):row["end_ms"],t("Schritt"):row["step"],t("Aktive Leuchten"):", ".join(label(x) for x in row["lamps"]) or "—"})
    st.dataframe(pd.DataFrame(rows),hide_index=True)
    st.download_button(t("Lichtprojekt speichern"),json.dumps(project,indent=2,ensure_ascii=False),"opel_light_sequence.json","application/json",key="light_seq_save")
    st.caption(t("Logische Leuchten, keine bestätigten BCM-Ausgänge. Am Ende wird die Bildschirmvorschau ausgeschaltet."))
