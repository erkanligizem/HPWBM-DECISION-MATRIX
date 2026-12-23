"""Simple reference workbook for people who only want to add papers and the numbers they report.

  python basic_kb.py export data/knowledge_base.xlsx references_basic.xlsx     make the simple workbook (Papers + Findings)
  python basic_kb.py merge  references_basic.xlsx data/knowledge_base.xlsx out.xlsx   add new papers/findings to the full knowledge base

The full knowledge base (scores, rules, limits) stays as it is: only the evidence lists (Sources, DataPoints) are touched.
The app also accepts the simple workbook in 'Use your own knowledge base': it merges it into the built-in one for that session.
"""
import sys
from copy import copy
from openpyxl import Workbook, load_workbook
from openpyxl.styles import Alignment, Border, Font, PatternFill, Side
from openpyxl.worksheet.datavalidation import DataValidation

NAVY, RED, PAPER = "1B3A6B", "C8202F", "F2EFE8"
TYPES = ["paper", "book", "thesis", "report", "patent", "web", "field data", "estimate"]
CHECKED = ["yes", "no"]
PAPERS = [("Paper ID", 16, "Short unique name, e.g. SPE-214829 or AUTHOR-2024"),
          ("Authors", 28, ""), ("Year", 8, ""), ("Title", 54, ""), ("Where published", 30, "Journal, conference or publisher"),
          ("Link or DOI", 30, "Optional"), ("Type", 12, "Pick from the list"),
          ("Well or lab setting", 30, "Field, country, or 'lab'"), ("Fluid(s)", 18, "wbm, lswbm, hp, hpht, obm, sobm or all"),
          ("What it shows", 60, "One or two sentences")]
FIND = [("Paper ID", 16, "Pick from the list (must exist in Papers)"), ("Fluid", 10, "Pick from the list"),
        ("What was measured", 38, "e.g. Linear swelling, API fluid loss, max BHT"), ("Value", 16, "Number or range, e.g. 8 or 7-15"),
        ("Unit", 14, ""), ("Conditions", 44, "Fluid, temperature, mud weight, formation"),
        ("Page or table", 14, "Where you found it"), ("Checked in original?", 14, "yes = you read it in the paper")]


def _head(ws, cols, row=1):
    thin = Side(style="thin", color="C4C0B6")
    for i, (name, width, hint) in enumerate(cols, 1):
        c = ws.cell(row, i, name)
        c.font = Font(bold=True, color="FFFFFF"); c.fill = PatternFill("solid", fgColor=NAVY)
        c.alignment = Alignment(wrap_text=True, vertical="center"); c.border = Border(bottom=thin)
        ws.column_dimensions[c.column_letter].width = width
        ws.cell(row + 1, i, hint).font = Font(italic=True, color="6D6B64", size=9)
        ws.cell(row + 1, i).fill = PatternFill("solid", fgColor=PAPER)
        ws.cell(row + 1, i).alignment = Alignment(wrap_text=True, vertical="top")
    ws.row_dimensions[1].height = 30; ws.row_dimensions[2].height = 38
    ws.freeze_panes = ws.cell(3, 2)


def export(adv_path, out_path):
    a = load_workbook(adv_path, data_only=True)
    wb = Workbook()
    st = wb.active; st.title = "Start here"
    lines = [("How to add a reference", True),
             ("1. Sheet 'Papers': one row per paper or book. Fill ID, authors, year, title. The rest is optional but helps.", False),
             ("2. Sheet 'Findings': one row per number you want to use from that paper. Pick the Paper ID from the list.", False),
             ("3. Mark 'Checked in original?' yes only if you read the number in the paper itself.", False),
             ("4. Save, then upload this file in the app (Settings > Use your own knowledge base) to see it in the Evidence tab,", False),
             ("   or run:  python basic_kb.py merge references_basic.xlsx data/knowledge_base.xlsx data/knowledge_base.xlsx", False),
             ("", False),
             ("Important: new papers and findings are evidence only. They do not change the recommendation by themselves.", True),
             ("Scores, weights and limits live in the full knowledge base: ask whoever maintains the model, or edit the full file.", False),
             ("", False),
             ("Türkçe özet: 'Papers' sayfasına makaleyi, 'Findings' sayfasına o makaleden aldığın sayıyı yaz. Paper ID'yi listeden seç.", False),
             ("Orijinalinde kendin gördüysen 'Checked' sütununa yes yaz. Yeni satırlar sadece kanıt listesine eklenir, öneriyi tek başına değiştirmez.", False)]
    for i, (t, b) in enumerate(lines, 1):
        c = st.cell(i, 1, t); c.font = Font(bold=b, size=12 if b else 11, color=NAVY if b else "23221F")
    st.column_dimensions["A"].width = 130

    ps = wb.create_sheet("Papers"); _head(ps, PAPERS)
    for r in a["Sources"].iter_rows(min_row=2, values_only=True):
        d = dict(zip([c.value for c in a["Sources"][1]], r))
        if not d.get("id"): continue
        ps.append([d["id"], d.get("authors"), int(d["year"]) if isinstance(d.get("year"), (int, float)) and d["year"] == d["year"] else None, d.get("title"),
                   d.get("venue"), None, d.get("type"), d.get("setting"), d.get("fluid"), d.get("key_numbers")])
    fs = wb.create_sheet("Findings"); _head(fs, FIND)
    for r in a["DataPoints"].iter_rows(min_row=2, values_only=True):
        d = dict(zip([c.value for c in a["DataPoints"][1]], r))
        if not d.get("source"): continue
        chk = "no" if "check" in str(d.get("status") or "") else "yes"
        fs.append([d["source"], d.get("fluid"), d.get("metric"), d.get("value"), d.get("unit"), d.get("conditions"), d.get("page"), chk])
    for ws in (ps, fs):
        for row in ws.iter_rows(min_row=3):
            for c in row: c.alignment = Alignment(wrap_text=True, vertical="top")

    ls = wb.create_sheet("Lists")
    ls["A1"], ls["B1"], ls["C1"], ls["D1"] = "Fluid key", "Fluid name", "Type", "Checked"
    for i, r in enumerate(a["Fluids"].iter_rows(min_row=2, values_only=True), 2):
        ls.cell(i, 1, r[0]); ls.cell(i, 2, r[1])
    for i, t in enumerate(TYPES, 2): ls.cell(i, 3, t)
    for i, t in enumerate(CHECKED, 2): ls.cell(i, 4, t)
    nf = a["Fluids"].max_row
    dv_t = DataValidation(type="list", formula1=f"=Lists!$C$2:$C${len(TYPES) + 1}", allow_blank=True); ps.add_data_validation(dv_t); dv_t.add("G3:G2000")
    dv_p = DataValidation(type="list", formula1="=Papers!$A$3:$A$2000", allow_blank=False, showErrorMessage=True,
                          errorTitle="Unknown paper", error="Add the paper to the Papers sheet first."); fs.add_data_validation(dv_p); dv_p.add("A3:A5000")
    dv_f = DataValidation(type="list", formula1=f"=Lists!$A$2:$A${nf}", allow_blank=True); fs.add_data_validation(dv_f); dv_f.add("B3:B5000")
    dv_c = DataValidation(type="list", formula1="=Lists!$D$2:$D$3", allow_blank=True); fs.add_data_validation(dv_c); dv_c.add("H3:H5000")
    wb.save(out_path)
    return len(a["Sources"]["A"]) - 1


def _rows(ws, first=3):
    hdr = [c.value for c in ws[1]]
    for r in ws.iter_rows(min_row=first, values_only=True):
        if any(v not in (None, "") for v in r):
            yield dict(zip(hdr, r))


def merge(basic_path, adv_path, out_path):
    b = load_workbook(basic_path, data_only=True); a = load_workbook(adv_path)
    src, dp = a["Sources"], a["DataPoints"]
    sh = [c.value for c in src[1]]; dh = [c.value for c in dp[1]]
    have = {str(src.cell(r, sh.index("id") + 1).value) for r in range(2, src.max_row + 1)}
    have_dp = {(str(dp.cell(r, dh.index("source") + 1).value), str(dp.cell(r, dh.index("metric") + 1).value), str(dp.cell(r, dh.index("value") + 1).value),
                str(dp.cell(r, dh.index("conditions") + 1).value or "")) for r in range(2, dp.max_row + 1)}
    n_p = n_f = 0; problems = []
    for d in _rows(b["Papers"]):
        pid = str(d.get("Paper ID") or "").strip()
        if not pid or pid in have: continue
        if not d.get("Title"): problems.append(f"{pid}: title is empty")
        extra = f" Link: {d['Link or DOI']}" if d.get("Link or DOI") else ""
        row = {"id": pid, "authors": d.get("Authors"), "year": d.get("Year"), "title": d.get("Title"), "venue": d.get("Where published"),
               "type": (d.get("Type") or "paper"), "setting": d.get("Well or lab setting"), "fluid": d.get("Fluid(s)"),
               "key_numbers": ((d.get("What it shows") or "") + extra).strip()}
        r = src.max_row + 1
        for k, v in row.items(): src.cell(r, sh.index(k) + 1, v)
        have.add(pid); n_p += 1
    for d in _rows(b["Findings"]):
        pid = str(d.get("Paper ID") or "").strip()
        if not pid: continue
        if pid not in have: problems.append(f"finding '{d.get('What was measured')}': paper {pid} is not in Papers"); continue
        key = (pid, str(d.get("What was measured")), str(d.get("Value")), str(d.get("Conditions") or ""))
        if key in have_dp: continue
        row = {"source": pid, "fluid": d.get("Fluid"), "metric": d.get("What was measured"), "value": d.get("Value"), "unit": d.get("Unit"),
               "conditions": d.get("Conditions"), "page": d.get("Page or table"),
               "status": "extracted" if str(d.get("Checked in original?") or "").lower() == "yes" else "extracted - check page"}
        r = dp.max_row + 1
        for k, v in row.items(): dp.cell(r, dh.index(k) + 1, v)
        have_dp.add(key); n_f += 1
    a.save(out_path)
    return n_p, n_f, problems


if __name__ == "__main__":
    if sys.argv[1] == "export":
        print("exported", export(sys.argv[2], sys.argv[3]), "papers")
    elif sys.argv[1] == "merge":
        p, f, pr = merge(sys.argv[2], sys.argv[3], sys.argv[4]); print(f"added {p} papers, {f} findings"); [print("  problem:", x) for x in pr]
