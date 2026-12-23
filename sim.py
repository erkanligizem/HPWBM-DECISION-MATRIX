"""Parameter-sweep simulator on top of the decision engine (no Streamlit imports, so it can be tested).

Nothing here changes the knowledge base: scores and weights may be overridden for what-if runs, but the constraints
(proven-envelope limits) are always applied exactly as stored in the workbook.
"""
from __future__ import annotations

import copy
import dataclasses

import engine as E

# name -> (min, max, step, unit label). Numeric scenario inputs that can be swept.
PARAMS = {
    "bht": (40, 230, 5, "°C"),
    "mw": (1.00, 2.50, 0.05, "SG"),
    "cec": (0, 40, 1, "meq/100 g"),
    "inc": (0, 90, 5, "°"),
    "budget": (0, 2, 1, "0 high budget · 1 normal · 2 low budget"),
    "ff": (0.05, 0.40, 0.01, "friction factor limit"),
    "tq": (0, 120, 5, "% of make-up torque"),
}


def kb_with_scores(kb: E.KB, scores: dict | None) -> E.KB:
    """Copy of the knowledge base with other criterion scores (fluid -> criterion -> 0..5). None = unchanged."""
    if not scores:
        return kb
    return dataclasses.replace(kb, scores={f: {c: float(scores[f][c]) for c in kb.criteria} for f in kb.fluids})


def scores_changed(kb: E.KB, scores: dict | None) -> list:
    if not scores:
        return []
    return [(f, c) for f in kb.fluids for c in kb.criteria if abs(float(scores[f][c]) - kb.scores[f][c]) > 1e-9]


def weights_with(s, kb: E.KB, mults: dict | None) -> dict:
    """Rule-based weights for scenario s, multiplied criterion by criterion. Missing multiplier = 1."""
    w = E.weights(s, kb)
    return {c: v * float((mults or {}).get(c, 1.0)) for c, v in w.items()}


def with_param(s: dict, name: str, value) -> dict:
    out = copy.deepcopy(s)
    if name in E.PROBLEM_KEYS:
        out["problems"][name] = bool(value)
    elif name in E.NUMERIC_FIELDS:
        out[name] = int(value) if name == "budget" else float(value)
    else:
        out[name] = value
    return out


def run(s: dict, kb: E.KB, mults: dict | None = None, include_niche=False) -> dict:
    """evaluate() with optional weight multipliers. If every weight ends up 0 the scenario cannot be scored."""
    w = weights_with(s, kb, mults)
    if sum(w.values()) <= 0:
        raise ValueError("All weights are zero; raise at least one criterion weight.")
    return E.evaluate(s, kb, w, include_niche=include_niche)


def sweep(s: dict, kb: E.KB, param: str, values, mults: dict | None = None, include_niche=False) -> list:
    """Run the scenario once per value of one parameter. param may also be 'w_<criterion>' to sweep a weight multiplier."""
    rows = []
    for v in values:
        if param.startswith("w_"):
            m = dict(mults or {}); m[param[2:]] = v
            res = run(s, kb, m, include_niche)
        else:
            res = run(with_param(s, param, v), kb, mults, include_niche)
        rk = res["ranking"]
        rows.append({
            "value": v,
            "winner": rk[0]["fluid"], "second": rk[1]["fluid"], "margin": rk[0]["score"] - rk[1]["score"],
            "score": {r["fluid"]: r["score"] for r in rk},
            "base": {r["fluid"]: r["base"] for r in rk},
            "worst": {r["fluid"]: r["worst"] for r in rk},
            "verdict": {r["fluid"]: r["verdict"] for r in rk},
            "flags": {r["fluid"]: r["flags"] for r in rk},
        })
    return rows


def frange(lo, hi, step):
    n = int(round((hi - lo) / step))
    return [round(lo + i * step, 6) for i in range(n + 1)]


def switch_points(rows: list) -> list:
    """Places where the recommended fluid changes: (value before, value after, fluid before, fluid after)."""
    return [(a["value"], b["value"], a["winner"], b["winner"]) for a, b in zip(rows, rows[1:]) if a["winner"] != b["winner"]]


def limit_events(rows: list) -> list:
    """First sweep value at which each constraint (per fluid) starts to apply, and at which it stops again."""
    seen: dict = {}
    for r in rows:
        for f, fl in r["flags"].items():
            for x in fl:
                key = (f, x["rule"])
                d = seen.setdefault(key, {"fluid": f, "rule": x["rule"], "level": x["level"], "penalty": x["penalty"],
                                         "message": x["message"], "source": x["source"], "first": r["value"], "last": r["value"]})
                d["last"] = r["value"]
    # a constraint is "active" over a range only if it fires on contiguous points; report first/last as the span
    return sorted(seen.values(), key=lambda d: (d["first"], d["fluid"]))


def sweep2d(s: dict, kb: E.KB, p1: str, v1, p2: str, v2, mults: dict | None = None, include_niche=False) -> list:
    """Winner for each pair of values. Returns rows (one per v2 value) of [(winner, score)] across v1."""
    grid = []
    for b in v2:
        row = []
        for a in v1:
            res = run(with_param(with_param(s, p1, a), p2, b), kb, mults, include_niche)
            top = res["ranking"][0]
            row.append((top["fluid"], top["score"], res["ranking"][0]["worst"]))
        grid.append(row)
    return grid


def stability(s: dict, kb: E.KB, mults: dict | None = None, n=300, spread=0.5, seed=42, include_niche=False) -> dict:
    """Share of random weight perturbations (each final weight x U[1-spread, 1+spread]) won by each fluid; uses the what-if scores and multipliers."""
    import random
    rng = random.Random(seed)
    base = weights_with(s, kb, mults)
    wins = {f: 0 for f in E.ranked_fluids(kb, include_niche)}
    for _ in range(n):
        w = {c: v * rng.uniform(1 - spread, 1 + spread) for c, v in base.items()}
        if sum(w.values()) <= 0:
            continue
        wins[E.evaluate(s, kb, w, include_niche=include_niche)["ranking"][0]["fluid"]] += 1
    return {f: c / n for f, c in wins.items()}


def contributions(res: dict, kb: E.KB, fluid: str) -> dict:
    """Points each criterion adds to a fluid's base score (sums to its base score)."""
    w, wsum = res["weights"], res["wsum"]
    return {c: w[c] * kb.scores[fluid][c] / wsum / 5 * 100 for c in kb.criteria}
