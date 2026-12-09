"""Read-only comparison of explicitly named display fields in two XML exports.

Uses existing unverified cross-generation display-name hints only. It never
infers offsets, modifies XML, or constructs a programming payload.
"""
from . import menu_studio as m

def _group(report):
    grouped={}
    for row in report["matches"]:
        grouped.setdefault(row["parameter"],[]).append(row)
    return grouped

def _value(rows):
    if not rows:
        return {"state":"missing","values":[],"occurrences":0}
    values=sorted({v for r in rows for v in r["raw_values"]})
    states={r["state"] for r in rows}
    # Repeated occurrences cannot establish a unique configuration field.
    state=next(iter(states)) if len(rows)==1 and len(states)==1 and len(values)==1 else "ambiguous"
    return {"state":state,"values":values,"occurrences":len(rows)}

def compare(before,after):
    a,b=m.inspect_xml(before),m.inspect_xml(after)
    ga,gb=_group(a),_group(b)
    rows=[]
    for name in sorted(set(ga)|set(gb)):
        x,y=_value(ga.get(name,[])),_value(gb.get(name,[]))
        if x["state"]=="missing":
            status="added"
        elif y["state"]=="missing":
            status="removed"
        elif any(r["state"] not in ("enabled","disabled") for r in (x,y)):
            status="unresolved"
        elif x["values"]==y["values"] and x["state"]==y["state"]:
            status="unchanged"
        elif x["state"]==y["state"]:
            status="representation_changed"
        else:
            status="state_changed"
        rows.append({"parameter":name,"feature":m.HINTS[name],
                     "before_state":x["state"],"after_state":y["state"],
                     "before_values":x["values"],"after_values":y["values"],
                     "before_occurrences":x["occurrences"],"after_occurrences":y["occurrences"],
                     "status":status,"udd_mapping_verified":False})
    return {"schema":"ipc-xml-display-diff-v1","before_sha256":a["sha256"],
            "after_sha256":b["sha256"],"identical_files":a["sha256"]==b["sha256"],
            "rows":rows,"counts":{k:sum(r["status"]==k for r in rows) for k in
            ("added","removed","unresolved","unchanged","representation_changed","state_changed")},
            "write_enabled":False,
            "note":"Only known display-name hints are compared; not a full configuration diff. XML-decoded values, not literal file bytes. No UDD mapping or vehicle identity established."}
