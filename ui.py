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
.row{display:flex; flex-wrap:wrap; align-items:flex-start; justify-content:space-between; gap:8px 16px;}
.row > :first-child{flex:1 1 15rem; min-width:0;}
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
/* flex con wrap y no grid: la tarjeta va dentro de una columna de Streamlit y el @media no ve su ancho real */
.alt{display:flex; flex-wrap:wrap; align-items:center; gap:8px 14px; padding:11px 16px;
  border:1px solid var(--line); border-radius:12px; background:var(--surface); margin-top:8px;}
.alt > :nth-child(2){flex:1 1 15rem; min-width:0;}
.alt .n{font-size:14px; font-weight:600; color:var(--ink);}
.alt .d{font-size:12.5px; color:var(--ink2); margin-top:2px;}
.alt .p{margin-left:auto; text-align:right; font-size:14px; font-weight:650; color:var(--ink); white-space:nowrap;}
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

/* ---------- vista cliente ---------- */
.search-hero{padding:56px 0 22px; text-align:center;}
.search-hero h1{font-size:36px; line-height:44px; font-weight:320; letter-spacing:0; color:var(--ink); margin:0 0 10px; padding:0;}
.search-hero p{font-size:14px; color:var(--ink2); margin:0 auto; max-width:560px; line-height:1.5;}
.obs{display:flex; flex-wrap:wrap; gap:8px 16px; align-items:flex-start; justify-content:space-between; background:var(--surface);
  border:1px solid var(--line); border-left:3px solid var(--crit); border-radius:14px; padding:14px 18px; margin:16px 0 6px;}
.obs > :first-child{flex:1 1 15rem; min-width:0;}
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

/* ---------- KPIs ---------- */
.kpis{display:grid; grid-template-columns:repeat(4,minmax(0,1fr)); gap:12px; margin:6px 0 8px;}
.kpi{background:var(--surface); border:1px solid var(--line); border-radius:14px; padding:14px 16px;}
.kpi .l{font-size:12.5px; color:var(--ink2);}
.kpi .v{font-size:26px; font-weight:650; color:var(--ink); margin-top:4px; line-height:1.15;}
.kpi .d{font-size:12px; color:var(--muted); margin-top:4px;}
.kpi .d.good{color:var(--good-text);}

/* ---------- Emerson interno: el lenguaje del buscador, sin cajas de tablero ---------- */
@keyframes subir{from{opacity:0; transform:translateY(8px);} to{opacity:1; transform:none;}}
@keyframes crecer{from{transform:scaleX(0);} to{transform:scaleX(1);}}
.int-hero{text-align:center; padding:22px 0 22px; animation:subir .45s cubic-bezier(.2,.7,.2,1) both;}
.int-hero .eyebrow{color:var(--borde-fuerte);}
.int-hero h1{font-size:40px; line-height:48px; font-weight:300; letter-spacing:-.01em; color:var(--ink); margin:8px auto 10px;
  padding:0; max-width:820px;}
.int-hero h1 b{font-weight:500; color:var(--accent); background:linear-gradient(100deg,var(--accent),#3f9bf0);
  -webkit-background-clip:text; background-clip:text; -webkit-text-fill-color:transparent;}
.int-hero [data-testid="stHeaderActionElements"], .int-sec [data-testid="stHeaderActionElements"]{display:none;}
.int-hero p{font-size:14px; line-height:1.55; color:var(--ink2); margin:0 auto; max-width:620px;}
.int-tag{display:inline-block; font-size:12px; color:var(--ink2); background:var(--wash); border-radius:999px; padding:3px 12px;
  margin-top:12px;}
.int-sec{text-align:center; margin:44px 0 16px;}
.int-sec h2{font-size:24px; line-height:32px; font-weight:320; color:var(--ink); margin:0 0 4px; padding:0;}
.int-sec p{font-size:13.5px; line-height:1.5; color:var(--ink2); margin:0 auto; max-width:620px;}
.panel, .st-key-panel_alertas{background:rgba(255,255,255,.84); border:1px solid #dde8f4; border-radius:24px;
  box-shadow:0 1px 2px rgba(18,72,133,.05), 0 18px 40px -26px rgba(18,72,133,.30);}
.panel{padding:6px 24px; margin:10px 0 14px; animation:subir .5s .06s cubic-bezier(.2,.7,.2,1) both;}
.panel .eyebrow{padding:14px 0 6px;}
.st-key-panel_alertas{padding:4px 24px; gap:0;}
.dos{display:grid; grid-template-columns:minmax(0,3fr) minmax(0,2fr); gap:14px; align-items:start;}
.dos.par{grid-template-columns:repeat(2,minmax(0,1fr));}
.dos .panel{margin:0;}

/* píldoras de filtro */
[class*="st-key-seg_"]{margin:0 0 6px;}
[class*="st-key-seg_"] button{background:transparent !important; border:0 !important; border-radius:9999px !important;
  color:var(--ink2); min-height:34px; padding:0 14px; box-shadow:none !important;}
[class*="st-key-seg_"] button:hover{color:var(--ink); background:var(--wash) !important;}
[class*="st-key-seg_"] button[aria-checked="true"]{background:#e3eefc !important; color:var(--borde-fuerte) !important;}
[class*="st-key-seg_"] button[aria-checked="true"] p{font-weight:600;}
[class*="st-key-seg_"] p{font-size:13px;}

/* cifras sueltas y medidores */
.datos{display:flex; justify-content:center; flex-wrap:wrap; row-gap:12px; margin:0 auto 24px; animation:subir .5s .04s both;}
.dato{padding:2px 32px; border-left:1px solid var(--line); text-align:center;}
.dato:first-child{border-left:0;}
.dato .v{font-size:26px; font-weight:300; color:var(--ink); line-height:1.2; font-variant-numeric:tabular-nums; white-space:nowrap;}
.dato .l{font-size:12px; color:var(--muted); margin-top:2px;}
.medidor{height:4px; border-radius:4px; background:var(--wash); overflow:hidden; margin-top:6px;}
.medidor i{display:block; height:100%; border-radius:4px; background:var(--accent); transform-origin:left;
  animation:crecer .7s cubic-bezier(.2,.7,.2,1) both;}
.ltr{display:inline-flex; align-items:center; justify-content:center; flex:none; width:22px; height:22px; border-radius:50%;
  border:1px solid; font-size:11.5px; font-weight:700; line-height:1;}
.ltr.fab{box-shadow:0 0 0 2px #fff, 0 0 0 3.5px var(--borde-fuerte);}
.ley{display:flex; justify-content:center; flex-wrap:wrap; gap:6px 18px; font-size:12px; color:var(--ink2); margin:0 0 14px;}
.ley span{display:inline-flex; align-items:center; gap:7px;}

/* fila pieza → reemplazo */
.fa{display:grid; grid-template-columns:minmax(0,1fr) 24px minmax(0,1fr) 118px; gap:14px; align-items:center;}
.fa .flecha{color:var(--muted); text-align:center; font-size:15px;}
.fa .n{font-size:13.5px; font-weight:600; color:var(--ink); line-height:1.3;}
.fa .d{font-size:12px; color:var(--muted); margin-top:3px; line-height:1.5;}
.fa .dest{display:flex; gap:10px; align-items:flex-start; min-width:0;}
.fa .monto{text-align:right; min-width:0;}
.fa .monto .v{font-size:19px; font-weight:400; color:var(--ink); line-height:1.2; font-variant-numeric:tabular-nums; white-space:nowrap;}
.fa .monto .v.riesgo{font-size:14px; font-weight:600; color:var(--crit-text);}
.fa .monto .s{font-size:11.5px; color:var(--muted); margin-top:1px;}
.fa-pie{display:flex; flex-wrap:wrap; gap:3px 14px; font-size:12px; color:var(--ink2); margin-top:9px; line-height:1.5;}
.fa-pie b{font-weight:600; color:var(--ink); font-variant-numeric:tabular-nums;}
.fa-pie .nota{display:inline-flex; align-items:center; gap:6px; color:var(--muted);}
.fa-pie .nota i{width:6px; height:6px; border-radius:50%; background:var(--line);}
.fa-pie .nota.warn{color:var(--warn-text);} .fa-pie .nota.warn i{background:var(--warn);}
.fa-pie .nota.opp{color:var(--accent);} .fa-pie .nota.opp i{background:var(--accent);}
.renglon{padding:14px 0; border-bottom:1px solid var(--line-soft);}
.renglon:last-child{border-bottom:0;}
[class*="st-key-alerta_"]{padding:14px 0 14px; border-bottom:1px solid var(--line-soft); gap:0;}
[class*="st-key-alerta_"] [data-testid="stHorizontalBlock"]{align-items:center;}
[class*="st-key-acc_"]{gap:6px;}
[class*="st-key-acc_"] button{background:var(--wash); border:0; color:var(--ink2); min-height:32px; padding:0 12px;}
[class*="st-key-acc_"] button:hover{background:#e3eefc; color:var(--borde-fuerte);}
[class*="st-key-acc_"] button p{font-size:12.5px;}
.ent{display:grid; grid-template-columns:52px minmax(0,1fr) auto; gap:12px; align-items:center; padding:9px 0;
  border-top:1px solid var(--line-soft); font-size:13px;}
.ent .h{font-size:12px; color:var(--muted); font-variant-numeric:tabular-nums;}
.ent b{font-weight:600; color:var(--ink);}
.ent small{display:block; color:var(--muted); font-size:12px; margin-top:1px;}

/* mapa de sustitución */
.mp{padding:4px 20px;}
.mp-b{display:grid; grid-template-columns:124px minmax(0,1fr) 136px minmax(0,1fr); padding:12px 0; border-bottom:1px solid var(--line-soft);}
.mp-b:last-child{border-bottom:0;}
.mp-cat{font-size:12px; font-weight:600; color:var(--muted); padding:12px 8px 0 0; line-height:1.4;}
.mp-col{display:flex; flex-direction:column; justify-content:center; min-width:0;}
.mp-n{height:52px; display:flex; flex-direction:column; justify-content:center; min-width:0; padding:0 10px; border-radius:12px;
  transition:background .15s;}
.mp-n:hover{background:#eef5fe;}
.mp-izq .mp-n{text-align:right;}
.mp-n .t{font-size:13px; font-weight:600; color:var(--ink); white-space:nowrap; overflow:hidden; text-overflow:ellipsis;}
.mp-n .s{font-size:11.5px; color:var(--muted); white-space:nowrap; overflow:hidden; text-overflow:ellipsis; margin-top:2px;}
.mp-n.sin .t{color:var(--crit-text);}
.mp-c{position:relative;}
.mp-c svg{display:block; width:100%; height:100%; overflow:visible;}
.mp-c path{fill:none; stroke-width:1.5; vector-effect:non-scaling-stroke; opacity:.5; transition:opacity .15s;}
.mp-c path.top{stroke-width:2.25; opacity:.95;}
.mp-c .ltr{position:absolute; transform:translate(-50%,-50%); background-clip:padding-box; transition:opacity .15s;}
.ancla{position:absolute; width:7px; height:7px; border-radius:50%; background:#fff; border:1.5px solid #9db4cc; transform:translate(-50%,-50%);}
.k-A{stroke:#0ca30c;} .k-B{stroke:#2a78d6;} .k-C{stroke:#eda100;} .k-X{stroke:#d03b3b;}
.mp-m{display:none;}
.mp-b:has(.o0:hover) :is(path,.ltr):not(.l0), .mp-b:has(.o1:hover) :is(path,.ltr):not(.l1),
.mp-b:has(.o2:hover) :is(path,.ltr):not(.l2), .mp-b:has(.d0:hover) :is(path,.ltr):not(.m0),
.mp-b:has(.d1:hover) :is(path,.ltr):not(.m1), .mp-b:has(.d2:hover) :is(path,.ltr):not(.m2){opacity:.1;}

/* parte de un todo, comparaciones y especificaciones */
.pg{max-width:720px; margin:0 auto 26px; animation:subir .5s .04s both;}
.pg-b{display:flex; gap:2px;}
.pg-s{min-width:0;}
.pg-s i{display:block; height:8px; border-radius:4px; transform-origin:left; animation:crecer .7s cubic-bezier(.2,.7,.2,1) both;}
.pg-s span{display:block; font-size:12px; color:var(--ink2); margin-top:7px; white-space:nowrap;}
.pg-s b{font-weight:600; color:var(--ink);}
.cmp-ley{display:flex; gap:16px; font-size:12px; color:var(--ink2); padding:16px 0 4px;}
.cmp-ley i{display:inline-block; width:10px; height:10px; border-radius:50%; margin-right:6px; vertical-align:-1px;}
.cmp-g{padding:12px 0; border-bottom:1px solid var(--line-soft);}
.cmp-g:last-child{border-bottom:0;}
.cmp-g .t{font-size:13px; font-weight:600; color:var(--ink); margin-bottom:2px;}
.cmp-r{display:grid; grid-template-columns:minmax(0,1fr) 50px; gap:10px; align-items:center; margin-top:6px;}
.cmp-r .tr{height:6px; border-radius:4px; background:var(--wash); overflow:hidden;}
.cmp-r .tr i{display:block; height:100%; border-radius:4px; transform-origin:left; animation:crecer .8s cubic-bezier(.2,.7,.2,1) both;}
.cmp-r .v{font-size:12.5px; color:var(--ink); text-align:right; font-variant-numeric:tabular-nums;}
.fr{display:flex; justify-content:space-between; gap:12px; font-size:13px; color:var(--ink2); padding:9px 0;
  border-bottom:1px solid var(--line-soft);}
.fr:last-child{border-bottom:0;}
.fr b{font-weight:600; color:var(--ink); font-variant-numeric:tabular-nums;}
.fr.mal b{color:var(--crit-text);}
.txt{font-size:13.5px; line-height:1.55; color:var(--ink2); padding-bottom:16px;}
.txt b{font-weight:600; color:var(--ink);}
.q{display:grid; grid-template-columns:150px minmax(0,1fr); gap:14px; padding:11px 0; border-bottom:1px solid var(--line-soft); font-size:13px;}
.q:last-child{border-bottom:0;}
.q .d{color:var(--ink2); line-height:1.5;}
.st-key-selector{max-width:760px; margin:0 auto 6px;}
.st-key-selector .react-aria-ComboBox > [role="group"]{border-radius:32px; border:1px solid transparent; padding:8px 14px; height:auto;
  background:linear-gradient(var(--surface), var(--surface)) padding-box,
    linear-gradient(100deg, var(--borde), var(--borde-fuerte) 50%, var(--borde)) border-box;
  box-shadow:var(--shadow), 0 0 14px -2px var(--halo);}
.st-key-selector input{font-size:15px;}
.pf{padding:22px 28px 10px;}
.pf-t{font-size:26px; line-height:34px; font-weight:320; color:var(--ink); margin:4px 0 4px;}
.pf .datos{justify-content:flex-start; margin:20px 0 14px;}
.pf .dato{text-align:left; padding:2px 28px;}
.pf .dato:first-child{padding-left:0;}
.sp{display:grid; grid-template-columns:minmax(0,190px) minmax(0,210px) minmax(0,1fr); gap:16px; padding:11px 0; border-top:1px solid var(--line-soft);}
.sp .k{font-size:13px; color:var(--ink2);}
.sp .v{font-size:13.5px; font-weight:600; color:var(--ink);}
.sp .ev{font-size:12px; line-height:1.5; color:var(--muted);}
.sp .ev b{display:block; font-weight:600; color:var(--ink2);}
@media (prefers-reduced-motion: reduce){.int-hero, .panel, .datos, .pg, .medidor i, .pg-s i, .cmp-r .tr i{animation:none;}}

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
  .int-hero h1{font-size:30px; line-height:38px;}
  .dos, .dos.par{grid-template-columns:minmax(0,1fr);}
  .panel, .st-key-panel_alertas{padding-left:16px; padding-right:16px; border-radius:20px;}
  .dato{padding:2px 18px;}
  .fa{grid-template-columns:minmax(0,1fr); gap:8px;}
  .fa .flecha{display:none;}
  .fa .monto{text-align:left;}
  .mp-b{grid-template-columns:minmax(0,1fr);}
  .mp-c, .mp-der{display:none;}
  .mp-cat{padding:0 10px 4px;}
  .mp-n{height:auto; padding:6px 10px;}
  .mp-izq .mp-n{text-align:left;}
  .mp-m{display:flex; flex-wrap:wrap; gap:4px 12px; padding:2px 10px 8px; font-size:12px; color:var(--ink2);}
  .mp-m span{display:inline-flex; align-items:center; gap:5px;}
  .mp-m .ltr{width:18px; height:18px; font-size:10px;}
  .q, .sp{grid-template-columns:minmax(0,1fr); gap:4px;}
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


TIPO_CALIDAD = {"contradiccion_en_datasheet": "Contradicción en el datasheet", "datasheet_sin_aviso": "Estatus sólo en catálogo",
                "nrnd_sin_precio": "NRND con stock sin precio", "datasheet_huerfano": "Datasheet sin fila en catálogo"}


def tabla_faltantes(descartados: list[dict]) -> str:
    if not descartados:
        return ""
    filas = "".join(f"<tr><td><b>{e(d['descripcion'])}</b><small><span class='mono'>{e(d['pn'])}</span></small></td>"
                    f"<td class='l'>{e(d['motivo'])}</td></tr>" for d in descartados[:4])
    return ("<div class='eyebrow' style='margin:14px 10px 4px'>Lo más cercano y qué le falta</div>"
            f"<table class='t'>{filas}</table>")


# ---------------------------------------------------------------- Emerson interno
FILA_MAPA = 52  # alto en px de cada nodo del mapa; la curva se dibuja de centro a centro


def encabezado(seccion: str, titulo: str, texto: str, etiqueta: str | None = None) -> str:
    """`titulo` y `texto` son HTML: la cifra que importa va en <b>."""
    tag = f'<div class="int-tag">{e(etiqueta)}</div>' if etiqueta else ""
    return f'<div class="int-hero"><div class="eyebrow">{e(seccion)}</div><h1>{titulo}</h1><p>{texto}</p>{tag}</div>'


def seccion(titulo: str, texto: str = "") -> str:
    return f'<div class="int-sec"><h2>{e(titulo)}</h2><p>{e(texto)}</p></div>'


def datos(items: list[tuple[str, str]]) -> str:
    """items: (valor, etiqueta)."""
    celdas = "".join(f'<div class="dato"><div class="v">{v}</div><div class="l">{e(l)}</div></div>' for v, l in items)
    return f'<div class="datos">{celdas}</div>'


def letra(grado: str, fabricante: bool = False, clases: str = "", estilo: str = "") -> str:
    titulo = GRADO_TXT[grado] + (" · lo recomienda el fabricante" if fabricante else "")
    posicion = f' style="{estilo}"' if estilo else ""
    return f'<span class="ltr g-{grado}{" fab" if fabricante else ""} {clases}" title="{e(titulo)}"{posicion}>{grado}</span>'


def _estatus_corto(status: str) -> str:
    return ESTATUS.get(status, (status,))[0].split(" · ")[0]


def _medidor(valor: float, mayor: float) -> str:
    return f'<div class="medidor"><i style="width:{100 * valor / (mayor or 1):.1f}%"></i></div>'


def _pieza(titulo: str, pn: str, detalle: str) -> str:
    return f'<div class="n">{e(titulo)}</div><div class="d"><span class="mono">{e(pn)}</span> &nbsp;{detalle}</div>'


def _flujo(origen: str, grado: str, destino: str, derecha: str) -> str:
    return (f'<div class="fa"><div>{origen}</div><div class="flecha">→</div>'
            f'<div class="dest">{letra(grado)}<div>{destino}</div></div><div class="monto">{derecha}</div></div>')


def fila_alerta(a: dict, mayor: float) -> str:
    o, rec = a["original"], a["rec"]
    origen = _pieza(o["descripcion"], o["pn"], e(_estatus_corto(o["status"])))
    if rec:
        destino = _pieza(rec["descripcion"], rec["pn"], f'{dinero(rec["precio_usd"])} c/u')
        derecha = (f'<div class="v">{dinero(a["oportunidad_usd"], False)}</div><div class="s">venta posible</div>'
                   + _medidor(a["oportunidad_usd"], mayor))
    else:
        destino = '<div class="n">Sin reemplazo</div><div class="d">Escalar a abastecimiento</div>'
        derecha = f'<div class="v riesgo">En riesgo</div><div class="s">{a["unidades"]:,} unidades</div>'
    pie = "<span>" + " · ".join(f'{e(c["cliente"])} <b>{c["unidades"]:,}</b>' for c in a["clientes"]) + "</span>"
    for m in a["motivos"]:
        if "Sin reemplazo" not in m:  # eso ya lo dice el destino
            tipo = "opp" if m.startswith("Nuevo") else "warn" if "no alcanza" in m else ""
            pie += f'<span class="nota {tipo}"><i></i>{e(m)}</span>'
    return _flujo(origen, rec["grado"] if rec else "X", destino, derecha) + f'<div class="fa-pie">{pie}</div>'


def entrantes(solicitudes: list[dict]) -> str:
    filas = ""
    for s in reversed(solicitudes):
        pn = f'<span class="mono">{e(s["pn"])}</span>' if s["pn"] else ""
        filas += (f'<div class="ent"><span class="h">{e(s["hora"])}</span><div><b>{e(s["tipo"])}</b>'
                  f'<small>{e(s["detalle"])}</small></div><div>{pn}</div></div>')
    return f'<div class="panel"><div class="eyebrow">Solicitudes de clientes · {len(solicitudes)}</div>{filas}</div>'


def leyenda_mapa() -> str:
    grados = "".join(f'<span>{letra(g)}{GRADO_TXT[g]}</span>' for g in "ABCX")
    return f'<div class="ley">{grados}<span>{letra("B", True)}Lo recomienda el fabricante</span></div>'


def _punto(y1: float, y2: float, t: float) -> tuple[float, float]:
    """Punto de la curva M0,y1 C50,y1 50,y2 100,y2 en t, para poner la letra del grado sobre el enlace."""
    u = 1 - t
    return 150 * t * u + 100 * t ** 3, (u ** 3 + 3 * u * u * t) * y1 + (3 * u * t * t + t ** 3) * y2


def _bloque_mapa(b: dict) -> str:
    origenes, destinos, enlaces = b["origenes"], b["destinos"], b["enlaces"]
    derecha = max(len(destinos), 1)
    alto = max(len(origenes), derecha) * FILA_MAPA

    def centro(i: int, n: int) -> float:
        return (alto - n * FILA_MAPA) / 2 + (i + .5) * FILA_MAPA

    varios = len(origenes) > 1
    trazos = letras = ""
    for x in enlaces:
        y1, y2 = centro(x["o"], len(origenes)), centro(x["d"], derecha)
        clases = f'l{x["o"]} m{x["d"]}'
        trazos += (f'<path class="k-{x["grado"]} {clases}{" top" if x["mejor"] else ""}" '
                   f'd="M0 {y1} C50 {y1} 50 {y2} 100 {y2}"></path>')
        # La letra va donde las curvas ya se separaron: cerca del origen si llegan a lo mismo, cerca del destino si salen de una pieza.
        px, py = _punto(y1, y2, .2 + .26 * (x["d"] % 2) if varios else .8 if derecha > 1 else .5)
        letras += letra(x["grado"], x["fabricante"], clases, f"left:{px:.1f}%;top:{py:.1f}px")
    if not destinos:
        for i in range(len(origenes)):
            y1, y2 = centro(i, len(origenes)), centro(0, 1)
            trazos += f'<path class="k-X l{i} m0" d="M0 {y1} C50 {y1} 50 {y2} 100 {y2}"></path>'
        letras = letra("X", False, "l0 m0", f"left:50%;top:{centro(0, 1):.1f}px")
    anclas = "".join(f'<i class="ancla" style="left:0;top:{centro(i, len(origenes))}px"></i>' for i in range(len(origenes)))
    anclas += "".join(f'<i class="ancla" style="left:100%;top:{centro(j, derecha)}px"></i>' for j in range(derecha))
    izquierda = ""
    for i, p in enumerate(origenes):
        movil = "".join(f'<span>{letra(x["grado"])}{e(destinos[x["d"]]["pn"])}</span>' for x in enlaces if x["o"] == i)
        izquierda += (f'<div class="mp-n o{i}"><div class="t">{e(p["descripcion"])}</div><div class="s">{e(p["pn"])} · '
                      f'{e(_estatus_corto(p["status"]))}</div></div><div class="mp-m">{movil or "Sin sustituto activo"}</div>')
    descartados = f'Descartados: {e(", ".join(b["descartados"]))}' if b["descartados"] else "Sin candidatos en la categoría"
    nodos = "".join(f'<div class="mp-n d{j}"><div class="t">{e(d["descripcion"])}</div><div class="s">{e(d["pn"])} · '
                    f'{dinero(d["precio_usd"], False)} · {num(d["stock"])} en stock</div></div>' for j, d in enumerate(destinos))
    nodos = nodos or f'<div class="mp-n sin d0"><div class="t">Sin sustituto activo</div><div class="s">{descartados}</div></div>'
    return (f'<div class="mp-b"><div class="mp-cat">{e(b["categoria"])}</div><div class="mp-col mp-izq">{izquierda}</div>'
            f'<div class="mp-c" style="height:{alto}px"><svg viewBox="0 0 100 {alto}" preserveAspectRatio="none">{trazos}</svg>'
            f'{anclas}{letras}</div><div class="mp-col mp-der">{nodos}</div></div>')


def mapa(bloques: list[dict]) -> str:
    """bloques: {categoria, origenes, destinos, enlaces: [{o, d, grado, mejor, fabricante}], descartados}."""
    return f'<div class="panel mp">{"".join(_bloque_mapa(b) for b in bloques)}</div>'


def barra_grados(conteo: dict[str, int]) -> str:
    """Las piezas no activas por el grado de su mejor sustituto."""
    celdas = "".join(f'<div class="pg-s" style="flex:{conteo[g]} 1 0"><i style="background:{COLOR_GRADO[g]}"></i>'
                     f'<span><b>{g} · {conteo[g]}</b> {e(GRADO_TXT[g].lower())}</span></div>' for g in "ABCX" if conteo.get(g))
    return f'<div class="pg"><div class="pg-b">{celdas}</div></div>'


def lista_inventario(filas: list[dict]) -> str:
    mayor = max((f["valor"] for f in filas), default=0)
    cuerpo = ""
    for f in filas:
        origen = _pieza(f["desc"], f["pn"], e(_estatus_corto(f["status"])))
        if f["sustituto"]:
            destino = _pieza(f["sustituto_desc"], f["sustituto"], f'{dinero(f["precio"])} c/u')
            derecha = (f'<div class="v">{dinero(f["valor"], False)}</div><div class="s">{num(f["stock_sustituto"])} en stock</div>'
                       + _medidor(f["valor"], mayor))
        else:
            destino = '<div class="n">Sin sustituto en catálogo</div><div class="d">Demanda sin cubrir</div>'
            derecha = '<div class="v riesgo">Sin salida</div>'
        cuerpo += f'<div class="renglon">{_flujo(origen, f["grado"], destino, derecha)}</div>'
    return f'<div class="panel">{cuerpo}</div>'


def pendientes(compras: str, ventas: str) -> str:
    bloques = [(t, c) for t, c in (("Para compras", compras), ("Para ventas", ventas)) if c]
    celdas = "".join(f'<div class="panel"><div class="eyebrow">{t}</div><div class="txt">{c}</div></div>' for t, c in bloques)
    return f'<div class="dos par" style="margin-top:14px">{celdas}</div>'


def lista_calidad(problemas: list[dict]) -> str:
    filas = "".join(f'<div class="q"><div><span class="mono">{e(q["pn"] or "—")}</span></div><div class="d">{e(q["detalle"])}</div></div>'
                    for q in problemas)
    return f'<div class="panel">{filas}</div>'


def comparacion(metricas: list[tuple[str, float, float]], azul: str, gris: str) -> str:
    """metricas: (título, este sistema, RAG ingenuo), de 0 a 100."""
    ley = (f'<div class="cmp-ley"><span><i style="background:{azul}"></i>Este sistema</span>'
           f'<span><i style="background:{gris}"></i>RAG ingenuo</span></div>')
    cuerpo = ""
    for titulo, sistema, rag in metricas:
        filas = "".join(f'<div class="cmp-r" title="{s}: {v:.1f}%"><div class="tr"><i style="width:{v}%;background:{c}"></i></div>'
                        f'<div class="v">{v:.1f}%</div></div>'
                        for s, v, c in (("Este sistema", sistema, azul), ("RAG ingenuo", rag, gris)))
        cuerpo += f'<div class="cmp-g"><div class="t">{e(titulo)}</div>{filas}</div>'
    return f'<div class="panel">{ley}{cuerpo}</div>'


def fracciones(titulo: str, grupos: list[tuple[str, str]]) -> str:
    def mal(v: str) -> str:
        hechos, total = v.split("/")
        return " mal" if hechos != total else ""
    filas = "".join(f'<div class="fr{mal(v)}"><span>{e(k)}</span><b>{e(v)}</b></div>' for k, v in grupos)
    return f'<div class="panel"><div class="eyebrow">{e(titulo)}</div>{filas}</div>'


def ficha_tecnica(p: dict, categoria: str | None, specs: list[dict]) -> str:
    ds = p["datasheet"]["archivo"] if p.get("datasheet") else "sin datasheet"
    completitud = p["features"].get("completitud_specs") or 0
    cifras = datos([(dinero(p["precio_usd"]), "por pieza"), (num(p["stock"]), "en stock"), (f"{completitud:.0%}", "specs completas")])
    filas = "".join(f'<div class="sp"><div class="k">{e(s["etiqueta"])}</div><div class="v">{e(s["valor"])}</div>'
                    f'<div class="ev"><b>{e(s["seccion"])}</b>{e(s["evidencia"])}</div></div>' for s in specs)
    return (f'<div class="panel pf"><div class="row"><div><div class="eyebrow" style="padding:0">{e(categoria or p["categoria"])}</div>'
            f'<div class="pf-t">{e(p["descripcion"])}</div><div class="h-sub"><span class="mono">{e(p["pn"])}</span> &nbsp;'
            f'{e(p["fabricante"])} · {e(ds)}</div></div><div>{badge_estatus(p["status"])}</div></div>{cifras}{filas}</div>')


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


# Mientras el motor o el agente buscan, una luz recorre el borde de la barra (se quita sola en el rerun).
BUSCANDO = ('<style>.st-key-barra [data-testid="stChatInput"] > div{background:linear-gradient(var(--surface),var(--surface)) '
            'padding-box, conic-gradient(from var(--angulo), var(--borde) 0 60%, var(--borde-fuerte) 80%, var(--borde) 96%) '
            'border-box; animation:recorrer 2.4s linear infinite;}</style>')
