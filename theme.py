"""Look of the whole app: plain, matte, light, paper-like style in navy and red. Change the colours in PALETTE (nothing else needs to be touched).

Every value is a CSS colour. After changing PALETTE also change the same colours in .streamlit/config.toml
(primaryColor, backgroundColor, secondaryBackgroundColor, textColor): Streamlit reads that file for its own widgets.
Fluid bar colours live in the Fluids sheet of the knowledge base (column `color`).
"""
PALETTE = {
    "bg":       "#efece6",   # page background (warm paper)
    "accent":   "#c8202f",   # red: winner mark, active tab, slider
    "accent2":  "#1b3a6b",   # navy: titles, secondary highlights
    "ink":      "#1b3a6b",   # main text (navy)
    "muted":    "#66708a",   # secondary text
    "panel":    "#f8f6f1",   # card background
    "panel2":   "#e0dcd2",   # inset background, bar tracks
    "line":     "#c9c5bb",   # hairlines
    "glow":     "#e8e4da",   # winner row tint (no glow)
    "ok": "#3f7a56", "warn": "#a8741a", "fail": "#a33a30", "info": "#1b3a6b",
}
LIGHT = PALETTE
DARK = PALETTE   # one palette: the app does not switch with the system theme


def css() -> str:
    def block(d):
        return "".join(f"--sx-{k}:{v};" for k, v in d.items())
    return f"""
:root{{{block(LIGHT)}}}
.sx-card{{background:var(--sx-panel);border:1px solid var(--sx-line);border-radius:2px;padding:14px 16px;margin-bottom:12px}}
.sx-h{{font:600 .72rem/1 var(--font-mono,monospace);letter-spacing:.14em;text-transform:uppercase;color:var(--sx-muted);margin:0 0 10px}}
.sx-kpis{{display:grid;grid-template-columns:2fr 1fr 1fr 1fr;gap:10px;margin-bottom:12px}}
.sx-kpi{{background:var(--sx-panel);border:1px solid var(--sx-line);border-radius:2px;padding:12px 14px}}
.sx-kpi.win{{border-color:var(--sx-accent);box-shadow:0 0 0 4px var(--sx-glow)}}
.sx-kpi small{{display:block;font:600 .68rem/1 var(--font-mono,monospace);letter-spacing:.12em;text-transform:uppercase;color:var(--sx-muted);margin-bottom:6px}}
.sx-kpi b{{font-size:1.45rem;font-weight:600;color:var(--sx-ink)}}
.sx-kpi span{{font-size:.8rem;color:var(--sx-muted)}}
.sx-row{{display:grid;grid-template-columns:22px 130px 1fr 44px 120px;gap:10px;align-items:center;padding:7px 0;border-bottom:1px solid var(--sx-line)}}
.sx-row:last-child{{border-bottom:0}}
.sx-row .t{{height:10px;border-radius:6px;background:var(--sx-panel2);position:relative;overflow:hidden}}
.sx-row .t i{{position:absolute;inset:0 auto 0 0;border-radius:6px;background:var(--c)}}
.sx-row .t s{{position:absolute;top:-2px;bottom:-2px;border-right:2px dashed var(--sx-muted)}}
.sx-row.top{{background:linear-gradient(90deg,var(--sx-glow),transparent 60%);border-radius:0}}
.sx-pill{{font-size:.72rem;font-weight:600;border:1px solid currentColor;border-radius:999px;padding:2px 9px;text-align:center;white-space:nowrap}}
.sx-pill.Recommended{{color:var(--sx-ok)}}.sx-pill.Close{{color:var(--sx-accent2)}}.sx-pill.Viable{{color:var(--sx-warn)}}
.sx-pill.Not{{color:var(--sx-muted)}}.sx-pill.Outside{{color:var(--sx-fail)}}
.sx-fl{{display:grid;grid-template-columns:20px 1fr;gap:8px;margin:6px 0;font-size:.88rem;color:var(--sx-ink)}}
.sx-fl .d{{width:10px;height:10px;border-radius:50%;margin-top:5px}}
.sx-fl .d.ok{{background:var(--sx-ok)}}.sx-fl .d.warn{{background:var(--sx-warn)}}.sx-fl .d.fail{{background:var(--sx-fail)}}.sx-fl .d.info{{background:var(--sx-info)}}
.sx-fl em{{font:.72rem var(--font-mono,monospace);color:var(--sx-muted);font-style:normal}}
.sx-ev{{display:flex;gap:18px;flex-wrap:wrap;font-size:.8rem;color:var(--sx-muted);margin:2px 0 12px}}
.sx-ev b{{color:var(--sx-ink);font-weight:600}}
.sx-sw{{display:inline-block;background:var(--sx-panel2);border:1px solid var(--sx-line);border-radius:999px;padding:3px 10px;font-size:.8rem;margin:2px 6px 2px 0;color:var(--sx-ink)}}
@media (max-width:900px){{.sx-kpis{{grid-template-columns:1fr 1fr}}.sx-row{{grid-template-columns:20px 100px 1fr 40px}}.sx-row .sx-pill{{display:none}}}}
"""


def global_css() -> str:
    """Page-wide styling. Flat: no glow, no animation, no gradients, no shadows."""
    return """
:root{--sx-sans:'Segoe UI','Helvetica Neue',Helvetica,Arial,sans-serif;--sx-mono:ui-monospace,'SF Mono',Menlo,Consolas,monospace}
.stApp{background:var(--sx-bg);color:var(--sx-ink);font-family:var(--sx-sans)}
.stApp *{font-family:var(--sx-sans)}
.stApp [data-testid=stIconMaterial],.stApp .material-symbols-rounded,.stApp [class*=material-symbols],.stApp [data-testid=stExpanderToggleIcon] *{font-family:'Material Symbols Rounded','Material Symbols Outlined'!important}
[data-testid=stHeader]{background:transparent}
[data-testid=stToolbar],[data-testid=stDeployButton]{display:none}
.block-container{padding-top:.8rem;max-width:none;padding-left:2rem;padding-right:2rem}
h1,h2,h3,h4{color:var(--sx-ink)!important;font-weight:600!important;letter-spacing:0}
.stApp h2,.stApp h3{font-family:Georgia,'Times New Roman',serif}
h3{font-size:1.02rem!important;border-bottom:1px solid var(--sx-line);padding-bottom:6px;margin-top:.4rem}
[data-testid=stSidebar]{background:var(--sx-panel);border-right:1px solid var(--sx-line)}
.stTabs [data-baseweb=tab-list]{gap:0;border-bottom:1px solid var(--sx-line)}
.stTabs [data-baseweb=tab]{font-size:.86rem;padding:9px 16px;color:var(--sx-muted)}
.stTabs [aria-selected=true]{color:var(--sx-ink)!important;font-weight:600}
.stTabs [data-baseweb=tab-highlight]{background:var(--sx-accent)!important;height:3px}
[data-testid=stAlert]{border-radius:2px;border:1px solid var(--sx-line);background:var(--sx-panel)}
.stButton>button,.stDownloadButton>button{border-radius:2px;border:1px solid var(--sx-ink);background:var(--sx-panel);color:var(--sx-ink);font-weight:500}
.stButton>button:hover,.stDownloadButton>button:hover{background:var(--sx-ink);color:var(--sx-panel)}

[data-testid=stSidebar],[data-testid=stSidebarCollapsedControl],[data-testid=stSidebarCollapseButton]{display:none}
[data-testid=stVerticalBlockBorderWrapper]{border-radius:2px!important;border-color:var(--sx-line)!important;background:var(--sx-panel)}
.ttl0{font-family:Georgia,'Times New Roman',serif;font-size:2rem;font-weight:700;line-height:1.1;color:var(--sx-ink);text-align:center;padding:4px 0 10px;border-bottom:3px solid var(--sx-ink);margin-bottom:12px}
.ttl0 small{display:block;font-family:var(--sx-sans);font-size:.78rem;font-weight:400;letter-spacing:.08em;color:var(--sx-muted);margin-top:4px}
[data-testid=stWidgetLabel] p{font-size:.78rem;color:var(--sx-muted)}
[data-testid=stTable] table{width:100%;border-collapse:collapse;font-size:.8rem;background:transparent}
[data-testid=stTable] th{background:transparent;color:var(--sx-muted);font-weight:500;text-align:left;border-bottom:1px solid var(--sx-ink);padding:5px 8px}
[data-testid=stTable] td{border-bottom:1px solid var(--sx-line);padding:6px 8px;vertical-align:top;color:var(--sx-ink)}
[data-testid=stTable] tbody th{color:var(--sx-ink);font-weight:600;border-bottom:1px solid var(--sx-line)}
.foot{margin:28px 0 6px;padding-top:10px;border-top:3px solid var(--sx-ink);text-align:center;font-size:.9rem;color:var(--sx-muted)}
.foot b{color:var(--sx-ink);font-weight:600}
.foot i{display:inline-block;width:1px;height:.9em;background:var(--sx-line);margin:0 10px;vertical-align:-1px}
/* recommendation, human style */
.k{font-size:.7rem;text-transform:uppercase;letter-spacing:.1em;color:var(--sx-muted)}
.verdict h2{font-family:Georgia,serif;font-size:2.6rem!important;line-height:1!important;font-weight:700!important;color:var(--sx-accent)!important;margin:2px 0 4px!important;padding:0!important}
.verdict .num{display:flex;align-items:baseline;gap:10px}
.verdict .num b{font-family:Georgia,serif;font-size:3.3rem;line-height:1}
.verdict .num span{color:var(--sx-muted);font-size:.82rem}
.note{color:var(--sx-ink);border-left:2px solid var(--sx-accent);padding-left:10px;margin:10px 0;font-size:.95rem;line-height:1.4}
.rl{border-top:1px solid var(--sx-ink);padding:6px 0;display:grid;grid-template-columns:18px 1fr;gap:6px;font-size:.86rem;line-height:1.35}
.rl:last-child{border-bottom:1px solid var(--sx-ink)}
.well{background:var(--sx-panel);border:1px solid var(--sx-line)}
.well text{font-family:var(--sx-sans)}

/* recommendation panel (not used by the selector tab any more) */
.win{background:var(--sx-panel);border:1px solid var(--sx-line);border-left:6px solid var(--sx-accent);padding:14px 18px;margin-bottom:12px}
.win .lbl{font-size:.7rem;text-transform:uppercase;letter-spacing:.08em;color:var(--sx-muted)}
.win h2{margin:2px 0 4px!important;font-size:1.5rem!important;padding:0!important}
.win .big{font-size:2.6rem;font-weight:600;font-variant-numeric:tabular-nums;line-height:1.1}
.win .big small{font-size:.95rem;color:var(--sx-muted);font-weight:400}
.win .st{display:flex;gap:26px;margin:8px 0}
.win .st b{display:block;font-size:1.1rem;font-variant-numeric:tabular-nums}
.win .st span{font-size:.72rem;color:var(--sx-muted)}
.win p{margin:6px 0 0;color:var(--sx-muted);font-size:.84rem}

/* ranking rows */
.bar-row{background:transparent;border:0!important;border-top:1px solid var(--sx-ink)!important;border-radius:0!important;margin:0!important;padding:9px 2px!important}
.bar-row:last-child{border-bottom:1px solid var(--sx-ink)!important}
.bar-row.top{background:transparent!important}
.bar-row.top b{color:var(--sx-accent)}
.bar-row{display:grid!important;grid-template-columns:22px minmax(0,1fr) 80px 30px 146px!important;gap:10px!important;align-items:center!important}
.bar-row .nm b{display:block}
.bar-row .nm small{display:block;color:var(--sx-muted);font-size:.74rem;line-height:1.25;margin-top:2px}
.bar{background:var(--sx-panel2)!important;border-radius:1px!important}
.bar i{border-radius:0!important;background:var(--sx-muted)!important}
.bar-row.top .bar i{background:var(--sx-accent)!important}
.bar s{border-right:2px solid var(--sx-ink)!important}
.hero{display:none}
.pill,.sx-pill{border:0!important;border-radius:0!important;padding:0!important;text-align:left!important;font-weight:500}
.pill,.sx-pill{color:var(--sx-muted)!important}
.bar-row.top .pill,.sx-row.top .sx-pill{color:var(--sx-accent)!important}
.ic.ok{background:var(--sx-ok)!important}.ic.warn{background:var(--sx-warn)!important}.ic.fail{background:var(--sx-fail)!important}.ic.info{background:var(--sx-info)!important}
.wrow .bar i{background:var(--sx-accent)!important}
.sx-row .t i{background:var(--sx-muted)!important}
.sx-row.top .t i{background:var(--sx-accent)!important}
.sx-card,.sx-kpi{border-radius:2px!important}
.sx-kpi b,.sx-kpi span{display:block}
.sx-kpi span{margin-top:3px}
.sx-kpi.win{box-shadow:none!important}
"""


def well_svg(inc: float, mw: float, bht: float, formation: str) -> str:
    """Well sketch drawn from the current inputs: wellbore bends to the chosen inclination."""
    import math
    th = math.radians(max(0.0, min(inc, 88.0)))
    R, x0, y0 = 42.0, 40.0, 62.0
    pts = [(x0, 0.0), (x0, y0)]
    for k in range(1, 13):
        ph = th * k / 12
        pts.append((x0 + R * (1 - math.cos(ph)), y0 + R * math.sin(ph)))
    x1, y1 = pts[-1]
    sn, cs = math.sin(th), math.cos(th)
    seg = 120.0
    if sn > 0.01: seg = min(seg, (136 - x1) / sn)
    if cs > 0.01: seg = min(seg, (212 - y1) / cs)
    seg = max(seg, 0.0)
    ex, ey = x1 + seg * sn, y1 + seg * cs
    d = "M" + " L".join(f"{x:.1f} {y:.1f}" for x, y in pts + [(ex, ey)])
    form = (formation or "")[:16]
    return (f'<svg class="well" viewBox="0 0 150 250" width="100%" role="img" aria-label="Well sketch: {inc:.0f} degrees, {mw:.2f} SG, {bht:.0f} C">'
            '<path d="M0 70H150M0 130H150M0 190H150" stroke="var(--sx-line)" stroke-dasharray="3 4" fill="none"/>'
            f'<path d="{d}" fill="none" stroke="var(--sx-ink)" stroke-width="5" stroke-linejoin="round"/>'
            f'<path d="{d}" fill="none" stroke="var(--sx-panel)" stroke-width="1.5" stroke-dasharray="2 5"/>'
            f'<rect x="{x0 - 6}" y="{y0 - 6}" width="12" height="4" fill="var(--sx-accent)"/>'
            f'<circle cx="{ex:.1f}" cy="{ey:.1f}" r="5" fill="var(--sx-accent)"/>'
            f'<text x="{x0 + 10}" y="20" font-size="12" fill="var(--sx-ink)">{mw:.2f} SG</text>'
            f'<text x="{min(x1 + 8, 100):.0f}" y="{y1 + 4:.0f}" font-size="12" fill="var(--sx-ink)">{inc:.0f}°</text>'
            f'<text x="{max(8, min(ex - 24, 80)):.0f}" y="238" font-size="12" fill="var(--sx-ink)">BHT {bht:.0f} °C</text></svg>')
