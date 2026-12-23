"""PDF and Excel exports of one scenario result."""
from __future__ import annotations

import io
from datetime import date

import pandas as pd
from reportlab.lib import colors
from reportlab.lib.pagesizes import A4
from reportlab.lib.styles import getSampleStyleSheet, ParagraphStyle
from reportlab.lib.units import mm
from reportlab.platypus import SimpleDocTemplate, Paragraph, Spacer, Table, TableStyle

import engine as E


def scenario_rows(s, kb):
    probs = [kb.options["problem"][p]["label"] for p in E.PROBLEM_KEYS if s["problems"].get(p)]
    return [
        ["Formation", kb.options["formation"][s["formation"]]["label"]],
        ["Shale CEC / MBT", f"{s['cec']:g} meq/100 g"],
        ["Bottom-hole temperature", f"{s['bht']:g} C ({s['bht'] * 9 / 5 + 32:.0f} F)"],
        ["Mud weight", f"{s['mw']:.2f} SG ({s['mw'] * 8.345:.1f} ppg)"],
        ["Well profile", kb.options["profile"][s["profile"]]["label"]],
        ["Max inclination through shale", f"{E.inc_of(s):.0f} deg"],
        ["Location & regulation", kb.options["env"][s["env"]]["label"]],
        ["Money available", ["High budget", "Normal budget", "Low budget"][int(s["budget"])]],
        ["Expected problems", ", ".join(probs) or "None selected"],
    ]


def _table(data, widths, head=True):
    t = Table(data, colWidths=widths, repeatRows=1 if head else 0)
    st = [("FONT", (0, 0), (-1, -1), "Helvetica", 8.5), ("VALIGN", (0, 0), (-1, -1), "TOP"),
          ("GRID", (0, 0), (-1, -1), 0.3, colors.HexColor("#c9d1d0")),
          ("LEFTPADDING", (0, 0), (-1, -1), 4), ("RIGHTPADDING", (0, 0), (-1, -1), 4)]
    if head:
        st += [("BACKGROUND", (0, 0), (-1, 0), colors.HexColor("#16222b")), ("TEXTCOLOR", (0, 0), (-1, 0), colors.white),
               ("FONT", (0, 0), (-1, 0), "Helvetica-Bold", 8.5)]
    t.setStyle(TableStyle(st))
    return t


def make_pdf(s, kb, result=None) -> bytes:
    result = result or E.evaluate(s, kb)
    ex = E.explain(result, kb)
    stab = E.sensitivity(s, kb, n=300, include_niche=result.get("include_niche", False))
    top = result["ranking"][0]["fluid"]
    ss = getSampleStyleSheet()
    body = ParagraphStyle("b", parent=ss["BodyText"], fontSize=9, leading=12)
    cell = ParagraphStyle("c", parent=body, fontSize=8.5, leading=10.5)
    h2 = ParagraphStyle("h2", parent=ss["Heading2"], fontSize=12, spaceBefore=8, spaceAfter=4)
    P = lambda t, st=cell: Paragraph(str(t), st)

    buf = io.BytesIO()
    doc = SimpleDocTemplate(buf, pagesize=A4, leftMargin=16 * mm, rightMargin=16 * mm, topMargin=14 * mm, bottomMargin=14 * mm,
                            title="Drilling fluid recommendation")
    W = doc.width
    els = [Paragraph("Drilling fluid recommendation", ss["Title"]),
           Paragraph(f"HPWBM Mud Selector · METU PETE 490 · {date.today():%d %B %Y}", body), Spacer(1, 6)]

    els += [Paragraph("Scenario", h2), _table([[P(a), P(b)] for a, b in scenario_rows(s, kb)], [W * 0.32, W * 0.68], head=False)]

    els.append(Paragraph("Ranking", h2))
    rows = [["#", "Fluid", "Score", "Before penalties", "Verdict"]]
    for i, r in enumerate(result["ranking"], 1):
        rows.append([str(i), P(kb.fluids[r["fluid"]]["name"]), f"{r['score']:.0f}", f"{r['base']:.0f}", P(r["verdict"])])
    els.append(_table(rows, [W * 0.06, W * 0.34, W * 0.14, W * 0.18, W * 0.28]))

    drivers = ", ".join(f"{kb.criteria[c]['label']} (+{v:.1f})" for c, v in ex["drivers"]) or "none"
    against = ", ".join(f"{kb.criteria[c]['label']} ({v:.1f})" for c, v in ex["against"]) or "none"
    els += [Paragraph("Why this recommendation", h2),
            Paragraph(f"<b>{kb.fluids[top]['name']}</b> leads <b>{kb.fluids[ex['runner_up']]['name']}</b>. "
                      f"Criteria in its favour (score points): {drivers}. Criteria against it: {against}. "
                      f"It stays first in <b>{stab[top] * 100:.0f}%</b> of 300 runs with every weight varied by +/-50%.", body)]

    flags = result["ranking"][0]["flags"]
    if flags:
        els.append(Paragraph(f"Constraint check for {kb.fluids[top]['name']}", h2))
        els.append(_table([["Level", "Finding", "Source"]] + [[f["level"].upper(), P(f["message"]), P(f["source"])] for f in flags],
                          [W * 0.1, W * 0.68, W * 0.22]))

    els.append(Paragraph(f"Mud guide: {kb.fluids[top]['name']}", h2))
    g = E.guide_for(s, top, kb)
    els.append(_table([["Component", "What to use", "Source"]] + [[P(("+ " if r["added"] else "") + r["component"]), P(r["recommendation"]), P(r["source"])] for r in g],
                      [W * 0.22, W * 0.56, W * 0.22]))
    t = E.targets_for(s, top, kb)
    if t:
        els.append(Paragraph("Property targets & lab tests", h2))
        els.append(_table([["Target", "Property", "Source"]] + [[P(r["value"]), P(r["property"]), P(r["source"])] for r in t],
                          [W * 0.18, W * 0.6, W * 0.22]))

    els.append(Paragraph("Closest field cases", h2))
    els.append(_table([["Similarity", "Case", "Outcome"]] + [[f"{v}%", P(f"{c['title']} ({c['source']})"), P(c["outcome"])] for c, v in E.similar_cases(s, kb)],
                      [W * 0.12, W * 0.38, W * 0.5]))
    els += [Spacer(1, 8), Paragraph("Rows marked + were added because of the scenario inputs. Decision support for research purposes: "
                                    "confirm every recommendation with laboratory tests on offset cuttings.", body)]
    doc.build(els)
    return buf.getvalue()


def make_xlsx(s, kb, result=None) -> bytes:
    result = result or E.evaluate(s, kb)
    top = result["ranking"][0]["fluid"]
    buf = io.BytesIO()
    with pd.ExcelWriter(buf, engine="openpyxl") as xw:
        pd.DataFrame(scenario_rows(s, kb), columns=["Input", "Value"]).to_excel(xw, sheet_name="Scenario", index=False)
        pd.DataFrame([{"Rank": i, "Fluid": kb.fluids[r["fluid"]]["name"], "Score": round(r["score"], 1), "Before penalties": round(r["base"], 1),
                       "Penalty factor": round(r["penalty"], 3), "Verdict": r["verdict"]} for i, r in enumerate(result["ranking"], 1)]).to_excel(xw, sheet_name="Ranking", index=False)
        pd.DataFrame([{"Criterion": kb.criteria[c]["label"], "Weight": w, **{kb.fluids[f]["name"]: kb.scores[f][c] for f in kb.fluids}}
                      for c, w in result["weights"].items()]).to_excel(xw, sheet_name="Decision matrix", index=False)
        pd.DataFrame([{"Fluid": kb.fluids[r["fluid"]]["name"], "Level": f["level"], "Finding": f["message"], "Penalty": f["penalty"], "Source": f["source"]}
                      for r in result["ranking"] for f in r["flags"]]).to_excel(xw, sheet_name="Constraint check", index=False)
        pd.DataFrame([{"Component": r["component"], "What to use": r["recommendation"], "Source": r["source"], "Added by scenario": r["added"]}
                      for r in E.guide_for(s, top, kb)]).to_excel(xw, sheet_name="Mud guide", index=False)
    return buf.getvalue()
