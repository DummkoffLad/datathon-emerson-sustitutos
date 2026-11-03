"""Componentes visuales de la app (HTML + CSS). Sin lógica de negocio.

Superficies, tinta y líneas neutras; color sólo para estado. El color nunca va
solo: cada grado y estatus lleva su letra o etiqueta.
"""

from __future__ import annotations

import html

CSS = """
<style>
@import url('https://fonts.googleapis.com/css2?family=Montserrat:wght@300..700&display=swap');
/* Paleta y formas tomadas de gemini.google.com (medidas el 2026-11-03); el azul fuerte del borde es el del logo de Emerson. */
:root{
  --surface:#ffffff; --page:#faf9f9; --ink:#1f1f1f; --ink2:#444746; --muted:#5f6368;
  --line:#e1e3e1; --line-soft:#efeee9; --wash:#f2f0f0; --accent:#0b57d0;
  --good:#0ca30c; --good-text:#006300; --warn:#fab219; --warn-text:#8a5a00;
  --crit:#d03b3b; --crit-text:#a32828;
  --pill:#9dd2ff; --shadow:0 2px 8px -2px rgba(0,0,0,.16);
  --borde:#9fd0ff; --borde-fuerte:#124885; --halo:rgba(70,172,255,.30); --brillo:#c4e2fd;
}
html, body, .stApp, .stMarkdown, [data-testid="stMarkdownContainer"], button, input, textarea, select, h1, h2, h3, h4, h5, h6, p, li, label, td, th{
  font-family: "Montserrat", system-ui, -apple-system, "Segoe UI", sans-serif !important;
}
.stApp{background:radial-gradient(ellipse 640px 400px at 50% 38%, var(--brillo) 0%, rgba(196,226,253,.45) 50%, transparent 100%) fixed, var(--page);}
header[data-testid="stHeader"]{background:var(--page); border-bottom:0;}
.stAppDeployButton, #MainMenu, footer, [data-testid="stStatusWidget"]{display:none !important;}
.block-container{padding-top:5.2rem; padding-bottom:6rem; max-width:1040px;}
[data-testid="stSidebar"]{background:var(--surface); border-right:1px solid var(--line);}
[data-testid="stSidebarContent"]{padding-top:.5rem;}
[data-testid="stSidebar"] [data-testid="stWidgetLabel"] p{font-size:12.5px; color:var(--ink2);}
.stTabs [data-baseweb="tab-list"]{gap:2px; border-bottom:1px solid var(--line);}
.stTabs [data-baseweb="tab"]{height:42px; padding:0 14px; color:var(--ink2);}
.stTabs [data-baseweb="tab"] p{font-size:14px; font-weight:550;}
.stTabs [aria-selected="true"] p{color:var(--ink);}
.stTabs [data-baseweb="tab-highlight"]{background:var(--ink); height:2px;}
.stTabs [data-baseweb="tab-border"]{display:none;}
[data-testid="stExpander"] details{border:1px solid var(--line); border-radius:12px; background:var(--surface);}
[data-testid="stExpander"] summary p{font-size:13.5px; color:var(--ink2);}
[data-testid="stDataFrame"]{border:1px solid var(--line); border-radius:10px; overflow:hidden;}
.stButton button, .stDownloadButton button{border-radius:9999px; font-size:13.5px;}
[data-testid="stChatInput"] textarea{font-size:15px;}

/* ---------- barra de búsqueda: píldora con un borde fino que brilla ---------- */
@property --angulo{syntax:"<angle>"; inherits:false; initial-value:0deg;}
@keyframes recorrer{to{--angulo:360deg;}}
.st-key-barra{max-width:760px; margin:4px auto 0;}
.st-key-barra [data-testid="stChatInput"] > div{
  border-radius:32px; border:1px solid transparent !important; padding:16px 14px 16px 18px;
  background:linear-gradient(var(--surface), var(--surface)) padding-box,
    linear-gradient(100deg, var(--borde), var(--borde-fuerte) 50%, var(--borde)) border-box;
  box-shadow:var(--shadow), 0 0 14px -2px var(--halo); transition:box-shadow .28s cubic-bezier(.4,0,.2,1);
}
.st-key-barra [data-testid="stChatInput"] > div:focus-within{box-shadow:var(--shadow), 0 0 22px 0 var(--halo);}
.st-key-barra textarea{font-size:17px !important;}
.st-key-barra textarea::placeholder{color:var(--muted);}
.st-key-barra [data-testid="stChatInputSubmitButton"]{width:36px; height:36px; border-radius:9999px;}
.st-key-barra [data-testid="stChatInputSubmitButton"]:not(:disabled){background:var(--pill); color:#000;}
@media (prefers-reduced-motion: reduce){.st-key-barra [data-testid="stChatInput"] > div{animation:none !important;}}
.st-key-frecuentes{max-width:760px; margin:0 auto;}
.st-key-frecuentes [data-testid="stButtonGroup"], .st-key-frecuentes [data-testid="stButtonGroup"] > div{justify-content:center;}
.st-key-frecuentes button{background:var(--wash) !important; border:0 !important; color:var(--ink2);}
.st-key-frecuentes button:hover{box-shadow:var(--shadow); color:var(--ink);}
.legal{text-align:center; font-size:12px; line-height:17px; color:var(--muted); margin:56px auto 0; max-width:760px;}
[data-testid="stBottomBlockContainer"]{background:var(--page);}

/* ---------- tipografía ---------- */
.eyebrow{font-size:11px; letter-spacing:.07em; text-transform:uppercase; color:var(--muted); font-weight:650;}
.h-title{font-size:20px; font-weight:650; color:var(--ink); margin:3px 0 2px; line-height:1.25; letter-spacing:-.005em;}
.h-sub{font-size:13px; color:var(--ink2);}
.mono{font-family: ui-monospace, "Cascadia Mono", Consolas, monospace; font-size:12px; background:var(--wash);
  padding:1px 6px; border-radius:5px; color:var(--ink); white-space:nowrap;}
.page-title{font-size:22px; font-weight:700; letter-spacing:-.01em; color:var(--ink); margin:6px 0 2px;}
.page-sub{font-size:13.5px; color:var(--ink2); margin:0 0 16px;}
.section-title{font-size:15px; font-weight:650; color:var(--ink); margin:26px 0 8px;}
.muted{color:var(--muted);}

/* ---------- tarjetas ---------- */
.card{background:var(--surface); border:1px solid var(--line); border-radius:14px; padding:18px 20px; margin:10px 0;}
.card.hero{box-shadow:0 1px 2px rgba(11,11,11,.04), 0 6px 18px rgba(11,11,11,.04);}
.card.empty{border-style:dashed; background:transparent;}
.row{display:flex; align-items:flex-start; justify-content:space-between; gap:16px;}
.sep{height:1px; background:var(--line-soft); margin:16px -20px 12px;}
.lead{font-size:14.5px; color:var(--ink); line-height:1.55; margin:4px 0 8px;}

/* ---------- conversación ---------- */
.ask{display:flex; justify-content:flex-end; margin:26px 0 8px;}
/* "Escribiendo…": tres puntos que laten mientras el motor o el agente buscan. */
.escribiendo{display:flex; gap:5px; padding:10px 2px;}
.escribiendo span{width:7px; height:7px; border-radius:50%; background:var(--muted); animation:latido 1.2s ease-in-out infinite;}
.escribiendo span:nth-child(2){animation-delay:.2s;} .escribiendo span:nth-child(3){animation-delay:.4s;}
@keyframes latido{0%,80%,100%{opacity:.25;} 40%{opacity:1;}}
@media (prefers-reduced-motion: reduce){.escribiendo span{animation:none; opacity:.6;}}
.ask span{background:var(--ink); color:#fff; border-radius:16px 16px 4px 16px; padding:9px 14px;
  font-size:14px; max-width:78%; line-height:1.45;}
.orig{display:flex; flex-wrap:wrap; align-items:center; gap:6px 10px; font-size:13.5px; color:var(--ink2); margin:2px 0 4px;}
.orig b{color:var(--ink); font-weight:600;}
.foot{display:flex; flex-wrap:wrap; gap:4px 14px; font-size:12px; color:var(--muted); margin:10px 2px 6px;}
.foot .ok{color:var(--good-text); font-weight:600;}
.foot .bad{color:var(--crit-text); font-weight:600;}

/* ---------- badges ---------- */
.badge{display:inline-flex; align-items:center; gap:6px; font-size:12px; font-weight:600; padding:2px 10px;
  border-radius:999px; border:1px solid; white-space:nowrap; line-height:1.6;}
.badge .k{font-weight:800;}
.g-A{color:var(--good-text); background:#ebf7eb; border-color:#bfe3bf;}
.g-B{color:#1c5cab; background:#ecf3fd; border-color:#c2d9f6;}
.g-C{color:var(--warn-text); background:#fff6e0; border-color:#f5d999;}
.g-X{color:var(--crit-text); background:#fcecec; border-color:#f1c4c4;}
.s-ok{color:var(--good-text); background:#ebf7eb; border-color:#bfe3bf;}
.s-warn{color:var(--warn-text); background:#fff6e0; border-color:#f5d999;}
.s-crit{color:var(--crit-text); background:#fcecec; border-color:#f1c4c4;}
.s-neutral{color:var(--ink2); background:var(--wash); border-color:var(--line);}

/* ---------- cifras ---------- */
.stats{display:grid; grid-template-columns:repeat(3,minmax(0,1fr)); gap:10px; margin:16px 0 12px;}
.stat{background:var(--wash); border-radius:10px; padding:10px 14px;}
.stat .v{font-size:21px; font-weight:650; color:var(--ink); line-height:1.2; white-space:nowrap; overflow:hidden; text-overflow:ellipsis;}
.stat .l{font-size:12px; color:var(--muted); margin-top:2px;}

/* ---------- puntos clave ---------- */
.pts{list-style:none; margin:0; padding:0;}
.pts li{display:flex; gap:10px; align-items:flex-start; font-size:13.5px; color:var(--ink2); padding:3px 0; line-height:1.45; margin:0;}
.pts li b{color:var(--ink); font-weight:600;}
.ic{flex:none; width:18px; height:18px; border-radius:50%; display:inline-flex; align-items:center; justify-content:center;
  font-size:11px; font-weight:800; margin-top:1px;}
.ic.ok{background:#ebf7eb; color:var(--good-text);}
.ic.up{background:#ecf3fd; color:#1c5cab;}
.ic.warn{background:#fff6e0; color:var(--warn-text);}
.ic.q{background:var(--wash); color:var(--ink2);}
.ic.no{background:#fcecec; color:var(--crit-text);}

/* ---------- alternativas ---------- */
.alts{margin-top:14px;}
.alt{display:grid; grid-template-columns:auto minmax(0,1fr) auto; align-items:center; gap:14px; padding:11px 16px;
  border:1px solid var(--line); border-radius:12px; background:var(--surface); margin-top:8px;}
.alt .n{font-size:14px; font-weight:600; color:var(--ink);}
.alt .d{font-size:12.5px; color:var(--ink2); margin-top:2px;}
.alt .p{text-align:right; font-size:14px; font-weight:650; color:var(--ink); white-space:nowrap;}
.alt .p span{display:block; font-size:12px; font-weight:400; color:var(--muted);}

/* ---------- tablas ---------- */
table.t{width:100%; border-collapse:collapse; font-size:13px; margin:2px 0; border:none;}
table.t th{text-align:left; color:var(--muted); font-weight:650; font-size:11px; text-transform:uppercase; letter-spacing:.05em;
  border:none; border-bottom:1px solid var(--line); padding:7px 10px; background:transparent;}
table.t td{padding:8px 10px; border:none; border-bottom:1px solid var(--line-soft); color:var(--ink);
  font-variant-numeric:tabular-nums; vertical-align:top;}
table.t tr:last-child td{border-bottom:none;}
table.t td.l{color:var(--ink2);}
table.t td.r, table.t th.r{text-align:right;}
table.t td.d{text-align:right; white-space:nowrap; width:1%;}
table.t td small{display:block; color:var(--muted); font-size:11.5px; margin-top:2px; line-height:1.35;}
table.t tr.total td{font-weight:650; border-top:1px solid var(--line);}
.dl{font-size:12px; font-weight:650; white-space:nowrap;}
.dl.up{color:var(--good-text);} .dl.down{color:var(--crit-text);} .dl.diff{color:var(--warn-text);} .dl.q{color:var(--muted);}
.tw{overflow-x:auto;}
.hidden-note{font-size:12px; color:var(--muted); margin:6px 10px 0;}

/* ---------- avisos ---------- */
.note{font-size:13px; color:var(--ink2); background:var(--surface); border:1px solid var(--line);
  border-left:3px solid var(--line); border-radius:10px; padding:9px 14px; margin-top:8px; line-height:1.5;}
.note b{color:var(--ink);}
.note.opp{border-left-color:var(--accent);}
.note.warn{border-left-color:var(--warn);}
.note.crit{border-left-color:var(--crit);}

/* ---------- detalles ---------- */
.dgrid{display:grid; grid-template-columns:1fr 1fr; gap:6px 28px;}
.dgrid .eyebrow{display:block; margin:12px 0 6px;}
.kv{font-size:13px; color:var(--ink2); line-height:1.6;}
.kv b{color:var(--ink); font-weight:600;}
.chip{display:inline-block; font-size:12px; color:var(--ink); background:var(--wash); border:1px solid var(--line);
  border-radius:999px; padding:1px 9px; margin:0 4px 4px 0;}
.src{font-size:12.5px; color:var(--ink2); padding:3px 0;}
.src b{color:var(--ink); font-weight:600;}

/* ---------- matriz ---------- */
.mxs{background:var(--surface); border:1px solid var(--line); border-radius:14px; margin-top:14px; overflow:hidden;}
.mx{display:grid; grid-template-columns:minmax(0,5fr) 20px minmax(0,7fr); align-items:center; gap:14px; padding:12px 18px;
  border-bottom:1px solid var(--line-soft);}
.mx:last-child{border-bottom:none;}
.mx .o .n{font-size:13.5px; font-weight:600; color:var(--ink); margin:3px 0 4px;}
.mx .arrow{color:var(--muted); font-size:15px; text-align:center;}
.cand{display:inline-flex; align-items:center; gap:7px; border:1px solid var(--line); border-radius:9px; padding:4px 9px 4px 5px;
  margin:3px 6px 3px 0; font-size:12.5px; color:var(--ink); background:#fff;}
.cand .badge{padding:0 7px; font-size:11px;}
.cand .pr{color:var(--ink2); font-variant-numeric:tabular-nums;}
.cand.top{border-color:#c3c2b7; font-weight:600;}
.tag{font-size:10.5px; font-weight:600; color:var(--ink2); background:var(--wash); border-radius:5px; padding:0 5px;}
.none{font-size:13px; color:var(--crit-text);}

/* ---------- vista cliente ---------- */
.search-hero{padding:56px 0 22px; text-align:center;}
.search-hero h1{font-size:36px; line-height:44px; font-weight:320; letter-spacing:0; color:var(--ink); margin:0 0 10px; padding:0;}
.search-hero p{font-size:14px; color:var(--ink2); margin:0 auto; max-width:560px; line-height:1.5;}
.obs{display:flex; gap:16px; align-items:flex-start; justify-content:space-between; background:var(--surface);
  border:1px solid var(--line); border-left:3px solid var(--crit); border-radius:14px; padding:14px 18px; margin:16px 0 6px;}
.obs.nrnd{border-left-color:var(--warn);}
.obs-mini .obs{padding:8px 14px; margin:8px 0 4px; border-radius:10px; align-items:center;}
.obs-mini .obs .eyebrow{font-size:10px;}
.obs-mini .obs .t{font-size:14px; margin:0;}
.obs-mini .obs .m, .obs-mini .obs .h-sub{font-size:12px; margin-top:1px;}
.obs .t{font-size:16px; font-weight:650; color:var(--ink); margin:2px 0;}
.obs .m{font-size:13px; color:var(--ink2); margin-top:4px;}
.then{font-size:13px; color:var(--ink2); margin:14px 2px 0; font-weight:600;}
.cart-row{display:flex; justify-content:space-between; gap:12px; align-items:flex-start;}
.cart-row .n{font-size:14px; font-weight:600; color:var(--ink);}
.cart-row .d{font-size:12.5px; color:var(--ink2); margin-top:2px;}
.total-bar{display:flex; justify-content:space-between; align-items:baseline; background:var(--surface); border:1px solid var(--line);
  border-radius:14px; padding:14px 18px; margin:12px 0;}
.total-bar .l{font-size:13px; color:var(--ink2);} .total-bar .v{font-size:24px; font-weight:700; color:var(--ink);}
.empty-state{text-align:center; padding:56px 0; color:var(--ink2); font-size:14px;}
.empty-state b{display:block; font-size:18px; color:var(--ink); margin-bottom:6px;}

/* ---------- alertas ---------- */
.al{background:var(--surface); border:1px solid var(--line); border-radius:14px; padding:16px 18px; margin:10px 0 4px;}
.al.nuevo{border-color:#9ec5f4; box-shadow:0 0 0 3px #ecf3fd;}
.al .flow{display:grid; grid-template-columns:minmax(0,1fr) 22px minmax(0,1fr) auto; gap:12px; align-items:center; margin:12px 0 8px;}
.al .flow .arrow{color:var(--muted); text-align:center;}
.al .flow .n{font-size:13.5px; font-weight:600; color:var(--ink);}
.al .flow .d{font-size:12px; color:var(--ink2);}
.al .money{text-align:right; white-space:nowrap;}
.al .money .v{font-size:18px; font-weight:700; color:var(--ink);}
.al .money .l{font-size:11.5px; color:var(--muted);}
.who{margin-top:4px;}
.tag-new{font-size:11px; font-weight:700; color:#1c5cab; background:#ecf3fd; border:1px solid #c2d9f6; border-radius:999px;
  padding:1px 8px; letter-spacing:0; text-transform:none;}

/* ---------- KPIs ---------- */
.kpis{display:grid; grid-template-columns:repeat(4,minmax(0,1fr)); gap:12px; margin:6px 0 8px;}
.kpi{background:var(--surface); border:1px solid var(--line); border-radius:14px; padding:14px 16px;}
.kpi .l{font-size:12.5px; color:var(--ink2);}
.kpi .v{font-size:26px; font-weight:650; color:var(--ink); margin-top:4px; line-height:1.15;}
.kpi .d{font-size:12px; color:var(--muted); margin-top:4px;}
.kpi .d.good{color:var(--good-text);}

/* ---------- barras comparativas ---------- */
.bars{background:var(--surface); border:1px solid var(--line); border-radius:14px; padding:16px 20px;}
.legend{display:flex; gap:16px; font-size:12px; color:var(--ink2); margin-bottom:6px;}
.legend i{display:inline-block; width:10px; height:10px; border-radius:3px; margin-right:6px; vertical-align:-1px;}
.bar-group{margin:12px 0 4px;}
.bar-group .t{font-size:13px; color:var(--ink); font-weight:600; margin-bottom:6px;}
.bar{display:grid; grid-template-columns:110px minmax(0,1fr) 52px; align-items:center; gap:10px; margin:4px 0;}
.bar .lab{font-size:12px; color:var(--ink2);}
.bar .track{height:12px; background:var(--wash); border-radius:4px; overflow:hidden;}
.bar .fill{height:100%; border-radius:0 4px 4px 0;}
.bar .val{font-size:12.5px; color:var(--ink); font-variant-numeric:tabular-nums; text-align:right;}

/* ---------- portada ---------- */
.brand{display:flex; align-items:center; gap:10px; margin:4px 0 18px;}
.brand .logo{width:32px; height:32px; border-radius:9px; background:var(--ink); color:#fff; display:flex; align-items:center;
  justify-content:center; font-weight:800; font-size:15px;}
.brand .nm{font-weight:700; font-size:15px; color:var(--ink); line-height:1.2;}
.brand .tg{font-size:12px; color:var(--muted);}
.side-stats{font-size:12.5px; color:var(--ink2); line-height:1.9; margin-top:4px;}
.side-stats b{color:var(--ink); font-variant-numeric:tabular-nums;}

@media (max-width:720px){
  .stats{grid-template-columns:1fr 1fr;}
  .kpis{grid-template-columns:1fr 1fr;}
  .dgrid{grid-template-columns:1fr;}
  .alt{grid-template-columns:minmax(0,1fr);}
  .alt .p{text-align:left;}
  .mx{grid-template-columns:minmax(0,1fr);}
  .al .flow{grid-template-columns:minmax(0,1fr);}
  .al .flow .arrow{display:none;}
  .al .money{text-align:left;}
  .mx .arrow{display:none;}
  .ask span{max-width:92%;}
  .card{padding:14px;}
  .sep{margin:14px -14px 10px;}
  table.t td, table.t th{padding:7px 6px;}
  .h-title{font-size:18px;}
}
</style>
"""

GRADO_TXT = {"A": "Directo", "B": "Ajustes menores", "C": "Cambios importantes", "X": "No sirve"}
COLOR_GRADO = {"A": "#0ca30c", "B": "#2a78d6", "C": "#eda100", "X": "#d03b3b"}
ESTATUS = {
    "ACTIVE": ("Activo", "s-ok"),
    "NRND": ("NRND · no para diseños nuevos", "s-warn"),
    "DISCONTINUED": ("Descontinuado", "s-crit"),
    "EOL": ("Fin de vida", "s-crit"),
}
ICONO = {"ok": "✓", "up": "↑", "warn": "!", "q": "?", "no": "×"}


def compacto(fragmento: str) -> str:
    """Una sola línea: el markdown de Streamlit corta un bloque HTML en la primera línea vacía."""
    return "".join(linea.strip() for linea in fragmento.splitlines())


def e(texto) -> str:
    """Escapa texto para HTML. '$' como entidad para que Streamlit no lo lea como LaTeX."""
    return html.escape(str(texto)).replace("$", "&#36;")


def dinero(x, decimales: bool = True) -> str:
    if x is None:
        return "—"
    return f"&#36;{x:,.2f}" if decimales else f"&#36;{x:,.0f}"


def dinero_corto(x: float) -> str:
    if x >= 1e6:
        return f"&#36;{x / 1e6:,.1f} M"
    if x >= 1e3:
        return f"&#36;{x / 1e3:,.0f} k"
    return f"&#36;{x:,.0f}"


def num(x) -> str:
    return "—" if x is None else f"{x:,}"


def badge_grado(g: str | None) -> str:
    if not g or g not in GRADO_TXT:
        return ""
    return f'<span class="badge g-{g}"><span class="k">{g}</span>{GRADO_TXT[g]}</span>'


def badge_rec(rec: dict) -> str:
    if rec.get("grado"):
        return badge_grado(rec["grado"])
    if rec.get("grado_txt") == "cumple parcialmente":
        return '<span class="badge s-warn">Cumple en parte</span>'
    return '<span class="badge s-ok">✓ Cumple</span>'


def badge_estatus(status: str) -> str:
    txt, cls = ESTATUS.get(status, (status, "s-neutral"))
    return f'<span class="badge {cls}">{e(txt)}</span>'


def puntos(items: list[tuple[str, str]]) -> str:
    if not items:
        return ""
    filas = "".join(f'<li><span class="ic {k}">{ICONO[k]}</span><span>{t}</span></li>' for k, t in items)
    return f'<ul class="pts">{filas}</ul>'


def _stats(valores: list[tuple[str, str]]) -> str:
    celdas = "".join(f'<div class="stat"><div class="v">{v}</div><div class="l">{l}</div></div>' for v, l in valores)
    return f'<div class="stats">{celdas}</div>'


def _encabezado(eyebrow: str, titulo: str, pn: str, fabricante: str, badge: str) -> str:
    return (f'<div class="row"><div><div class="eyebrow">{e(eyebrow)}</div><div class="h-title">{e(titulo)}</div>'
            f'<div class="h-sub"><span class="mono">{e(pn)}</span> &nbsp;{e(fabricante)}</div></div>'
            f'<div>{badge}</div></div>')


# ---------------------------------------------------------------- respuesta del asistente
ESCRIBIENDO = '<div class="escribiendo"><span></span><span></span><span></span></div>'


def pregunta(texto: str) -> str:
    return f'<div class="ask"><span>{e(texto)}</span></div>'


def linea_original(o: dict) -> str:
    fechas = []
    if o.get("fecha_desc"):
        fechas.append(f"desde {e(o['fecha_desc'])}")
    if o.get("ultima_compra"):
        fechas.append(f"última compra {e(o['ultima_compra'])}")
    extra = f'<span>{" · ".join(fechas)}</span>' if fechas else ""
    return (f'<div class="orig"><span class="mono">{e(o["pn"])}</span><b>{e(o["descripcion"])}</b>'
            f'{badge_estatus(o["status"])}{extra}</div>')


def _relacion(rec: dict, original: dict | None) -> str | None:
    tipos = {r["tipo"] for r in rec.get("relaciones", [])}
    fab = e(original["fabricante"]) if original else "el fabricante"
    if "recomendado_por_fabricante" in tipos:
        return f"<b>Reemplazo recomendado por {fab}</b> en su datasheet"
    if "alternativa_del_fabricante" in tipos:
        return f"Alternativa sugerida por {fab}"
    if "declarado_por_el_sustituto" in tipos:
        return "Su datasheet lo declara reemplazo del original"
    return None


def puntos_recomendacion(rec: dict, original: dict | None) -> list[tuple[str, str]]:
    items = []
    rel = _relacion(rec, original)
    if rel:
        items.append(("ok", rel))
    if rec.get("grado") == "A":
        items.append(("ok", "Iguala o supera cada especificación verificable"))
    reqs = rec.get("requisitos", [])
    cumple = [r["texto"] for r in reqs if r["cumple"]]
    if cumple:
        items.append(("ok", "Cumple lo que pediste: " + e(", ".join(cumple))))
    for r in reqs:
        if r["cumple"] is None:
            items.append(("q", f"Sin dato en el datasheet: {e(r['texto'])}"))
    validar = [i["etiqueta"] for i in rec.get("a_validar", [])]
    if validar:
        items.append(("q", "Validar: " + e(", ".join(validar))))
    if rec.get("dentro_presupuesto") is True:
        items.append(("ok", "Dentro de tu presupuesto"))
    return items


def tabla_comparacion(rec: dict, original: dict, solo_diferencias: bool = True) -> str:
    items = [i for i in rec.get("items", []) if i["original"] is not None or i["estado"] == "extra"]
    if solo_diferencias:
        visibles = [i for i in items if i["estado"] not in ("igual", "info") or
                    (i["estado"] == "info" and i["original_txt"] != i["sustituto_txt"])]
    else:
        visibles = items
    if not visibles:
        return ""
    marca = {"mejor": ("up", "↑ mejor"), "extra": ("up", "+ agrega"), "peor": ("down", "↓ menor"),
             "distinto": ("diff", "≠ distinto"), "desconocido": ("q", "? sin dato"), "igual": ("q", "= igual")}
    filas = []
    for i in visibles:
        cls, txt = marca.get(i["estado"], ("q", ""))
        nota = f"<small>{e(i['nota'])}</small>" if i.get("nota") and i["estado"] in ("peor", "distinto", "mejor") else ""
        filas.append(f"<tr><td class='l'>{e(i['etiqueta'])}</td><td>{e(i['original_txt'])}</td>"
                     f"<td>{e(i['sustituto_txt'])}{nota}</td><td class='d'><span class='dl {cls}'>{txt}</span></td></tr>")
    ocultos = len(items) - len(visibles)
    pie_tabla = f'<div class="hidden-note">+ {ocultos} especificaciones iguales</div>' if ocultos else ""
    return (f"<div class='tw'><table class='t'><tr><th>Especificación</th><th>{e(original['pn'])}</th>"
            f"<th>{e(rec['pn'])}</th><th></th></tr>" + "".join(filas) + "</table></div>" + pie_tabla)


def tarjeta_recomendacion(rec: dict, original: dict | None, cantidad: int | None, titulo: str) -> str:
    reqs = rec.get("requisitos", [])
    if cantidad:
        unidades = min(cantidad, rec["stock"] or 0)
        detalle = f"por {cantidad:,} uds" if rec.get("cubre_cantidad") else f"por {unidades:,} uds (stock)"
        tercera = (dinero((rec["precio_usd"] or 0) * unidades, False), detalle)
    elif reqs:
        tercera = (f"{sum(1 for r in reqs if r['cumple'])}/{len(reqs)}", "requisitos cumplidos")
    else:
        tercera = (e(rec["fabricante"]), "fabricante")
    cuerpo = _encabezado(titulo, rec["descripcion"], rec["pn"], rec["fabricante"], badge_rec(rec))
    cuerpo += _stats([(dinero(rec["precio_usd"]), "por pieza"), (num(rec["stock"]), "en stock"), tercera])
    cuerpo += puntos(puntos_recomendacion(rec, original))
    if original and rec.get("items"):
        tabla = tabla_comparacion(rec, original)
        if tabla:
            cuerpo += f'<div class="sep"></div><div class="eyebrow" style="margin:0 10px 4px">Qué cambia</div>{tabla}'
    return f'<div class="card hero">{cuerpo}</div>'


def fila_alternativa(rec: dict) -> str:
    perdidas = rec.get("perdidas") or []
    reqs = rec.get("requisitos", [])
    if rec.get("explicacion"):  # lista de sustitutos: el PN y, abajo, qué gana y qué cambia
        detalle = f'</div><div class="d">{e(rec["explicacion"])}'
    elif perdidas:
        i = perdidas[0]
        detalle = f"{e(i['etiqueta'])}: {e(i['nota'] or i['sustituto_txt'])}"
    elif rec.get("grado") == "A":
        detalle = "Iguala o supera al original"
    elif reqs:
        detalle = f"Cumple {sum(1 for r in reqs if r['cumple'])}/{len(reqs)} requisitos"
    else:
        detalle = e(rec["fabricante"])
    return (f'<div class="alt"><div>{badge_rec(rec)}</div>'
            f'<div><div class="n">{e(rec["descripcion"])}</div>'
            f'<div class="d"><span class="mono">{e(rec["pn"])}</span> &nbsp;{detalle}</div></div>'
            f'<div class="p">{dinero(rec["precio_usd"])}<span>{num(rec["stock"])} en stock</span></div></div>')


def alternativas(recs: list[dict], titulo: str = "Otras opciones") -> str:
    if not recs:
        return ""
    filas = "".join(fila_alternativa(r) for r in recs)
    return f'<div class="alts"><div class="eyebrow">{e(titulo)}</div>{filas}</div>'


def tabla_plan(plan: dict) -> str:
    filas = "".join(
        f"<tr><td><span class='mono'>{e(l['pn'])}</span></td><td class='r'>{l['unidades']:,}</td>"
        f"<td class='r'>{dinero(l['precio_usd'])}</td><td class='r'>{dinero(l['subtotal_usd'])}</td></tr>"
        for l in plan["lineas"])
    cubiertas = plan["cantidad"] - plan["faltante"]
    total = (f"<tr class='total'><td>Total</td><td class='r'>{cubiertas:,}</td><td></td>"
             f"<td class='r'>{dinero(plan['total_usd'])}</td></tr>")
    faltante = (f'<div class="note warn"><b>Faltan {plan["faltante"]:,} unidades</b> sin stock compatible; '
                f'se pueden apartar como pedido pendiente.</div>') if plan["faltante"] else ""
    return (f'<div class="card"><div class="eyebrow">Plan de pedido · {plan["cantidad"]:,} unidades</div>'
            f"<table class='t' style='margin-top:6px'><tr><th>Part number</th><th class='r'>Unidades</th>"
            f"<th class='r'>Precio</th><th class='r'>Subtotal</th></tr>{filas}{total}</table>{faltante}</div>")


def tarjeta_sin_resultado(titulo: str, texto: str, siguiente: str | None, extra: str = "",
                          etiqueta: str = "Sin sustituto") -> str:
    sig = f'<div class="note opp"><b>Siguiente paso</b> · {e(siguiente)}</div>' if siguiente else ""
    return (f'<div class="card empty"><div class="row"><div><div class="eyebrow">Resultado</div>'
            f'<div class="h-title">{e(titulo)}</div></div>'
            f'<div><span class="badge g-X"><span class="k">X</span>{e(etiqueta)}</span></div></div>'
            f'<div class="lead" style="color:var(--ink2)">{e(texto)}</div>{extra}{sig}</div>')


def tarjeta_activo(o: dict, cantidad: int | None) -> str:
    stock = o["stock"] or 0
    valores = [(dinero(o["precio_usd"]), "por pieza"), (num(o["stock"]), "en stock")]
    if cantidad:
        unidades = min(cantidad, stock)
        detalle = f"por {cantidad:,} uds" if cantidad <= stock else f"por {unidades:,} de {cantidad:,} uds"
        valores.append((dinero((o["precio_usd"] or 0) * unidades, False), detalle))
    else:
        valores.append((e(o["fabricante"]), "fabricante"))
    cuerpo = _encabezado("Disponible en catálogo", o["descripcion"], o["pn"], o["fabricante"], badge_estatus(o["status"]))
    return f'<div class="card hero">{cuerpo}{_stats(valores)}</div>'


def tarjeta_info(titulo: str, texto: str) -> str:
    return (f'<div class="card"><div class="h-title" style="font-size:16px">{e(titulo)}</div>'
            f'<div class="lead" style="color:var(--ink2)">{texto}</div></div>')


def aviso(texto: str, tipo: str | None = None) -> str:
    t = texto.lower()
    if tipo is None:
        tipo = "crit" if ("instrucciones" in t or "descuento" in t) else "warn" if t.startswith("dato a validar") else "opp"
    return f'<div class="note {tipo}">{e(texto)}</div>'


def pie(resp: dict, cliente: bool = False) -> str:
    v = resp["verificacion"]
    archivos = {c["archivo"] for c in resp["citas"]}
    partes = []
    if cliente:
        if v["checks"] and v["ok"]:
            partes.append('<span class="ok">✓ Precio y stock verificados</span> con el catálogo 2026')
        if archivos:
            partes.append(f"Basado en {len(archivos)} {'documento' if len(archivos) == 1 else 'documentos'} del fabricante")
        return '<div class="foot">' + "".join(f"<span>{p}</span>" for p in partes) + "</div>"
    if v["checks"]:
        estado = '<span class="ok">✓ Verificado</span>' if v["ok"] else '<span class="bad">× Verificación con fallas</span>'
        partes.append(f"{estado} · {len(v['checks'])} comprobaciones")
    if archivos:
        partes.append(f"{len(archivos)} {'fuente' if len(archivos) == 1 else 'fuentes'} PDF")
    partes.append("LLM + verificador" if resp["llm"]["usado"] else "Motor determinista")
    return '<div class="foot">' + "".join(f"<span>{p}</span>" for p in partes) + "</div>"


def detalles(resp: dict, cliente: bool = False) -> str:
    if cliente:
        return _detalles_cliente(resp)
    it = resp["intencion"]
    entendi = [f'<span class="chip">{e(pn)}</span>' for pn in it["pns"]]
    if it["categoria"]:
        entendi.append(f'<span class="chip">{e(it["categoria"])}</span>')
    entendi += [f'<span class="chip">{e(r["texto"])}</span>' for r in it["requisitos"]]
    if it["cantidad"]:
        entendi.append(f'<span class="chip">{it["cantidad"]:,} uds</span>')
    if it["presupuesto"]:
        entendi.append(f'<span class="chip">≤ {dinero(it["presupuesto"])}/pza</span>')
    origen = "LLM" if it["fuente"] != "reglas" else "reglas"
    if it["de_contexto"]:
        origen += " · tomado de la conversación"
    izq = (f'<span class="eyebrow">Lo que entendí</span><div>{"".join(entendi) or "—"}</div>'
           f'<div class="kv muted" style="font-size:12px">Interpretado con {e(origen)}</div>')
    checks = ""
    for c in resp["verificacion"]["checks"]:
        marca = '<span class="dl up">✓</span>' if c["ok"] else '<span class="dl down">×</span>'
        detalle = f" — {e(c['detalle'])}" if c["detalle"] else ""
        checks += f'<div class="src">{marca} {e(c["check"])}{detalle}</div>'
    izq += '<span class="eyebrow">Verificador</span>' + (checks or '<div class="src">Sin recomendaciones que verificar.</div>')
    vistas, fuentes = set(), []
    for c in resp["citas"]:
        clave = (c["archivo"], c["seccion"])
        if clave in vistas:
            continue
        vistas.add(clave)
        pag = f" · p. {c['pagina']}" if c.get("pagina") else ""
        fuentes.append(f'<div class="src"><b>{e(c["archivo"])}</b><br>{e(c["seccion"])}{pag}</div>')
    der = '<span class="eyebrow">Fuentes</span>' + ("".join(fuentes[:8]) or "—")
    if resp["descartados"]:
        filas = "".join(f"<tr><td><span class='mono'>{e(d['pn'])}</span></td><td class='l'>{e(d['motivo'])}</td></tr>"
                        for d in resp["descartados"][:8])
        der += f'<span class="eyebrow">Descartados</span><table class="t">{filas}</table>'
    return f'<div class="dgrid"><div>{izq}</div><div>{der}</div></div>'


# ---------------------------------------------------------------- tableros
def kpis(items: list[tuple[str, str, str, str]]) -> str:
    """items: (etiqueta, valor, detalle, clase_detalle)"""
    celdas = "".join(f'<div class="kpi"><div class="l">{e(l)}</div><div class="v">{v}</div><div class="d {c}">{d}</div></div>'
                     for l, v, d, c in items)
    return f'<div class="kpis">{celdas}</div>'


def barras(grupos: list[tuple[str, list[tuple[str, float, str]]]], leyenda: list[tuple[str, str]]) -> str:
    """grupos: (título, [(serie, valor 0-100, color)]); leyenda: [(serie, color)]."""
    ley = "".join(f'<span><i style="background:{c}"></i>{e(s)}</span>' for s, c in leyenda)
    cuerpo = ""
    for titulo, series in grupos:
        filas = "".join(
            f'<div class="bar" title="{e(s)}: {v:.1f}%"><div class="lab">{e(s)}</div><div class="track">'
            f'<div class="fill" style="width:{v}%;background:{c}"></div></div><div class="val">{v:.1f}%</div></div>'
            for s, v, c in series)
        cuerpo += f'<div class="bar-group"><div class="t">{e(titulo)}</div>{filas}</div>'
    return f'<div class="bars"><div class="legend">{ley}</div>{cuerpo}</div>'


def tabla_panorama(filas: list[dict]) -> str:
    cuerpo = ""
    for fila in filas:
        if fila["sustituto"]:
            sust = f'<b>{e(fila["sustituto_desc"])}</b><small><span class="mono">{e(fila["sustituto"])}</span></small>'
            grado = badge_grado(fila["grado"])
            precio, stock = dinero(fila["precio"]), num(fila["stock_sustituto"])
        else:
            sust, grado, precio, stock = '<span class="muted">Sin sustituto en catálogo</span>', badge_grado("X"), "—", "—"
        cuerpo += (f"<tr><td><b>{e(fila['desc'])}</b><small><span class='mono'>{e(fila['pn'])}</span></small></td>"
                   f"<td>{badge_estatus(fila['status'])}</td><td>{sust}</td><td>{grado}</td>"
                   f"<td class='r'>{precio}</td><td class='r'>{stock}</td></tr>")
    return ("<div class='card' style='padding:6px 10px'><table class='t'><tr><th>Pieza no activa</th><th>Estatus</th>"
            "<th>Mejor sustituto</th><th>Grado</th><th class='r'>Precio</th><th class='r'>Stock</th></tr>"
            f"{cuerpo}</table></div>")


def leyenda_grados() -> str:
    return " ".join(badge_grado(g) for g in "ABCX")


def ficha(p: dict, categoria: str | None = None) -> str:
    ds = p["datasheet"]["archivo"] if p.get("datasheet") else "sin datasheet"
    completitud = p["features"].get("completitud_specs") or 0
    cuerpo = _encabezado(categoria or p["categoria"], p["descripcion"], p["pn"], p["fabricante"], badge_estatus(p["status"]))
    cuerpo += _stats([(dinero(p["precio_usd"]), "por pieza"), (num(p["stock"]), "en stock"),
                      (f"{completitud:.0%}", "specs completas")])
    cuerpo += f'<div class="kv muted" style="font-size:12px">Fuente: {e(ds)}</div>'
    return f'<div class="card">{cuerpo}</div>'


def tabla_specs(filas: list[dict]) -> str:
    cuerpo = "".join(f"<tr><td class='l'>{e(f['etiqueta'])}</td><td><b>{e(f['valor'])}</b></td>"
                     f"<td class='l'>{e(f['seccion'])}<small>{e(f['evidencia'])}</small></td></tr>" for f in filas)
    return ("<div class='card' style='padding:6px 10px'><table class='t'><tr><th>Especificación</th><th>Valor</th>"
            f"<th>Evidencia en el PDF</th></tr>{cuerpo}</table></div>")


TIPO_CALIDAD = {"contradiccion_en_datasheet": "Contradicción en el datasheet", "datasheet_sin_aviso": "Estatus sólo en catálogo",
                "nrnd_sin_precio": "NRND con stock sin precio", "datasheet_huerfano": "Datasheet sin fila en catálogo"}
SEVERIDAD = {"alta": "s-crit", "media": "s-warn", "baja": "s-neutral"}


def tabla_calidad(problemas: list[dict]) -> str:
    cuerpo = "".join(
        f"<tr><td><span class='mono'>{e(q['pn'] or '—')}</span></td>"
        f"<td><span class='badge {SEVERIDAD.get(q['severidad'], 's-neutral')}'>{e(q['severidad'])}</span></td>"
        f"<td><b>{e(TIPO_CALIDAD.get(q['tipo'], q['tipo']))}</b><small>{e(q['detalle'])}</small></td></tr>"
        for q in problemas)
    return ("<div class='card' style='padding:6px 10px'><table class='t'><tr><th>Producto</th><th>Severidad</th>"
            f"<th>Hallazgo</th></tr>{cuerpo}</table></div>")


def tabla_faltantes(descartados: list[dict]) -> str:
    if not descartados:
        return ""
    filas = "".join(f"<tr><td><b>{e(d['descripcion'])}</b><small><span class='mono'>{e(d['pn'])}</span></small></td>"
                    f"<td class='l'>{e(d['motivo'])}</td></tr>" for d in descartados[:4])
    return ("<div class='eyebrow' style='margin:14px 10px 4px'>Lo más cercano y qué le falta</div>"
            f"<table class='t'>{filas}</table>")


def lista_matriz(filas: list[dict]) -> str:
    """filas: {pn, desc, status, candidatos: [{pn, grado, precio, fabricante}]}, candidatos ya ordenados."""
    cuerpo = ""
    for fila in filas:
        if fila["candidatos"]:
            chips = ""
            for n, c in enumerate(fila["candidatos"]):
                tag = '<span class="tag">fabricante</span>' if c["fabricante"] else ""
                chips += (f'<span class="cand{" top" if n == 0 else ""}"><span class="badge g-{c["grado"]}">{c["grado"]}</span>'
                          f'{e(c["pn"])}<span class="pr">{dinero(c["precio"], False)}</span>{tag}</span>')
        else:
            chips = '<span class="none">Sin sustituto en el catálogo activo</span>'
        cuerpo += (f'<div class="mx"><div class="o"><span class="mono">{e(fila["pn"])}</span> {badge_estatus(fila["status"])}'
                   f'<div class="n">{e(fila["desc"])}</div></div><div class="arrow">→</div><div>{chips}</div></div>')
    return f'<div class="mxs">{cuerpo}</div>'


# ---------------------------------------------------------------- vista cliente
def _detalles_cliente(resp: dict) -> str:
    vistas, fuentes = set(), []
    for c in resp["citas"]:
        clave = (c["archivo"], c["seccion"])
        if clave in vistas:
            continue
        vistas.add(clave)
        pag = f" · p. {c['pagina']}" if c.get("pagina") else ""
        fuentes.append(f'<div class="src"><b>{e(c["archivo"])}</b><br>{e(c["seccion"])}{pag}</div>')
    izq = ""
    if resp["descartados"]:
        filas = "".join(f"<tr><td><b>{e(d['descripcion'])}</b><small><span class='mono'>{e(d['pn'])}</span></small></td>"
                        f"<td class='l'>{e(d['motivo'])}</td></tr>" for d in resp["descartados"][:6])
        izq = f'<span class="eyebrow">Opciones que descartamos y por qué</span><table class="t">{filas}</table>'
    der = '<span class="eyebrow">De dónde sale la información</span>' + ("".join(fuentes[:8]) or "—")
    return f'<div class="dgrid"><div>{izq}</div><div>{der}</div></div>'


def ficha_obsoleto(o: dict) -> str:
    if o["status"] == "NRND":
        mensaje = "El fabricante ya no lo recomienda para equipos nuevos"
    else:
        mensaje = "Ya no se fabrica"
    if o.get("fecha_desc"):
        mensaje += f" desde {e(o['fecha_desc'])}"
    extra = ""
    if o["status"] == "NRND" and o.get("stock"):
        extra = (f'<div class="m">Quedan {o["stock"]:,} unidades para mantenimiento de equipos instalados; '
                 'un asesor te las puede apartar.</div>')
    clase = "obs nrnd" if o["status"] == "NRND" else "obs"
    return (f'<div class="{clase}"><div><div class="eyebrow">Lo que buscaste</div><div class="t">{e(o["descripcion"])}</div>'
            f'<div class="h-sub"><span class="mono">{e(o["pn"])}</span> &nbsp;{e(o["fabricante"])}</div>'
            f'<div class="m">{mensaje}.</div>{extra}</div><div>{badge_estatus(o["status"])}</div></div>')


def item_carrito(p: dict, item: dict) -> str:
    reemplaza = (f" · reemplaza a <span class='mono'>{e(item['reemplaza'])}</span>" if item.get("reemplaza") else "")
    return (f'<div class="cart-row"><div><div class="n">{e(p["descripcion"])}</div>'
            f'<div class="d"><span class="mono">{e(p["pn"])}</span>{reemplaza} · {dinero(p["precio_usd"])} c/u · '
            f'{num(p["stock"])} en stock</div></div></div>')


def total(etiqueta: str, valor: str) -> str:
    return f'<div class="total-bar"><div class="l">{e(etiqueta)}</div><div class="v">{valor}</div></div>'


def vacio(titulo: str, texto: str) -> str:
    return f'<div class="empty-state"><b>{e(titulo)}</b>{e(texto)}</div>'


ESTADO_LISTA = {"ok": ("Disponible", "s-ok"), "stock": ("Stock insuficiente", "s-warn"),
                "migrar": ("Migrar", "s-warn"), "cambios": ("Migrar con cambios", "s-warn"),
                "sin": ("Sin reemplazo", "s-crit"), "no_encontrado": ("No encontrado", "s-neutral")}


def tabla_lista(reporte: dict) -> str:
    cuerpo = ""
    for r in reporte["filas"]:
        txt, cls = ESTADO_LISTA[r["estado"]]
        equipo = f"<small>{e(r['equipo'])}</small>" if r.get("equipo") else ""
        if r["pn"]:
            pieza = f"<b>{e(r['descripcion'])}</b><small><span class='mono'>{e(r['pn'])}</span></small>{equipo}"
        else:
            pieza = f"<b>{e(r['texto'])}</b>{equipo}"
        s = r["sustituto"]
        accion = ""
        if s:
            accion = (f"{badge_grado(s['grado'])}<small style='margin-top:4px'><b>{e(s['descripcion'])}</b> · "
                      f"<span class='mono'>{e(s['pn'])}</span></small>")
        nota = f"<small>{e(r['nota'])}</small>" if r.get("nota") else ""
        costo = dinero(r["costo_usd"], False) if r["costo_usd"] is not None else "—"
        faltan = f"<small>faltan {r['faltante']:,}</small>" if r["faltante"] and r["estado"] != "sin" else ""
        cuerpo += (f"<tr><td>{pieza}</td><td><span class='badge {cls}'>{txt}</span>{nota}</td><td>{accion}</td>"
                   f"<td class='r'>{r['cantidad']:,}</td><td class='r'>{costo}{faltan}</td></tr>")
    return ("<div class='card' style='padding:6px 10px'><div class='tw'><table class='t'><tr><th>Pieza</th><th>Resultado</th>"
            "<th>Reemplazo</th><th class='r'>Cant.</th><th class='r'>Costo</th></tr>" + cuerpo + "</table></div></div>")


def tarjeta_alerta(a: dict) -> str:
    o, rec = a["original"], a["rec"]
    clientes = "".join(f'<span class="chip">{e(c["cliente"])} · {c["unidades"]:,} uds</span>' for c in a["clientes"])
    nuevo = '<span class="tag-new">Nuevo en catálogo</span> ' if a["nuevo"] else ""
    if rec:
        destino = (f'<div>{badge_grado(rec["grado"])}<div class="n" style="margin-top:4px">{e(rec["descripcion"])}</div>'
                   f'<div class="d"><span class="mono">{e(rec["pn"])}</span> · {dinero(rec["precio_usd"])} c/u</div></div>')
        monto = (f'<div class="money"><div class="v">{dinero(a["oportunidad_usd"], False)}</div>'
                 '<div class="l">venta posible</div></div>')
    else:
        destino = ('<div><span class="badge g-X"><span class="k">X</span>Sin reemplazo</span>'
                   '<div class="d" style="margin-top:4px">Escalar a abastecimiento</div></div>')
        monto = '<div class="money"><div class="v">—</div><div class="l">riesgo de perder al cliente</div></div>'
    motivos = ""
    for m in a["motivos"]:
        tipo = "opp" if m.startswith("Nuevo") else "warn" if ("Sin reemplazo" in m or "no alcanza" in m) else ""
        motivos += aviso(m, tipo)
    n = len(a["clientes"])
    clase = "al nuevo" if a["nuevo"] else "al"
    return (f'<div class="{clase}"><div class="eyebrow">{nuevo}{n} {"cliente" if n == 1 else "clientes"} · '
            f'{a["unidades"]:,} unidades instaladas</div>'
            f'<div class="flow"><div><div class="n">{e(o["descripcion"])}</div><div class="d"><span class="mono">'
            f'{e(o["pn"])}</span> {badge_estatus(o["status"])}</div></div><div class="arrow">→</div>{destino}{monto}</div>'
            f'<div class="who">{clientes}</div>{motivos}</div>')


# Mientras el motor o el agente buscan, una luz recorre el borde de la barra (se quita sola en el rerun).
BUSCANDO = ('<style>.st-key-barra [data-testid="stChatInput"] > div{background:linear-gradient(var(--surface),var(--surface)) '
            'padding-box, conic-gradient(from var(--angulo), var(--borde) 0 60%, var(--borde-fuerte) 80%, var(--borde) 96%) '
            'border-box; animation:recorrer 2.4s linear infinite;}</style>')
