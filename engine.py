"""Decision engine for the HPWBM Mud Selector.

All knowledge (scores, rules, limits, guide) lives in data/knowledge_base.xlsx.
This module only reads it and applies the rules. No Streamlit imports here, so it can be tested.
"""
from __future__ import annotations

import random
import re
from dataclasses import dataclass, field

import pandas as pd

PROBLEM_KEYS = ["balling", "losses", "diffstick", "torque", "ecd", "evalc", "gas"]
NUMERIC_FIELDS = {"cec", "bht", "mw", "budget", "inc", "ff", "tq"}
OPTIONAL_NUMERIC = {"ff", "tq"}   # may be left empty (None): no condition on them is true then
DEFAULT_INC = {"vertical": 0.0, "deviated": 30.0, "erd": 85.0}   # used when a case or scenario gives no inclination
TEXT_FIELDS = {"formation", "profile", "env"}
FIELDS = NUMERIC_FIELDS | TEXT_FIELDS | set(PROBLEM_KEYS)
LEVELS = {"ok", "info", "warn", "fail"}


# ---------------------------------------------------------------- knowledge base
@dataclass
class KB:
    fluids: dict                     # key -> {name, short_description, color, family}
    criteria: dict                   # key -> {label, description, how_measured}
    options: dict                    # field -> {key: {label, description}}
    scores: dict                     # fluid -> criterion -> score
    score_notes: dict                # (fluid, criterion) -> (rationale, source)
    weight_rules: list               # dicts: condition, criterion, add, why
    constraints: list                # dicts: fluid, condition, level, penalty, message, source
    guide: list                      # dicts: fluid, condition, component, recommendation, source
    targets: list                    # dicts: fluid, condition, value, property, source
    cases: list                      # dicts with scenario + metadata
    sources: pd.DataFrame
    datapoints: pd.DataFrame
    glossary: pd.DataFrame
    prop_ranges: list = field(default_factory=list)   # dicts: fluid, property, unit, min, max, note, source
    raw: dict = field(default_factory=dict)


def _s(v):
    return "" if v is None or (isinstance(v, float) and pd.isna(v)) else str(v).strip()


def _num(v, default=None):
    """float(v), or default when the cell is empty."""
    return default if v is None or (isinstance(v, float) and pd.isna(v)) or _s(v) == "" else float(v)


def _bool(v):
    if isinstance(v, bool):
        return v
    return _s(v).lower() in ("true", "1", "yes", "y", "x")


def load_kb(path) -> KB:
    x = pd.read_excel(path, sheet_name=None)
    recs = lambda name: x[name].to_dict("records")

    fluids = {_s(r["key"]): {"name": _s(r["name"]), "short_description": _s(r["short_description"]), "color": _s(r["color"]) or "#888888",
                                                                                                                                  "family": _s(r.get("family")) or _s(r["key"]),
                                                                                                                                  "niche": _bool(r.get("niche"))} for r in recs("Fluids")}
    criteria = {_s(r["key"]): {"label": _s(r["label"]), "description": _s(r["description"]), "how_measured": _s(r["how_measured"]),
                               "base": _num(r.get("base_weight"), 1.0)} for r in recs("Criteria")}
    options: dict = {}
    for r in recs("Options"):
        options.setdefault(_s(r["field"]), {})[_s(r["key"])] = {"label": _s(r["label"]), "description": _s(r["description"])}

    scores, notes = {}, {}
    for r in recs("Scores"):
        f, c = _s(r["fluid"]), _s(r["criterion"])
        scores.setdefault(f, {})[c] = float(r["score"])
        notes[(f, c)] = (_s(r["rationale"]), _s(r["source"]))

    weight_rules = [{"condition": _s(r["condition"]), "criterion": _s(r["criterion"]), "add": float(r["add"]), "why": _s(r["why"])} for r in recs("WeightRules")]
    constraints = [{"fluid": _s(r["fluid"]), "condition": _s(r["condition"]), "level": _s(r["level"]).lower(),
                    "penalty": float(r["penalty"]), "message": _s(r["message"]), "source": _s(r["source"])} for r in recs("Constraints")]
    guide = [{k: _s(r[k]) for k in ["fluid", "condition", "component", "recommendation", "source"]} for r in recs("Guide")]
    targets = [{k: _s(r[k]) for k in ["fluid", "condition", "value", "property", "source"]} for r in recs("Targets")]

    cases = []
    for r in recs("Cases"):
        inc_raw = r.get("inc")
        inc = None if inc_raw is None or (isinstance(inc_raw, float) and pd.isna(inc_raw)) else float(inc_raw)
        cases.append({
            "id": _s(r["id"]), "title": _s(r["title"]), "source": _s(r["source"]), "where": _s(r["where"]),
            "constraints": _s(r["constraints"]), "problems_text": _s(r["problems"]), "outcome": _s(r["outcome"]),
            "field_fluid": [f for f in _s(r["field_fluid"]).split("|") if f],
            "result": (_s(r.get("result")) or "success").lower(),
            "estimated": _s(r.get("estimated")),
            "scenario": {
                "formation": _s(r["formation"]), "cec": float(r["cec"]), "bht": float(r["bht"]), "mw": float(r["mw"]),
                "profile": _s(r["profile"]), "env": _s(r["env"]), "budget": int(r["budget"]),
                "inc": inc if inc is not None else DEFAULT_INC.get(_s(r["profile"]), 30.0),
                "ff": _num(r.get("ff")), "tq": _num(r.get("tq")),
                "problems": {p: _bool(r[p]) for p in PROBLEM_KEYS},
            },
        })

    return KB(fluids, criteria, options, scores, notes, weight_rules, constraints, guide, targets, cases,
              x["Sources"], x["DataPoints"], x["Glossary"],
              prop_ranges=[{"fluid": _s(r["fluid"]), "property": _s(r["property"]), "unit": _s(r["unit"]), "min": _num(r.get("min")), "max": _num(r.get("max")),
                            "note": _s(r.get("note")), "source": _s(r.get("source"))} for r in (recs("PropertyRanges") if "PropertyRanges" in x else [])], raw=x)


# ---------------------------------------------------------------- condition language
_CLAUSE = re.compile(r"^\s*(\w+)\s*(==|!=|>=|<=|>|<|\bin\b)\s*(.+?)\s*$")


def inc_of(s) -> float:
    """Maximum inclination through the problem shale (deg). Falls back to a typical value for the profile."""
    v = s.get("inc")
    return float(v) if v is not None else DEFAULT_INC.get(s.get("profile"), 30.0)


def _value(s, name):
    if name in PROBLEM_KEYS:
        return bool(s["problems"].get(name, False))
    if name == "inc":
        return inc_of(s)
    if name in OPTIONAL_NUMERIC:
        v = s.get(name)
        return float("nan") if v is None else float(v)   # NaN: every comparison except != is false
    return s[name]


def _clause(text, s):
    m = _CLAUSE.match(text)
    if not m:
        raise ValueError(f"Cannot read condition '{text}'. Use: field operator value")
    name, op, raw = m.group(1), m.group(2), m.group(3)
    if name not in FIELDS:
        raise ValueError(f"Unknown field '{name}' in condition '{text}'")
    v = _value(s, name)
    if name in PROBLEM_KEYS:
        if op not in ("==", "!="):
            raise ValueError(f"Use == or != with '{name}'")
        target = raw.lower() == "true"
        return (v == target) if op == "==" else (v != target)
    if op == "in":
        return str(v) in [t.strip() for t in raw.split("|")]
    if name in NUMERIC_FIELDS:
        try:
            t = float(raw)
        except ValueError:
            raise ValueError(f"'{raw}' is not a number in condition '{text}'")
        return {"==": v == t, "!=": v != t, ">": v > t, ">=": v >= t, "<": v < t, "<=": v <= t}[op]
    if op not in ("==", "!="):
        raise ValueError(f"Use ==, != or in with text field '{name}'")
    return (str(v) == raw) if op == "==" else (str(v) != raw)


def check(condition, s) -> bool:
    """Evaluate a condition such as 'bht > 120 AND bht <= 180 OR formation == salt'. Empty = True."""
    condition = _s(condition)
    if not condition:
        return True
    return any(all(_clause(c, s) for c in re.split(r"\s+AND\s+", group))
               for group in re.split(r"\s+OR\s+", condition))


def _fluids_of(cell):
    return [f.strip() for f in cell.split("|") if f.strip()]


def _fmt(msg, s):
    def num(v):
        return f"{v:g}" if isinstance(v, float) else str(v)
    vals = {k: num(s[k]) for k in ("bht", "mw", "cec")}
    vals["inc"] = num(inc_of(s))
    vals["ff"] = "-" if s.get("ff") is None else f"{float(s['ff']):.2f}"
    vals["tq"] = "-" if s.get("tq") is None else f"{float(s['tq']):.0f}"
    return msg.format(**vals)


# ---------------------------------------------------------------- scoring
def weights(s, kb: KB) -> dict:
    w = {c: v["base"] for c, v in kb.criteria.items()}
    for r in kb.weight_rules:
        if check(r["condition"], s):
            w[r["criterion"]] += r["add"]
    return {c: max(0.0, v) for c, v in w.items()}


def flags_for(s, kb: KB) -> dict:
    out = {f: [] for f in kb.fluids}
    for i, r in enumerate(kb.constraints):
        if check(r["condition"], s):
            for f in _fluids_of(r["fluid"]):
                out[f].append({"rule": i, "level": r["level"], "penalty": r["penalty"], "message": _fmt(r["message"], s), "source": r["source"]})
    return out


def ranked_fluids(kb: KB, include_niche=False) -> list:
    """Fluids that take part in the ranking. Niche systems (rarely used in the field) only when asked for."""
    return [f for f, v in kb.fluids.items() if include_niche or not v.get("niche")]


def evaluate(s, kb: KB, w: dict | None = None, include_niche=False) -> dict:
    w = w or weights(s, kb)
    wsum = sum(w.values())
    flags = flags_for(s, kb)
    ranking = []
    for f in ranked_fluids(kb, include_niche):
        raw = sum(w[c] * kb.scores[f][c] for c in kb.criteria)
        base = raw / wsum / 5 * 100
        pen = 1.0
        for fl in flags[f]:
            pen *= fl["penalty"]
        levels = {fl["level"] for fl in flags[f]}
        worst = "fail" if "fail" in levels else "warn" if "warn" in levels else "ok"
        ranking.append({"fluid": f, "base": base, "penalty": pen, "score": base * pen, "flags": flags[f], "worst": worst})
    # a fluid whose own limits are exceeded ("fail") never outranks one that is inside its proven range, whatever its score
    ranking.sort(key=lambda r: (r["worst"] == "fail", -r["score"]))
    top = ranking[0]["score"]
    for i, r in enumerate(ranking):
        if r["worst"] == "fail":
            r["verdict"] = "Outside evidence"
        elif i == 0:
            r["verdict"] = "Recommended"
        elif top - r["score"] <= 5:
            r["verdict"] = "Close alternative"
        elif r["score"] >= 60:
            r["verdict"] = "Viable with conditions"
        else:
            r["verdict"] = "Not preferred"
    return {"weights": w, "wsum": wsum, "ranking": ranking, "include_niche": include_niche}


def explain(result, kb: KB, n=3) -> dict:
    """Which criteria give the winner its lead over the runner-up (in score points)."""
    a, b = result["ranking"][0], result["ranking"][1]
    w, wsum = result["weights"], result["wsum"]
    contrib = {c: w[c] * (kb.scores[a["fluid"]][c] - kb.scores[b["fluid"]][c]) / wsum / 5 * 100 for c in kb.criteria}
    drivers = sorted([(c, v) for c, v in contrib.items() if v > 0], key=lambda t: -t[1])[:n]
    against = sorted([(c, v) for c, v in contrib.items() if v < 0], key=lambda t: t[1])[:n]
    return {"winner": a["fluid"], "runner_up": b["fluid"], "drivers": drivers, "against": against,
            "penalty_gap": (a["base"] - a["score"]) - (b["base"] - b["score"])}


def niche_peek(s, kb: KB, w: dict | None = None) -> list:
    """Niche fluids that would rank above or level with the recommended fluid if they were included: [{fluid, rank, score, gap}]."""
    base = evaluate(s, kb, w)["ranking"][0]["score"]
    full = evaluate(s, kb, w, include_niche=True)["ranking"]
    out = []
    for i, r in enumerate(full, 1):
        if kb.fluids[r["fluid"]].get("niche") and r["worst"] != "fail":
            out.append({"fluid": r["fluid"], "rank": i, "score": r["score"], "gap": r["score"] - base})
    return out


def sensitivity(s, kb: KB, n=500, spread=0.5, seed=42, include_niche=False) -> dict:
    """Share of random weight perturbations (each weight x U[1-spread, 1+spread]) won by each fluid."""
    rng = random.Random(seed)
    base = weights(s, kb)
    wins = {f: 0 for f in ranked_fluids(kb, include_niche)}
    for _ in range(n):
        w = {c: v * rng.uniform(1 - spread, 1 + spread) for c, v in base.items()}
        wins[evaluate(s, kb, w, include_niche=include_niche)["ranking"][0]["fluid"]] += 1
    return {f: c / n for f, c in wins.items()}


def _hit(kb: KB, fluid: str, field_fluids) -> bool:
    """A pick counts as the field fluid if it is that fluid, or a variant of it (e.g. Al-complex HPWBM for HPWBM)
    unless the case names the variant itself."""
    if fluid in field_fluids:
        return True
    fam = kb.fluids[fluid]["family"]
    return fam != fluid and fam in field_fluids and not any(kb.fluids.get(f, {}).get("family") == fam and f != fam for f in field_fluids)


def backtest(kb: KB, include_niche=False) -> list:
    rows = []
    for c in kb.cases:
        r = evaluate(c["scenario"], kb, include_niche=include_niche)["ranking"]
        if c.get("result", "success") == "failure":
            # a fluid that failed in the field must not be the tool's first choice
            m = "miss" if _hit(kb, r[0]["fluid"], c["field_fluid"]) else "match"
        else:
            m = "match" if _hit(kb, r[0]["fluid"], c["field_fluid"]) else "second" if _hit(kb, r[1]["fluid"], c["field_fluid"]) else "miss"
        rows.append({**c, "first": r[0], "second": r[1], "match": m})
    return rows


def similarity(a, b) -> int:
    d = 0.0
    d += 0 if a["formation"] == b["formation"] else 25
    d += min(abs(a["bht"] - b["bht"]) / 2, 25)
    d += min(abs(a["mw"] - b["mw"]) * 25, 20)
    d += 0 if a["env"] == b["env"] else 10
    d += 0 if a["profile"] == b["profile"] else 6
    d += min(abs(a["cec"] - b["cec"]), 10)
    d += min(abs(inc_of(a) - inc_of(b)) / 6, 8)
    d += sum(3 for p in PROBLEM_KEYS if a["problems"].get(p) != b["problems"].get(p))
    return max(0, round(100 - d))


def similar_cases(s, kb: KB, k=3):
    return sorted(((c, similarity(s, c["scenario"])) for c in kb.cases), key=lambda t: -t[1])[:k]


def _rows_for(table, s, fluid):
    out = []
    for r in table:
        if fluid in _fluids_of(r["fluid"]) and check(r["condition"], s):
            out.append({**r, "added": bool(r["condition"])})
    return out


def guide_for(s, fluid, kb: KB):
    return [{**r, "recommendation": _fmt(r["recommendation"], s)} for r in _rows_for(kb.guide, s, fluid)]


def targets_for(s, fluid, kb: KB):
    return _rows_for(kb.targets, s, fluid)


# ---------------------------------------------------------------- validation of the workbook
def validate_kb(kb: KB) -> list:
    """Returns a list of human-readable problems in the workbook (empty = OK)."""
    errs = []
    probe = {"formation": "reactive", "cec": 10, "bht": 100, "mw": 1.2, "profile": "vertical", "env": "onshore",
             "budget": 1, "inc": 0, "problems": {p: False for p in PROBLEM_KEYS}}
    for f in kb.fluids:
        for c in kb.criteria:
            v = kb.scores.get(f, {}).get(c)
            if v is None:
                errs.append(f"Scores: missing score for {f} / {c}")
            elif not 1 <= v <= 5:
                errs.append(f"Scores: {f} / {c} = {v} is outside 1-5")
    for sheet, rows in [("WeightRules", kb.weight_rules), ("Constraints", kb.constraints), ("Guide", kb.guide), ("Targets", kb.targets)]:
        for i, r in enumerate(rows, start=2):
            try:
                check(r["condition"], probe)
            except ValueError as e:
                errs.append(f"{sheet} row {i}: {e}")
            if sheet == "WeightRules" and r["criterion"] not in kb.criteria:
                errs.append(f"WeightRules row {i}: unknown criterion '{r['criterion']}'")
            if sheet != "WeightRules":
                for f in _fluids_of(r["fluid"]):
                    if f not in kb.fluids:
                        errs.append(f"{sheet} row {i}: unknown fluid '{f}'")
            if sheet == "Constraints":
                if r["level"] not in LEVELS:
                    errs.append(f"Constraints row {i}: level must be one of {sorted(LEVELS)}")
                if not 0 < r["penalty"] <= 1:
                    errs.append(f"Constraints row {i}: penalty must be between 0 and 1")
    for c in kb.cases:
        if c.get("result", "success") not in ("success", "failure"):
            errs.append(f"Cases {c['id']}: result must be 'success' or 'failure'")
        for f in c["field_fluid"]:
            if f not in kb.fluids:
                errs.append(f"Cases {c['id']}: unknown field_fluid '{f}'")
        for fld in ("formation", "profile", "env"):
            if c["scenario"][fld] not in kb.options.get(fld, {}):
                errs.append(f"Cases {c['id']}: unknown {fld} '{c['scenario'][fld]}'")
    return errs


def property_check(kb: KB, fluid: str, values: dict) -> list:
    """Compare measured values with the typical ranges of a fluid. values: property -> number or None.
    status: 'in', 'low', 'high' or 'none' (not entered). Ranges are guidance from a 1998 manual, not specifications."""
    out = []
    for r in kb.prop_ranges:
        if r["fluid"] != fluid:
            continue
        v = values.get(r["property"])
        if v is None or (isinstance(v, float) and pd.isna(v)):
            st = "none"
        elif r["min"] is not None and v < r["min"]:
            st = "low"
        elif r["max"] is not None and v > r["max"]:
            st = "high"
        else:
            st = "in"
        out.append({**r, "value": v, "status": st})
    return out
