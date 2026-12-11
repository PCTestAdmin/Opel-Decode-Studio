"""Independent per-lamp animation editor for visual simulation only.

Logical lamp channels are not CAN IDs, actuator addresses, or claims about
vehicle hardware. No transmission, programming, or physical light control.
"""
from .multibrand import digest

LAMPS = {
    "drl_l": ("Tagfahrlicht vorne links", "Front left DRL"),
    "drl_r": ("Tagfahrlicht vorne rechts", "Front right DRL"),
    "low_l": ("Abblendlicht links", "Left low beam"),
    "low_r": ("Abblendlicht rechts", "Right low beam"),
    "fog_l": ("Nebelscheinwerfer links", "Left fog light"),
    "fog_r": ("Nebelscheinwerfer rechts", "Right fog light"),
    "indicator_fl": ("Blinker vorne links", "Front left indicator"),
    "indicator_fr": ("Blinker vorne rechts", "Front right indicator"),
    "indicator_sl": ("Seitenblinker links", "Left side indicator"),
    "indicator_sr": ("Seitenblinker rechts", "Right side indicator"),
    "indicator_rl": ("Blinker hinten links", "Rear left indicator"),
    "indicator_rr": ("Blinker hinten rechts", "Rear right indicator"),
    "tail_l": ("Rücklicht links", "Left tail light"),
    "tail_r": ("Rücklicht rechts", "Right tail light"),
    "plate": ("Kennzeichenbeleuchtung", "Number plate light"),
    "interior": ("Innenbeleuchtung", "Interior light"),
}
SCHEMA = "opel-light-sequence-preview-v1"
MAX_STEPS = 32
MAX_TOTAL_MS = 30000

def build(steps, repeat=1):
    """Compile a bounded, stepwise, non-executable visualization project."""
    if type(repeat) is not int or not 1 <= repeat <= 8:
        raise ValueError("Repeat must be an integer from 1 to 8")
    if not isinstance(steps, list) or not 1 <= len(steps) <= MAX_STEPS:
        raise ValueError("Provide 1–32 steps")
    normalized = []
    for step in steps:
        if not isinstance(step, dict) or set(step) != {"duration_ms", "lamps"}:
            raise ValueError("Invalid sequence step")
        ms, lamps = step["duration_ms"], step["lamps"]
        if type(ms) is not int or not 100 <= ms <= 5000 or ms % 50:
            raise ValueError("Step duration must be 100–5000 ms in 50 ms increments")
        if not isinstance(lamps, list) or len(lamps) > len(LAMPS):
            raise ValueError("Invalid lamp selection")
        if any(not isinstance(x, str) or x not in LAMPS for x in lamps) or len(set(lamps)) != len(lamps):
            raise ValueError("Unknown or duplicate logical lamp")
        normalized.append({"duration_ms": ms, "lamps": [x for x in LAMPS if x in lamps]})
    total = sum(x["duration_ms"] for x in normalized) * repeat
    if total > MAX_TOTAL_MS:
        raise ValueError("Preview must not exceed 30 seconds including repeats")
    body = {"schema": SCHEMA, "steps": normalized, "repeat": repeat,
            "duration_ms": total, "mode": "screen_only",
            "vehicle_compatible": False, "write_enabled": False}
    return {**body, "sha256": digest(body)}

def verify(project):
    if not isinstance(project, dict) or set(project) != {"schema","steps","repeat","duration_ms","mode","vehicle_compatible","write_enabled","sha256"}:
        raise ValueError("Invalid light sequence project")
    if project["schema"] != SCHEMA or project["mode"] != "screen_only" or project["vehicle_compatible"] is not False or project["write_enabled"] is not False or type(project["duration_ms"]) is not int:
        raise ValueError("Only screen-only preview projects are supported")
    rebuilt = build(project["steps"], project["repeat"])
    if rebuilt != project:
        raise ValueError("Sequence integrity mismatch")
    return rebuilt

def timeline(project):
    p = verify(project)
    result, start = [], 0
    for cycle in range(p["repeat"]):
        for i, step in enumerate(p["steps"]):
            end = start + step["duration_ms"]
            result.append({"start_ms":start, "end_ms":end, "cycle":cycle+1,
                           "step":i+1, "lamps":list(step["lamps"])})
            start = end
    return result

def sample(project, ms):
    p = verify(project)
    if type(ms) is not int or not 0 <= ms <= p["duration_ms"]:
        raise ValueError("Time outside preview")
    for step in timeline(p):
        if step["start_ms"] <= ms < step["end_ms"]:
            return {**step, "finished":False}
    return {"start_ms":ms, "end_ms":ms, "cycle":None, "step":None, "lamps":[], "finished":True}

def preset(name):
    left = ["indicator_fl","indicator_sl","indicator_rl"]
    right = ["indicator_fr","indicator_sr","indicator_rr"]
    if name == "alternating_indicators":
        return build([{"duration_ms":400,"lamps":left},
                      {"duration_ms":400,"lamps":right}], 3)
    if name == "front_sweep":
        return build([{"duration_ms":400,"lamps":["drl_l"]},
                      {"duration_ms":400,"lamps":["drl_r"]},
                      {"duration_ms":800,"lamps":["drl_l","drl_r"]},
                      {"duration_ms":300,"lamps":[]}])
    if name == "welcome":
        return build([{"duration_ms":700,"lamps":["drl_l","drl_r"]},
                      {"duration_ms":1000,"lamps":["drl_l","drl_r","tail_l","tail_r","plate","interior"]},
                      {"duration_ms":500,"lamps":["interior"]}])
    if name == "custom":
        return build([{"duration_ms":500,"lamps":[]},
                      {"duration_ms":500,"lamps":[]}])
    raise ValueError("Unknown preview template")
