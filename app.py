"""HPWBM Mud Selector - Streamlit app.  Run:  streamlit run app.py"""
import os
import tempfile

import pandas as pd
import streamlit as st

import engine as E
import report as R
import sim as SM
import theme as TH

st.set_page_config(page_title="HPWBM Mud Selector", layout="wide", initial_sidebar_state="collapsed")
DEFAULT_KB = os.path.join(os.path.dirname(__file__), "data", "knowledge_base.xlsx")


# ------------------------------------------------------------------ data
@st.cache_data(show_spinner=False)
def _load(path, mtime):
    return E.load_kb(path)


def get_kb():
    up = st.session_state.get("kb_upload")
    if up is not None:
        tmp = os.path.join(tempfile.gettempdir(), "uploaded_kb.xlsx")
        with open(tmp, "wb") as fh:
            fh.write(up.getvalue())
        from openpyxl import load_workbook
        _names = load_workbook(tmp, read_only=True).sheetnames
        if "Papers" in _names and "Findings" in _names and "Fluids" not in _names:
            # the simple reference workbook: add its papers and findings to the built-in knowledge base
            import basic_kb
            merged = os.path.join(tempfile.gettempdir(), "merged_kb.xlsx")
            n_p, n_f, _probs = basic_kb.merge(tmp, DEFAULT_KB, merged)
            msg = f"Built-in knowledge base + {n_p} new papers and {n_f} new findings from {up.name}"
            if _probs:
                msg += f" (skipped: {'; '.join(_probs[:3])})"
            return E.load_kb(merged), msg
        return E.load_kb(tmp), f"Uploaded file: {up.name}"
    return _load(DEFAULT_KB, os.path.getmtime(DEFAULT_KB)), "Built-in knowledge base"


try:
    kb, kb_label = get_kb()
except Exception as e:  # a broken uploaded workbook should not kill the app
    st.error(f"Could not read the knowledge base: {e}")
    st.stop()

FL = kb.fluids
CR = kb.criteria
OPT = kb.options
fname = lambda f: FL[f]["name"]

st.markdown("""
<style>
.bar-row{display:grid;grid-template-columns:28px minmax(120px,190px) 1fr 52px 150px;gap:10px;align-items:center;
  padding:8px 10px;border:1px solid rgba(128,128,128,.25);border-radius:8px;margin-bottom:8px;border-left:6px solid var(--c)}

.bar-row b{font-size:1.02rem}.bar-row small{opacity:.7}
.bar{height:12px;border-radius:6px;background:rgba(128,128,128,.15);position:relative;overflow:hidden}
.bar i{position:absolute;left:0;top:0;bottom:0;background:var(--c);border-radius:6px}
.bar s{position:absolute;top:0;bottom:0;border-right:2px dashed rgba(128,128,128,.8)}
.pill{font-size:.78rem;font-weight:600;border:1px solid currentColor;border-radius:999px;padding:2px 8px;text-align:center}
.v-Recommended{color:#2f8a4c}.v-Close{color:#0b6e74}.v-Viable{color:#b7791f}.v-Not{color:#7a8a90}.v-Outside{color:#c0392b}
.flag{display:grid;grid-template-columns:22px 1fr;gap:8px;margin-bottom:6px}
.ic{width:20px;height:20px;border-radius:50%;color:#fff;font:700 12px monospace;display:grid;place-items:center}
.ic.ok{background:#2f8a4c}.ic.warn{background:#b7791f}.ic.fail{background:#c0392b}.ic.info{background:#4a6fa5}
.src{font-family:monospace;font-size:.75rem;opacity:.7}
.wrow{display:grid;grid-template-columns:190px 1fr 40px;gap:10px;align-items:center;font-size:.9rem;margin-bottom:4px}
.wrow .bar i{background:#0b6e74}
</style>""", unsafe_allow_html=True)

st.markdown(f"<style>{TH.css()}{TH.global_css()}</style>", unsafe_allow_html=True)


# ------------------------------------------------------------------ scenario state
SYNC_KEYS = ["formation", "cec", "bht", "mw", "profile", "inc", "ff", "tq", "env"] + ["p_" + p for p in E.PROBLEM_KEYS]
BUDGETS = ["High budget", "Normal budget", "Low budget"]  # index = pressure on cost (0 relaxed, 2 tight)


def _mirror(key):
    """The sidebar and the Simulator share one scenario: when one input changes, its twin follows."""
    ss = st.session_state
    if key.startswith("sx_"):
        base = key[3:]
        ss[base] = BUDGETS[int(ss[key])] if base == "budget" else ss[key]
    else:
        ss["sx_" + key] = BUDGETS.index(ss[key]) if key == "budget" else ss[key]


def _copy_to_sx():
    for k in SYNC_KEYS + ["budget"]:
        _mirror(k)


def apply_case(case):
    sc = case["scenario"]
    for k in ("formation", "profile", "env"):
        st.session_state[k] = sc[k]
    st.session_state["cec"] = int(sc["cec"])
    st.session_state["bht"] = int(sc["bht"])
    st.session_state["mw"] = float(sc["mw"])
    st.session_state["inc"] = int(round(E.inc_of(sc)))
    st.session_state["ff"] = sc.get("ff")
    st.session_state["tq"] = sc.get("tq")
    st.session_state["budget"] = BUDGETS[int(sc["budget"])]
    for p in E.PROBLEM_KEYS:
        st.session_state["p_" + p] = bool(sc["problems"][p])
    _copy_to_sx()


def apply_case_sx(case):
    apply_case(case)      # one shared scenario: loading a case in the Simulator also fills the sidebar


def case_label(c):
    sc = c["scenario"]
    ok = "×" if c.get("result") == "failure" else "✓"
    fl = "/".join(FL[f]["name"].split(" (")[0] for f in c["field_fluid"] if f in FL)
    form = OPT["formation"][sc["formation"]]["label"].split(" (")[0].split(" / ")[0]
    return f"{c['id']} {ok} {form[:26]} · {sc['bht']:.0f}°C · {sc['mw']:.2f} SG · {fl}"


def filtered_cases():
    """Field cases that pass the filters in the settings at the top (empty filter = all)."""
    f_form = st.session_state.get("cf_formation", [])
    f_env = st.session_state.get("cf_env", [])
    f_fl = st.session_state.get("cf_fluid", [])
    f_res = st.session_state.get("cf_result", "All")
    q = st.session_state.get("cf_text", "").strip().lower()
    t0, t1 = st.session_state.get("cf_bht", (0, 300))
    out = []
    for c in kb.cases:
        sc = c["scenario"]
        if f_form and sc["formation"] not in f_form: continue
        if f_env and sc["env"] not in f_env: continue
        if f_fl and not set(f_fl) & set(c["field_fluid"]): continue
        if f_res == "Success" and c.get("result") == "failure": continue
        if f_res == "Failure" and c.get("result") != "failure": continue
        if not (t0 <= sc["bht"] <= t1): continue
        if q and q not in " ".join(str(c.get(k, "")) for k in ("id", "title", "source", "where", "outcome", "constraints")).lower(): continue
        out.append(c)
    return out


def on_profile_change(pkey="profile"):
    """Choosing a profile sets a typical inclination; the slider can be moved afterwards."""
    pre = "sx_" if pkey.startswith("sx_") else ""
    st.session_state[pre + "inc"] = int(E.DEFAULT_INC.get(st.session_state[pkey], 30.0))
    _mirror(pkey)
    _mirror(pre + "inc")


def on_case_pick():
    pick = st.session_state["case_pick"]
    for c in kb.cases:
        if case_label(c) == pick:
            apply_case(c)


def on_case_pick_sx():
    pick = st.session_state["sx_case_pick"]
    for c in kb.cases:
        if case_label(c) == pick:
            apply_case_sx(c)


if "formation" not in st.session_state:
    apply_case(next((c for c in kb.cases if c["id"] == "s5"), kb.cases[0]))

st.markdown('<div class="ttl0">Mud Selector</div>', unsafe_allow_html=True)
_fc = filtered_cases()
FMT_F = lambda k: OPT["formation"][k]["label"]
with st.container(border=True):
    a1, a2, a3, a4, a5 = st.columns([1.5, 1.5, 1.5, 1.4, 1.3], gap="medium")
    with a1:
        st.selectbox(f"Load a field case ({len(_fc)} of {len(kb.cases)})", ["-"] + [case_label(c) for c in _fc],
                     key="case_pick", on_change=on_case_pick,
                     help="Loads the conditions of a published well. ✓ = the fluid worked, × = it failed. Change any input afterwards.")
    with a2:
        st.selectbox("Formation", list(OPT["formation"]), key="formation", on_change=_mirror, args=("formation",), format_func=FMT_F,
                     help="\n\n".join(f"**{v['label']}**: {v['description']}" for v in OPT["formation"].values()))
    with a3:
        st.selectbox("Location & regulation", list(OPT["env"]), key="env", on_change=_mirror, args=("env",), format_func=lambda k: OPT["env"][k]["label"])
    with a4:
        st.selectbox("Well profile", list(OPT["profile"]), key="profile", format_func=lambda k: OPT["profile"][k]["label"], on_change=on_profile_change,
                     help="Choosing a profile sets a typical angle (vertical 0°, deviated 30°, horizontal/ERD 85°). Move the angle slider afterwards if your well differs.")
    with a5:
        st.radio("Money available", BUDGETS, key="budget", on_change=_mirror, args=("budget",), horizontal=False)
    if st.session_state.get("case_pick", "-") != "-":
        _c = next((c for c in kb.cases if case_label(c) == st.session_state["case_pick"]), None)
        if _c:
            st.caption(f"{_c['title']} · {_c['source']}")
    b1, b2, b3, b4 = st.columns(4, gap="medium")
    with b1:
        st.slider("Shale CEC / MBT (meq/100 g)", 0, 40, key="cec", on_change=_mirror, args=("cec",), help="From the methylene blue test on offset cuttings. Above about 18 is highly reactive (IPTC-21379).")
    with b2:
        st.slider(f"Bottom-hole temperature (°C) = {st.session_state['bht'] * 9 / 5 + 32:.0f} °F", 40, 230, step=5, key="bht", on_change=_mirror, args=("bht",), help="HPWBM field cases reach 180 °C (SPE-214829).")
    with b3:
        st.slider(f"Mud weight (SG) = {st.session_state['mw'] * 8.345:.1f} ppg", 1.00, 2.50, step=0.01, key="mw", on_change=_mirror, args=("mw",), help="Heaviest HPWBM field case: 2.35 SG (SPE-214829).")
    with b4:
        st.slider("Max inclination through the problem shale (°)", 0, 90, key="inc", on_change=_mirror, args=("inc",),
                  help="Shale stability gets worse with angle: no severe problems below ~30°, manageable to 45°, difficult at 45-60° (SPE-229650). "
                       "Nasr field drills WBM only below 35° (SPE-197770). Lubricity counts more from about 20°; hole cleaning and barite sag from about 30° "
                       "(worst sag at 45-65°, PetroWiki).")
    st.markdown('<div class="k">Expected problems</div>', unsafe_allow_html=True)
    _pk = list(E.PROBLEM_KEYS)
    for _row in (_pk[:4], _pk[4:]):
        for col, p in zip(st.columns(4, gap="small"), _row):
            with col:
                st.checkbox(OPT["problem"][p]["label"], key="p_" + p, on_change=_mirror, args=("p_" + p,))
    x1, x2 = st.columns(2, gap="medium")
    with x1:
        with st.expander("Torque & friction (optional)"):
            st.number_input("Highest friction factor your torque-and-drag model allows", min_value=0.05, max_value=0.60, value=None, step=0.01, format="%.2f",
                            key="ff", on_change=_mirror, args=("ff",), placeholder="not entered",
                            help="Run your torque-and-drag model and find the highest open-hole friction factor at which the well can still be drilled. "
                                 "A low value (below 0.20) means the fluid must lubricate well. Plain WBM is planned at 0.25-0.40, lubricated HPWBM and OBM/SBM at about 0.10-0.25.")
            st.number_input("Predicted peak torque (% of make-up torque)", min_value=0, max_value=150, value=None, step=5,
                            key="tq", on_change=_mirror, args=("tq",), placeholder="not entered",
                            help="Predicted torque at TD with a water-based friction factor (about 0.30), divided by the make-up torque of the weakest connection. "
                                 "A WBM well at 80% had severe stick-slip and stuck pipe (SPE-197770).")
            st.caption("Leave both empty if you have no torque-and-drag model yet. The angle alone already raises the lubricity weight.")
    with x2:
        with st.expander("Field-case filters, settings and knowledge base"):
            st.multiselect("Formation", list(OPT["formation"]), key="cf_formation", format_func=FMT_F)
            st.multiselect("Location", list(OPT["env"]), key="cf_env", format_func=lambda k: OPT["env"][k]["label"])
            st.multiselect("Fluid used in the field", list(FL), key="cf_fluid", format_func=fname)
            st.radio("Outcome", ["All", "Success", "Failure"], key="cf_result", horizontal=True)
            st.slider("Temperature range (°C)", 0, 300, (0, 300), step=5, key="cf_bht")
            st.text_input("Search title, source, outcome", key="cf_text")
            st.checkbox("Include niche systems (Al-complex HPWBM)", key="incl_niche",
                        help="Aluminium-complex HPWBM is rarely used in the field and its scores are mostly estimates, so it is not ranked by default. "
                             "Tick this to see where it would stand.")
            learn = st.toggle("Explain as I go", value=True, help="Shows short explanations for engineers new to fluid selection.")
            st.file_uploader("Upload the simple references workbook (or an edited full knowledge_base.xlsx)", type=["xlsx"], key="kb_upload")
            st.caption(kb_label)

S = {
    "formation": st.session_state["formation"], "cec": float(st.session_state["cec"]), "bht": float(st.session_state["bht"]),
    "mw": round(float(st.session_state["mw"]), 2), "profile": st.session_state["profile"], "env": st.session_state["env"],
    "inc": float(st.session_state["inc"]),
    "ff": None if st.session_state.get("ff") is None else float(st.session_state["ff"]),
    "tq": None if st.session_state.get("tq") is None else float(st.session_state["tq"]),
    "budget": BUDGETS.index(st.session_state["budget"]),
    "problems": {p: bool(st.session_state["p_" + p]) for p in E.PROBLEM_KEYS},
}

# ------------------------------------------------------------------ header
problems = E.validate_kb(kb)
if problems:
    st.error("The knowledge base has problems. Fix them in the Excel file:\n\n" + "\n".join(f"- {p}" for p in problems))

INCL = bool(st.session_state.get("incl_niche", False))
FLR = E.ranked_fluids(kb, INCL)          # fluids that take part in the ranking
res = E.evaluate(S, kb, include_niche=INCL)
rank = res["ranking"]
top = rank[0]["fluid"]
ex = E.explain(res, kb)
stab = E.sensitivity(S, kb, n=500, include_niche=INCL)

_form = OPT["formation"].get(S["formation"], {}).get("label", S["formation"]).split(" (")[0].split(",")[0][:36]

tab_sel, tab_sim, tab_mx, tab_how, tab_learn, tab_ev = st.tabs(
    ["Mud selector", "Simulator", "Scenario matrix & validation", "How the score works", "Learn", "Evidence base"])


def vclass(v):
    return "v-" + v.split(" ")[0]


# ------------------------------------------------------------------ tab 1
with tab_sel:
    _lead = rank[0]["score"] - rank[1]["score"]
    CW, CV, CR_ = st.columns([2, 4, 6], gap="large")
    with CW:
        st.markdown('<div class="k">The well</div>' + TH.well_svg(S["inc"], S["mw"], S["bht"], _form), unsafe_allow_html=True)
    with CV:
        drivers = ", ".join(CR[c]["label"].lower() for c, _ in ex["drivers"]) or "no single criterion"
        against = ", ".join(CR[c]["label"].lower() for c, _ in ex["against"])
        why = f"Ahead of {fname(ex['runner_up'])} on {drivers}."
        if against:
            why += f" Weaker on {against}."
        if ex["penalty_gap"] < -0.5:
            why += " Runner-up carries heavier limit penalties."
        _top_flags = [f for f in next(r for r in rank if r["fluid"] == top)["flags"] if f["level"] in ("warn", "fail", "info")][:3]
        _sym = {"warn": ("▲", "var(--sx-warn)"), "fail": ("×", "var(--sx-fail)"), "info": ("●", "var(--sx-info)")}
        _watch = "".join(f'<div class="rl"><span style="color:{_sym[f["level"]][1]}">{_sym[f["level"]][0]}</span><span>{f["message"]}</span></div>' for f in _top_flags) \
            or '<div class="rl"><span style="color:var(--sx-ok)">✓</span><span>No limits triggered in this scenario.</span></div>'
        st.markdown(f'''<div class="verdict"><div class="k">Best fit</div><h2>{fname(top)}</h2>
<div class="num"><b>{rank[0]["score"]:.0f}</b><span>of 100 · {_lead:+.0f} ahead · first in {stab[top] * 100:.0f}% of runs</span></div>
<div class="note">{why}</div><div class="k" style="margin-top:10px">Limits</div>{_watch}</div>''', unsafe_allow_html=True)
        _w = res["weights"]
        if rank[0]["worst"] == "fail":
            st.error("Every fluid is outside the range proven in the field for this scenario. The first one is only the least bad: plan lab tests, or treat this as a design problem.")
        if not INCL:
            _pk = [p for p in E.niche_peek(S, kb) if p["rank"] <= 2]
            if _pk:
                st.caption(f"Not ranked: {fname(_pk[0]['fluid'])} (niche) would be #{_pk[0]['rank']} here, {_pk[0]['score']:.0f}. Tick 'Include niche systems' under Settings.")
        if stab[top] < 0.7:
            st.warning(f"Close call: {fname(top)} wins only {stab[top] * 100:.0f}% of the weight variations. Treat the top two as equal and decide with lab tests.")
    with CR_:
        st.markdown('<div class="k">Ranking</div>', unsafe_allow_html=True)
        html = ""
        for i, r in enumerate(rank, 1):
            f = r["fluid"]
            html += (f'<div class="bar-row {"top" if i == 1 else ""}"><b>{i}</b>'
                     f'<div class="nm"><b>{fname(f)}</b></div>'
                     f'<div class="bar"><i style="width:{r["score"]:.1f}%"></i><s style="left:{r["base"]:.1f}%"></s></div>'
                     f'<b>{r["score"]:.0f}</b><span class="pill {vclass(r["verdict"])}">{r["verdict"]}</span></div>')
        st.markdown(html, unsafe_allow_html=True)
        if learn:
            st.caption("Bar = final score, dashed line = score before penalties.")

    pick = st.radio("Details for", [r["fluid"] for r in rank], format_func=fname, horizontal=True, key="detail_fluid")
    t_lim, t_guide, t_tgt, t_chk = st.tabs(["Limits and cases", "Mud guide", "Lab targets", "Property check"])
    with t_lim:
        st.caption(f"Angle {S['inc']:.0f}°: lubricity weight {res['weights']['lub']:.1f}, hole cleaning & sag {res['weights']['clean']:.1f} (1.0 = normal; hole cleaning counts above about 30°)."
                   + ("" if S["ff"] is None and S["tq"] is None else f" Friction limit {S['ff'] if S['ff'] is not None else '-'}, torque {S['tq'] if S['tq'] is not None else '-'}%."))
        st.markdown('<div class="k">Limits</div>', unsafe_allow_html=True)
        flags = next(r for r in rank if r["fluid"] == pick)["flags"]
        sym = {"ok": "✓", "warn": "!", "fail": "×", "info": "i"}
        if flags:
            st.markdown("".join(f'<div class="flag"><span class="ic {f["level"]}">{sym.get(f["level"], "?")}</span><div>{f["message"]} '
                                f'<span class="src">{f["source"]}{" · ×" + format(f["penalty"], ".2f") if f["penalty"] < 1 else ""}</span></div></div>'
                                for f in flags), unsafe_allow_html=True)
        else:
            st.success("No limits triggered for this fluid in this scenario.")
        st.markdown('<div class="k" style="margin-top:14px">Closest field cases</div>', unsafe_allow_html=True)
        for c, v in E.similar_cases(S, kb):
            st.markdown(f"**{v}%** · {c['title']} <span class='src'>{c['source']}</span><br><small>{c['outcome']}</small>", unsafe_allow_html=True)
    with t_guide:
        st.caption(f"{fname(pick)}. Rows marked + were added because of your inputs.")
        g = E.guide_for(S, pick, kb)
        _gd = pd.DataFrame([{"Component": ("+ " if r["added"] else "") + r["component"], "What to use": r["recommendation"], "Source": r["source"]} for r in g])
        st.table(_gd.set_index("Component"))
    with t_tgt:
        t = E.targets_for(S, pick, kb)
        st.table(pd.DataFrame([{"Target": r["value"], "Property / test": r["property"], "Source": r["source"]} for r in t]).set_index("Target"))

    with t_chk:
      _rng = [r for r in kb.prop_ranges if r["fluid"] == pick]
      if not _rng:
        st.caption(f"No typical ranges for {fname(pick)}.")
      else:
        st.caption("Type your measured values in the last column. Ranges are guidance from a 1998 industry manual, not specifications.")
        _mw_ppg = round(S["mw"] * 8.345, 2)
        _df = pd.DataFrame([{"Property": r["property"], "Unit": r["unit"], "Typical from": r["min"], "Typical to": r["max"],
                             "Your value": (_mw_ppg if r["property"] == "Mud weight" else None), "Note": r["note"], "Source": r["source"]} for r in _rng])
        _ed = st.data_editor(_df, key=f"pc_{pick}_{_mw_ppg}", hide_index=True, width="stretch",
                             disabled=["Property", "Unit", "Typical from", "Typical to", "Note", "Source"],
                             column_config={"Your value": st.column_config.NumberColumn("Your value", format="%g")})
        _chk = E.property_check(kb, pick, {r["Property"]: (None if pd.isna(r["Your value"]) else float(r["Your value"])) for _, r in _ed.iterrows()})
        _bad = [c for c in _chk if c["status"] in ("low", "high")]
        _ok = [c for c in _chk if c["status"] == "in"]
        if _bad:
            st.markdown("".join(f'<div class="rl"><span style="color:var(--sx-warn)">▲</span><span><b>{c["property"]}</b> is {"below" if c["status"] == "low" else "above"} the typical range: '
                                f'{c["value"]:g} {c["unit"]} against {c["min"]:g} to {c["max"]:g}. {c["note"]}</span></div>' for c in _bad), unsafe_allow_html=True)
        elif _ok:
            st.markdown(f'<div class="rl"><span style="color:var(--sx-ok)">✓</span><span>All {len(_ok)} values you entered are inside the typical ranges.</span></div>', unsafe_allow_html=True)

    st.divider()
    d1, d2, _ = st.columns([1, 1, 2])
    d1.download_button("Download PDF report", R.make_pdf(S, kb, res), "mud_recommendation.pdf", "application/pdf", width="stretch")
    d2.download_button("Download Excel report", R.make_xlsx(S, kb, res), "mud_recommendation.xlsx",
                       "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet", width="stretch")


# ------------------------------------------------------------------ simulator tab
SX_PROBLEMS = E.PROBLEM_KEYS


def _sx_sync():
    st.session_state["sx_formation"] = S["formation"]
    st.session_state["sx_profile"] = S["profile"]
    st.session_state["sx_env"] = S["env"]
    st.session_state["sx_cec"] = int(S["cec"])
    st.session_state["sx_bht"] = int(S["bht"])
    st.session_state["sx_mw"] = float(S["mw"])
    st.session_state["sx_inc"] = int(S["inc"])
    st.session_state["sx_ff"] = S["ff"]
    st.session_state["sx_tq"] = S["tq"]
    st.session_state["sx_budget"] = S["budget"]
    for p in SX_PROBLEMS:
        st.session_state["sx_p_" + p] = bool(S["problems"][p])


def _reset_mults():
    for c in CR:
        st.session_state["mult_" + c] = 1.0


def _reset_scores():
    st.session_state["score_ver"] = st.session_state.get("score_ver", 0) + 1


if "sx_bht" not in st.session_state:
    _sx_sync()

with tab_sim:
    n_dp = len(kb.datapoints)
    st.markdown(f'<div class="sx-ev"><span><b>{int((kb.sources["type"] != "estimate").sum())}</b> sources</span><span><b>{n_dp}</b> data points</span>'
                f'<span><b>{len(kb.cases)}</b> field cases</span><span><b>{len(kb.constraints)}</b> constraints</span>'
                f'<span><b>{len(kb.weight_rules)}</b> weight rules</span><span>every number below comes from the knowledge base</span></div>',
                unsafe_allow_html=True)

    left, right = st.columns([5, 8], gap="large")

    # ---------------- left: inputs (A)
    with left:
        st.markdown('<div class="sx-h">What-if</div>', unsafe_allow_html=True)
        st.caption("The simulator uses the well set at the top of the page. Here you change what counts more (weights) or the scores themselves, and watch the ranking move on the right.")

        with st.expander("Weights (what counts more)"):
            base_w = E.weights(S, kb)
            st.caption("Multiplier on the weight the rules give for this scenario (shown in brackets). 0 removes a criterion. "
                       "A criterion whose weight is 0 here (hole cleaning & sag below 30°) cannot be raised by the multiplier: change the angle or mud weight instead.")
            for c in CR:
                st.session_state.setdefault("mult_" + c, 1.0)
                st.slider(f"{CR[c]['label']}  [{base_w[c]:.1f}]", 0.0, 3.0, step=0.1, key="mult_" + c, help=CR[c]["description"])
            st.button("Reset weights", on_click=_reset_mults)

        with st.expander("Scores (what-if, 0 to 5)"):
            st.caption("Knowledge-base scores are literature-based; edited values are your own what-if.")
            base_df = pd.DataFrame({fname(f): {CR[c]["label"]: kb.scores[f][c] for c in CR} for f in FL})
            edited = st.data_editor(base_df, key=f"score_ed_{st.session_state.get('score_ver', 0)}", width="stretch",
                                    column_config={fname(f): st.column_config.NumberColumn(fname(f), min_value=0.0, max_value=5.0, step=0.5) for f in FL})
            st.button("Reset scores", on_click=_reset_scores)

    mults = {c: float(st.session_state.get("mult_" + c, 1.0)) for c in CR}
    S2 = dict(S, problems=dict(S["problems"]))
    lab2c = {CR[c]["label"]: c for c in CR}
    name2f = {fname(f): f for f in FL}
    sc_over = {name2f[fn]: {lab2c[lb]: float(edited.loc[lb, fn]) for lb in edited.index} for fn in edited.columns}
    kb_sim = SM.kb_with_scores(kb, sc_over)
    n_sc = len(SM.scores_changed(kb, sc_over))
    n_mu = sum(abs(mults[c] - 1.0) > 1e-9 for c in CR)
    try:
        sres = SM.run(S2, kb_sim, mults, INCL)
    except ValueError:
        mults = {c: 1.0 for c in CR}
        sres = SM.run(S2, kb_sim, mults, INCL)
        st.error("All weights were zero; default weights are used instead.")
    srank = sres["ranking"]
    stop = srank[0]["fluid"]
    sstab = SM.stability(S2, kb_sim, mults, n=200, include_niche=INCL)
    lit_top = E.evaluate(S2, kb, include_niche=INCL)["ranking"][0]["fluid"]

    # ---------------- right: live results (A)
    with right:
        st.markdown(
            f'<div class="sx-kpis"><div class="sx-kpi win"><small>Recommended</small><b>{fname(stop)}</b><span>{FL[stop]["short_description"][:60]}</span></div>'
            f'<div class="sx-kpi"><small>Score</small><b>{srank[0]["score"]:.0f}<span> / 100</span></b></div>'
            f'<div class="sx-kpi"><small>Lead</small><b>{srank[0]["score"] - srank[1]["score"]:.0f}</b><span>over {fname(srank[1]["fluid"])}</span></div>'
            f'<div class="sx-kpi"><small>Stability</small><b>{sstab[stop] * 100:.0f}%</b><span>weights ±50%</span></div></div>', unsafe_allow_html=True)
        if n_sc or n_mu:
            st.warning(f"What-if active: {n_sc} edited score(s), {n_mu} weight multiplier(s). Not literature-backed."
                       + ("" if lit_top == stop else f" Literature-based first choice: {fname(lit_top)}."))
        html = '<div class="sx-card"><div class="sx-h">Live ranking</div>'
        for i, r in enumerate(srank, 1):
            f = r["fluid"]
            html += (f'<div class="sx-row {"top" if i == 1 else ""}" style="--c:{FL[f]["color"]}"><b>{i}</b><b>{fname(f)}</b>'
                     f'<div class="t"><i style="width:{r["score"]:.1f}%"></i><s style="left:{r["base"]:.1f}%"></s></div>'
                     f'<b>{r["score"]:.0f}</b><span class="sx-pill {r["verdict"].split(" ")[0]}">{r["verdict"]}</span></div>')
        html += '<div style="font-size:.76rem;color:var(--sx-muted);margin-top:8px">Bar = final score · dashed line = score before constraint penalties</div></div>'
        st.markdown(html, unsafe_allow_html=True)

        pick2 = st.radio("Constraints and evidence for", [r["fluid"] for r in srank], format_func=fname, horizontal=True, key="sx_pick")
        fl = next(r for r in srank if r["fluid"] == pick2)["flags"]
        h = '<div class="sx-card"><div class="sx-h">Constraint check</div>'
        h += "".join(f'<div class="sx-fl"><span class="d {x["level"]}"></span><div>{x["message"]} <em>{x["source"]}{" · ×" + format(x["penalty"], ".2f") if x["penalty"] < 1 else ""}</em></div></div>'
                     for x in fl) or '<div class="sx-fl"><span class="d ok"></span><div>No limits triggered for this fluid.</div></div>'
        st.markdown(h + "</div>", unsafe_allow_html=True)

        contrib = pd.DataFrame({CR[c]["label"]: [SM.contributions(sres, kb_sim, r["fluid"])[c] for r in srank] for c in CR},
                               index=[fname(r["fluid"]) for r in srank])
        st.markdown('<div class="sx-h">Where each score comes from (points per criterion)</div>', unsafe_allow_html=True)
        st.bar_chart(contrib, horizontal=True, height=230)

        with st.expander("Closest published cases"):
            for c, v in E.similar_cases(S2, kb, k=4):
                st.markdown(f"**{v}%** · {c['title']} <span class='src'>{c['source']}</span><br><small>{c['outcome']}</small>", unsafe_allow_html=True)

    # ---------------- full width: sweep (B)
    st.divider()
    st.markdown('<div class="sx-h">Parameter sweep</div>', unsafe_allow_html=True)
    sweep_opts = {"bht": "Bottom-hole temperature (°C)", "mw": "Mud weight (SG)", "cec": "Shale CEC / MBT",
                  "inc": "Max inclination (°)", "budget": "Money available (0 high budget, 1 normal, 2 low budget)",
                  "ff": "Friction-factor limit (lower = harder)", "tq": "Predicted torque (% of make-up)"}
    sweep_opts.update({"w_" + c: f"Weight multiplier - {CR[c]['label']}" for c in CR})   # no colon: the chart library reads "a:b" as a data type
    s1, s2 = st.columns([2, 3])
    sp = s1.selectbox("Parameter to vary", list(sweep_opts), format_func=lambda k: sweep_opts[k], key="sweep_param")
    if sp.startswith("w_"):
        lo_d, hi_d, step_d, unit = 0.0, 3.0, 0.25, "× multiplier"
    else:
        lo_d, hi_d, step_d, unit = SM.PARAMS[sp]
    rng = s2.slider(f"Range ({unit})", float(lo_d), float(hi_d), (float(lo_d), float(hi_d)), step=float(step_d), key=f"rng_{sp}")
    vals = SM.frange(rng[0], rng[1], float(step_d))
    if len(vals) < 2:
        st.info("Pick a wider range.")
    else:
        rows = SM.sweep(S2, kb_sim, sp, vals, mults, INCL)
        cdf = pd.DataFrame({fname(f): [r["score"][f] for r in rows] for f in FLR}, index=[r["value"] for r in rows])
        cdf.index.name = sweep_opts[sp]
        st.line_chart(cdf, color=[FL[f]["color"] for f in FLR], height=300)
        sps = SM.switch_points(rows)
        if sps:
            st.markdown("".join(f'<span class="sx-sw">{a:g} → {b:g}: {fname(fa)} → <b>{fname(fb)}</b></span>' for a, b, fa, fb in sps), unsafe_allow_html=True)
        else:
            st.markdown(f'<span class="sx-sw"><b>{fname(rows[0]["winner"])}</b> stays first over the whole range</span>', unsafe_allow_html=True)
        ev = [e for e in SM.limit_events(rows) if e["level"] != "ok"]
        if ev:
            with st.expander(f"Constraints that apply somewhere in this range ({len(ev)})"):
                st.dataframe(pd.DataFrame([{"Fluid": fname(e["fluid"]), "Level": e["level"], "From": e["first"], "To": e["last"], "Penalty ×": e["penalty"],
                                            "Note": e["message"], "Source": e["source"]} for e in ev]), hide_index=True, width="stretch")
        tbl = pd.DataFrame({"Value": [r["value"] for r in rows], "First": [fname(r["winner"]) for r in rows], "Lead over 2nd": [round(r["margin"], 1) for r in rows]})
        for f in FLR:
            tbl[fname(f)] = [round(r["score"][f], 1) for r in rows]
        with st.expander("Sweep table and download"):
            st.dataframe(tbl, hide_index=True, width="stretch")
            st.download_button("Download sweep (CSV)", tbl.to_csv(index=False), "sweep.csv", "text/csv")

    st.markdown('<div class="sx-h" style="margin-top:18px">Two-parameter map</div>', unsafe_allow_html=True)
    num_opts = {p: sweep_opts[p] for p in SM.PARAMS}
    g1, g2 = st.columns(2)
    p1 = g1.selectbox("Across", list(num_opts), format_func=lambda k: num_opts[k], key="map_p1", index=0)
    p2 = g2.selectbox("Down", [k for k in num_opts if k != p1], format_func=lambda k: num_opts[k], key="map_p2", index=1)

    def _vals(p, n):
        lo, hi, stp, _u = SM.PARAMS[p]
        return SM.frange(lo, hi, max(stp, (hi - lo) / n) if p != "budget" else 1)
    v1, v2 = _vals(p1, 12), _vals(p2, 8)
    grid = SM.sweep2d(S2, kb_sim, p1, v1, p2, v2, mults, INCL)
    gdf = pd.DataFrame([[f"{fname(f)} {sc:.0f}" for f, sc, _w in row] for row in grid], index=[f"{v:g}" for v in v2], columns=[f"{v:g}" for v in v1])
    gdf.index.name, gdf.columns.name = num_opts[p2], num_opts[p1]
    colors = pd.DataFrame([[f"background-color:{FL[f]['color']}33;color:{'#c0392b' if w == 'fail' else 'inherit'}" for f, sc, w in row] for row in grid],
                          index=gdf.index, columns=gdf.columns)
    st.dataframe(gdf.style.apply(lambda _d: colors, axis=None), width="stretch")
    st.caption("Colour = fluid that comes first. Red text = that fluid has a fail-level constraint there. Other inputs stay at the values in the left panel.")

# ------------------------------------------------------------------ tab 2
with tab_mx:
    st.subheader("Scenario matrix: formations, constraints and recommended mud")
    st.write("Each row is a drilling situation from a published case. The tool's recommendation is computed with the same engine and compared with the fluid the operator actually used. For a case where the field fluid failed, a match means the tool did not recommend that fluid first. This is the validation (back-test) of the matrix.")
    bt = E.backtest(kb, include_niche=INCL)
    n = len(bt)
    m1, m2, m3 = st.columns(3)
    m1.metric("First choice = field fluid", f"{sum(r['match'] == 'match' for r in bt)} / {n}")
    m2.metric("Field fluid ranked second", sum(r["match"] == "second" for r in bt))
    m3.metric("Misses", sum(r["match"] == "miss" for r in bt))
    st.dataframe(pd.DataFrame([{
        "Situation": r["title"], "Source": r["source"], "Key constraints": r["constraints"], "Problems": r["problems_text"],
        "Tool recommends": f"{fname(r['first']['fluid'])} ({r['first']['score']:.0f})",
        "Runner-up": f"{fname(r['second']['fluid'])} ({r['second']['score']:.0f})",
        "Field result": "✗ failed" if r.get("result") == "failure" else "✓ success",
        "Field outcome": r["outcome"], "Estimated inputs": r.get("estimated") or "-", "Match": {"match": "✓ match", "second": "~ 2nd", "miss": "× miss"}[r["match"]],
    } for r in bt]), hide_index=True, width="stretch", height=420)
    st.caption("To test a case in detail, pick it under 'Load a field case' at the top. To add a case, add a row to the Cases sheet.")

# ------------------------------------------------------------------ tab 3
with tab_how:
    st.subheader("How the score works")
    st.markdown(
        "1. Every criterion starts with **weight 1**, except hole cleaning & barite sag, which starts at **0** and is switched on by inclination above 30° and by heavy mud. "
        "Rules in the *WeightRules* sheet add weight depending on your inputs (angle, friction-factor limit and torque raise lubricity).\n"
        "2. Each fluid has a **1–5 score** per criterion (*Scores* sheet).\n"
        "3. **Score = Σ(weight × score) ÷ Σ weight**, scaled to 100.\n"
        "4. The score is multiplied by the **penalties** of any limits it breaks (*Constraints* sheet).\n"
        "5. **Stability**: the ranking is repeated 500 times with every weight varied by ±50%.")
    a, b = st.columns([1, 1.4])
    with a:
        st.markdown("**Weights for this scenario**")
        mx = max(res["weights"].values())
        st.markdown("".join(f'<div class="wrow"><span>{CR[c]["label"]}</span><div class="bar"><i style="width:{w / mx * 100:.0f}%"></i></div><b>{w:.1f}</b></div>'
                            for c, w in res["weights"].items()), unsafe_allow_html=True)
        fired = [r for r in kb.weight_rules if E.check(r["condition"], S)]
        with st.expander(f"{len(fired)} weight rules applied"):
            st.dataframe(pd.DataFrame([{"Condition": r["condition"], "Criterion": CR[r["criterion"]]["label"], "Adds": r["add"], "Why": r["why"]} for r in fired]),
                         hide_index=True, width="stretch")
        st.markdown("**Stability (share of first places)**")
        st.markdown("".join(f'<div class="wrow"><span>{fname(f)}</span><div class="bar"><i style="width:{v * 100:.0f}%;background:{FL[f]["color"]}"></i></div><b>{v * 100:.0f}%</b></div>'
                            for f, v in sorted(stab.items(), key=lambda t: -t[1])), unsafe_allow_html=True)
    with b:
        st.markdown("**Decision matrix (weights × scores)**")
        mtx = pd.DataFrame([{"Criterion": CR[c]["label"], "Weight": round(w, 2), **{fname(f): kb.scores[f][c] for f in FLR}} for c, w in res["weights"].items()])
        mtx.loc[len(mtx)] = {"Criterion": "Final score", "Weight": None, **{fname(r["fluid"]): round(r["score"], 1) for r in rank}}
        st.dataframe(mtx, hide_index=True, width="stretch")
        with st.expander("Why each fluid got its score (rationale and source)"):
            st.dataframe(pd.DataFrame([{"Fluid": fname(f), "Criterion": CR[c]["label"], "Score": kb.scores[f][c],
                                        "Rationale": kb.score_notes[(f, c)][0], "Source": kb.score_notes[(f, c)][1]} for f in FL for c in CR]),
                         hide_index=True, width="stretch")
        n_est = sum(1 for (f, c), (_, src) in kb.score_notes.items() if "ESTIMATE" in src)
        if n_est:
            st.info(f"{n_est} of {len(kb.score_notes)} scores are engineering judgement (marked ESTIMATE), not numbers read from a paper. Their reasoning is in the table above. Treat them as the least certain part of the ranking.")

# ------------------------------------------------------------------ tab 4
with tab_learn:
    st.subheader("Fluid families")
    for f, v in FL.items():
        st.markdown(f"**{v['name']}**{' (niche: not ranked unless you tick the box in the settings above)' if v.get('niche') else ''}: {v['short_description']}")
    st.subheader("What the criteria mean and how they are measured")
    st.dataframe(pd.DataFrame([{"Criterion": v["label"], "Meaning": v["description"], "Measured by": v["how_measured"]} for v in CR.values()]),
                 hide_index=True, width="stretch")
    st.subheader("Formations")
    for v in OPT["formation"].values():
        st.markdown(f"**{v['label']}**: {v['description']}")
    st.subheader("Glossary")
    st.dataframe(kb.glossary, hide_index=True, width="stretch")

# ------------------------------------------------------------------ tab 5
with tab_ev:
    st.subheader("Sources")
    st.dataframe(kb.sources, hide_index=True, width="stretch")
    st.subheader("Extracted data points")
    st.dataframe(kb.datapoints.astype({"page": str}) if "page" in kb.datapoints else kb.datapoints, hide_index=True, width="stretch")
    with open(DEFAULT_KB, "rb") as fh:
        st.download_button("Download the knowledge base (Excel)", fh.read(), "knowledge_base.xlsx",
                           "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet")
    st.caption("Edit the workbook, then upload it in the settings at the top to test your changes before replacing data/knowledge_base.xlsx in the repository.")


# ------------------------------------------------------------------ footer
st.markdown('<div class="foot"><span>Prepared by</span> <b>Gizem Erkanlı</b> <i></i> <b>İbrahim Can Sezer</b></div>', unsafe_allow_html=True)
