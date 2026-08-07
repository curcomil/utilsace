"""
auditar_xml.py
Auditoría completa de registros Dublin Core — todas las colecciones.
Genera un reporte HTML interactivo con tabla filtrable y gráficas.

Uso:
    python auditar_xml.py archivo.xml
    python auditar_xml.py archivo.xml --output reporte.html
"""

import re
import sys
import unicodedata
import xml.etree.ElementTree as ET
from collections import Counter, defaultdict
from datetime import datetime
from pathlib import Path

# ── Namespaces ────────────────────────────────────────────────────────────────
DC = "http://purl.org/dc/elements/1.1/"
DCTERMS = "http://purl.org/dc/terms/1.1/"


# ── Helpers ───────────────────────────────────────────────────────────────────
def normalizar_setspec(texto: str) -> str:
    if not texto:
        return ""
    texto = texto.lower()
    texto = (
        unicodedata.normalize("NFKD", texto).encode("ascii", "ignore").decode("ascii")
    )
    texto = re.sub(r"[^a-z0-9]+", "_", texto)
    return texto.strip("_")


def get_all(record, ns, local):
    return [
        e.text.strip()
        for e in record.findall(f"{{{ns}}}{local}")
        if e.text and e.text.strip()
    ]


def get_first(record, ns, local, default=""):
    v = get_all(record, ns, local)
    return v[0] if v else default


def esc(text):
    return (
        str(text)
        .replace("&", "&amp;")
        .replace("<", "&lt;")
        .replace(">", "&gt;")
        .replace('"', "&quot;")
    )


# ── Clasificación de un record ────────────────────────────────────────────────
def clasificar_record(record) -> dict:
    dc_rels = get_all(record, DC, "relation")
    dcterms_rels = get_all(record, DCTERMS, "relation")

    relaciones_clasificadas = []

    if len(set(dcterms_rels)) >= 2:
        # ── CASO 1: dcterms:relation duplicado ───────────────────────────────
        # Hay 2+ valores distintos en dcterms:relation.
        # El que su setspec coincide con algún dc:relation (sin prefijo "9999-")
        # es la SUBCOLECCIÓN; el otro es la COLECCIÓN padre.
        dc_specs = {}
        for val in dc_rels:
            raw = val.split("-", 1)[-1] if "-" in val else val
            dc_specs[normalizar_setspec(raw)] = val

        for rel in dcterms_rels:
            spec = normalizar_setspec(rel)
            if spec in dc_specs:
                relaciones_clasificadas.append(
                    {"valor": rel, "rol": "subcoleccion", "spec": spec}
                )
            else:
                relaciones_clasificadas.append(
                    {"valor": rel, "rol": "coleccion", "spec": spec}
                )

    else:
        # ── CASO 2: dcterms:relation NO duplicado (1 solo valor único) ───────
        # El único dcterms:relation es la COLECCIÓN padre.
        # Cada dc:relation (formato "9999-<tema>") es una SUBCOLECCIÓN temática.
        if dcterms_rels:
            relaciones_clasificadas.append(
                {
                    "valor": dcterms_rels[0],
                    "rol": "coleccion",
                    "spec": normalizar_setspec(dcterms_rels[0]),
                }
            )
        for val in dc_rels:
            raw = val.split("-", 1)[-1] if "-" in val else val
            label = raw.replace("_", " ").title()  # legible en la UI
            relaciones_clasificadas.append(
                {
                    "valor": label,
                    "rol": "subcoleccion",
                    "spec": normalizar_setspec(raw),
                    "dc_raw": val,  # valor original dc:relation
                }
            )

    identifiers = get_all(record, DC, "identifier")
    hdl = next((i for i in identifiers if i.startswith("hdl:")), "")
    streams = next((i for i in identifiers if i.isdigit()), "")
    others = [i for i in identifiers if not i.startswith("hdl:") and not i.isdigit()]

    subcols = [
        x["valor"] for x in relaciones_clasificadas if x["rol"] == "subcoleccion"
    ]
    cols = [x["valor"] for x in relaciones_clasificadas if x["rol"] == "coleccion"]

    return {
        "title": get_first(record, DC, "title"),
        "date": get_first(record, DC, "date"),
        "type": get_first(record, DC, "type"),
        "description": get_first(record, DC, "description"),
        "source": get_first(record, DC, "source"),
        "spatial": get_first(record, DCTERMS, "spatial"),
        "extent": get_first(record, DCTERMS, "extent"),
        "hdl": hdl,
        "streams_id": streams,
        "record_streams": record.get("streams", ""),
        "others": others,
        "dc_relations": dc_rels,
        "relaciones": relaciones_clasificadas,
        "subcolecciones": subcols,
        "colecciones": cols,
        "inconsistencias": [],
    }


def detectar_inconsistencias(r: dict) -> list[str]:
    issues = []
    if not r["hdl"]:
        issues.append("Sin identificador HDL")
    if not r["date"]:
        issues.append("Sin fecha (dc:date)")
    if not r["title"]:
        issues.append("Sin título (dc:title)")
    if not r["description"]:
        issues.append("Sin descripción (dc:description)")
    if not r["source"]:
        issues.append("Sin fuente (dc:source)")
    if not r["extent"]:
        issues.append("Sin extensión (dcterms:extent)")
    if (
        r["streams_id"]
        and r["record_streams"]
        and r["streams_id"] not in r["record_streams"]
    ):
        issues.append(f"streams attr no coincide con identifier numérico")
    subcols = [x for x in r["relaciones"] if x["rol"] == "subcoleccion"]
    if len(subcols) == 0:
        issues.append("Sin subcolección identificada")
    if len([x for x in r["relaciones"] if x["rol"] == "coleccion"]) == 0:
        issues.append("Sin colección padre")
    return issues


# ── HTML ──────────────────────────────────────────────────────────────────────
def build_html(records: list[dict], source_file: str) -> str:
    total = len(records)
    with_issues = sum(1 for r in records if r["inconsistencias"])
    ok = total - with_issues

    # Conteos para gráficas
    subcol_counts = Counter()
    col_counts = Counter()
    type_counts = Counter()
    issue_counts = Counter()
    year_counts = Counter()

    for r in records:
        for s in r["subcolecciones"]:
            subcol_counts[s] += 1
        for c in r["colecciones"]:
            col_counts[c] += 1
        type_counts[r["type"] or "(sin tipo)"] += 1
        for issue in r["inconsistencias"]:
            issue_counts[issue] += 1
        if r["date"] and len(r["date"]) >= 4:
            year_counts[r["date"][:4]] += 1

    # Preparar datos JSON para Chart.js
    import json

    subcol_data = dict(subcol_counts.most_common())
    col_data = dict(col_counts.most_common())
    type_data = dict(type_counts.most_common())
    issue_data = dict(issue_counts.most_common())
    year_data = dict(sorted(year_counts.items()))

    # Filas de la tabla
    rows_html = []
    for i, r in enumerate(records, 1):
        rels_html = ""
        for x in r["relaciones"]:
            badge = "sub" if x["rol"] == "subcoleccion" else "col"
            rels_html += f'<span class="badge {badge}">{esc(x["valor"])}</span> '
        issues = r["inconsistencias"]
        issues_html = (
            "".join(f'<span class="badge issue">{esc(p)}</span>' for p in issues)
            if issues
            else '<span class="ok-mark">✓</span>'
        )
        row_cls = "issue-row" if issues else ""
        desc = r["description"]
        desc_short = (desc[:100] + "…") if len(desc) > 100 else desc
        rows_html.append(f"""<tr class="{row_cls}" data-issues="{len(issues)}"
            data-col="{esc(r['colecciones'][0] if r['colecciones'] else '')}"
            data-sub="{esc(r['subcolecciones'][0] if r['subcolecciones'] else '')}">
          <td>{i}</td>
          <td class="td-title" title="{esc(r['title'])}">{esc(r['title'][:60])}{'…' if len(r['title'])>60 else ''}</td>
          <td>{esc(r['date'])}</td>
          <td><span class="badge type">{esc(r['type'])}</span></td>
          <td>{rels_html}</td>
          <td><code class="hdl">{esc(r['hdl'])}</code></td>
          <td>{esc(r['extent'])}</td>
          <td class="td-desc" title="{esc(r['description'])}">{esc(desc_short)}</td>
          <td>{"".join(f'<a class="src" href="{esc(r["source"])}" target="_blank">🔗</a>' if r["source"] else "")}</td>
          <td>{issues_html}</td>
        </tr>""")

    rows_str = "\n".join(rows_html)

    return f"""<!DOCTYPE html>
<html lang="es">
<head>
<meta charset="UTF-8">
<meta name="viewport" content="width=device-width,initial-scale=1">
<title>Auditoría XML · Colecciones Digitales</title>
<script src="https://cdnjs.cloudflare.com/ajax/libs/Chart.js/4.4.1/chart.umd.min.js"></script>
<style>
*{{box-sizing:border-box;margin:0;padding:0}}
:root{{
  --bg:#0f1117;--surface:#1a1d27;--surface2:#22263a;--border:#2e3350;
  --text:#e2e8f0;--muted:#7c85a2;--accent:#3a86ff;--green:#2ec4b6;
  --warn:#ff6b6b;--yellow:#ffd166;--purple:#b48af7;
  --font:'Inter','Segoe UI',system-ui,sans-serif;
}}
body{{font-family:var(--font);background:var(--bg);color:var(--text);min-height:100vh}}
a{{color:var(--accent)}}

/* HEADER */
header{{background:var(--surface);border-bottom:1px solid var(--border);padding:1.2rem 2rem;display:flex;align-items:center;gap:1rem}}
header h1{{font-size:1.2rem;font-weight:700;letter-spacing:-.02em}}
header p{{font-size:.78rem;color:var(--muted);margin-top:.2rem}}
.dot{{width:10px;height:10px;border-radius:50%;background:var(--accent);flex-shrink:0}}

/* NAV TABS */
nav{{background:var(--surface);border-bottom:1px solid var(--border);display:flex;gap:0;padding:0 2rem}}
nav button{{background:none;border:none;color:var(--muted);padding:.75rem 1.2rem;font-size:.85rem;cursor:pointer;border-bottom:2px solid transparent;transition:.15s}}
nav button:hover{{color:var(--text)}}
nav button.active{{color:var(--accent);border-bottom-color:var(--accent)}}

/* PANELS */
.panel{{display:none;padding:1.5rem 2rem}}
.panel.active{{display:block}}

/* STAT CARDS */
.stats{{display:flex;flex-wrap:wrap;gap:1rem;margin-bottom:1.5rem}}
.stat{{background:var(--surface);border:1px solid var(--border);border-radius:10px;padding:1rem 1.4rem;min-width:150px;flex:1}}
.stat .n{{font-size:2rem;font-weight:800;line-height:1}}
.stat .l{{font-size:.7rem;text-transform:uppercase;letter-spacing:.07em;color:var(--muted);margin-top:.3rem}}
.n-blue{{color:var(--accent)}}.n-green{{color:var(--green)}}.n-red{{color:var(--warn)}}.n-yellow{{color:var(--yellow)}}

/* CHARTS GRID */
.charts-grid{{display:grid;grid-template-columns:repeat(auto-fit,minmax(340px,1fr));gap:1.2rem;margin-bottom:1.5rem}}
.chart-card{{background:var(--surface);border:1px solid var(--border);border-radius:10px;padding:1.2rem}}
.chart-card h3{{font-size:.82rem;text-transform:uppercase;letter-spacing:.07em;color:var(--muted);margin-bottom:1rem}}
.chart-card canvas{{max-height:240px}}

/* CONTROLS */
.controls{{display:flex;flex-wrap:wrap;gap:.6rem;margin-bottom:1rem;align-items:center}}
.controls input,.controls select{{
  background:var(--surface2);border:1px solid var(--border);
  color:var(--text);padding:.5rem .9rem;border-radius:6px;font-size:.83rem;outline:none
}}
.controls input{{flex:1;min-width:200px}}
.controls input:focus,.controls select:focus{{border-color:var(--accent)}}
#visible-count{{font-size:.8rem;color:var(--muted);margin-left:auto}}

/* TABLE */
.tbl-wrap{{overflow-x:auto;border-radius:10px;border:1px solid var(--border)}}
table{{width:100%;border-collapse:collapse;font-size:.8rem}}
thead{{background:var(--surface2)}}
th{{padding:.7rem .9rem;text-align:left;font-weight:600;font-size:.72rem;text-transform:uppercase;
    letter-spacing:.06em;color:var(--muted);cursor:pointer;white-space:nowrap;user-select:none}}
th:hover{{color:var(--text)}}
th.sorted-asc::after{{content:' ↑'}}
th.sorted-desc::after{{content:' ↓'}}
tbody tr{{border-bottom:1px solid var(--border)}}
tbody tr:hover{{background:var(--surface2)}}
tbody tr.issue-row{{background:rgba(255,107,107,.04)}}
td{{padding:.55rem .9rem;vertical-align:middle}}
.td-title{{max-width:200px;overflow:hidden;text-overflow:ellipsis;white-space:nowrap}}
.td-desc{{max-width:220px;overflow:hidden;text-overflow:ellipsis;white-space:nowrap;color:var(--muted);font-size:.75rem}}

/* BADGES */
.badge{{display:inline-block;font-size:.68rem;padding:.15rem .5rem;border-radius:10px;font-weight:600;margin:1px 1px}}
.sub{{background:rgba(58,134,255,.15);color:#74b0ff}}
.col{{background:rgba(46,196,182,.15);color:#2ec4b6}}
.type{{background:rgba(180,138,247,.15);color:#c9a8ff}}
.issue{{background:rgba(255,107,107,.15);color:#ff8585}}
.ok-mark{{color:var(--green);font-weight:700}}
.hdl{{font-size:.72rem;color:var(--muted)}}
.src{{font-size:.85rem}}

/* HIDDEN */
.hidden{{display:none!important}}
</style>
</head>
<body>

<header>
  <div class="dot"></div>
  <div>
    <h1>Auditoría de Colecciones Digitales</h1>
    <p>{esc(source_file)} &nbsp;·&nbsp; Generado: {datetime.now().strftime('%Y-%m-%d %H:%M')}</p>
  </div>
</header>

<nav>
  <button class="active" onclick="showPanel('dashboard',this)">Dashboard</button>
  <button onclick="showPanel('tabla',this)">Tabla de registros</button>
</nav>

<!-- DASHBOARD -->
<div class="panel active" id="panel-dashboard">

  <div class="stats">
    <div class="stat"><div class="n n-blue">{total}</div><div class="l">Registros totales</div></div>
    <div class="stat"><div class="n n-green">{ok}</div><div class="l">Sin inconsistencias</div></div>
    <div class="stat"><div class="n n-red">{with_issues}</div><div class="l">Con inconsistencias</div></div>
    <div class="stat"><div class="n n-yellow">{len(subcol_counts)}</div><div class="l">Subcolecciones</div></div>
    <div class="stat"><div class="n">{len(col_counts)}</div><div class="l">Colecciones padre</div></div>
  </div>

  <div class="charts-grid">

    <div class="chart-card">
      <h3>Registros por subcolección</h3>
      <canvas id="chartSubcol"></canvas>
    </div>

    <div class="chart-card">
      <h3>Registros por colección padre</h3>
      <canvas id="chartCol"></canvas>
    </div>

    <div class="chart-card">
      <h3>Tipos de documento</h3>
      <canvas id="chartType"></canvas>
    </div>

    <div class="chart-card">
      <h3>Distribución temporal (por año)</h3>
      <canvas id="chartYear"></canvas>
    </div>

    <div class="chart-card">
      <h3>Estado de registros</h3>
      <canvas id="chartStatus"></canvas>
    </div>

    <div class="chart-card">
      <h3>Tipos de inconsistencia</h3>
      <canvas id="chartIssues"></canvas>
    </div>

  </div>
</div>

<!-- TABLA -->
<div class="panel" id="panel-tabla">
  <div class="controls">
    <input id="search" type="search" placeholder="Buscar en todos los campos…">
    <select id="filterStatus">
      <option value="all">Todos</option>
      <option value="issues">Solo con inconsistencias</option>
      <option value="ok">Solo correctos</option>
    </select>
    <select id="filterCol">
      <option value="">Todas las colecciones</option>
      {''.join(f'<option value="{esc(k)}">{esc(k)} ({v})</option>' for k,v in sorted(col_counts.items()))}
    </select>
    <select id="filterSub">
      <option value="">Todas las subcolecciones</option>
      {''.join(f'<option value="{esc(k)}">{esc(k)} ({v})</option>' for k,v in subcol_counts.most_common())}
    </select>
    <span id="visible-count">{total} registros</span>
  </div>

  <div class="tbl-wrap">
    <table id="main-table">
      <thead>
        <tr>
          <th data-col="0">#</th>
          <th data-col="1">Título</th>
          <th data-col="2">Fecha</th>
          <th data-col="3">Tipo</th>
          <th data-col="4">Relaciones (rol)</th>
          <th data-col="5">HDL / Streams</th>
          <th data-col="6">Ext.</th>
          <th data-col="7">Descripción</th>
          <th data-col="8">Fuente</th>
          <th data-col="9">Inconsistencias</th>
        </tr>
      </thead>
      <tbody>
{rows_str}
      </tbody>
    </table>
  </div>
</div>

<script>
// ── Tabs ──────────────────────────────────────────────────────────────────────
function showPanel(id, btn) {{
  document.querySelectorAll('.panel').forEach(p => p.classList.remove('active'));
  document.querySelectorAll('nav button').forEach(b => b.classList.remove('active'));
  document.getElementById('panel-' + id).classList.add('active');
  btn.classList.add('active');
}}

// ── Paletas ───────────────────────────────────────────────────────────────────
const COLORS = [
  '#3a86ff','#2ec4b6','#ff6b6b','#ffd166','#b48af7',
  '#06d6a0','#ef476f','#f78c6c','#80cbc4','#ce93d8'
];
Chart.defaults.color = '#7c85a2';
Chart.defaults.borderColor = '#2e3350';
const baseOpts = {{
  responsive:true,
  plugins:{{legend:{{display:false}},tooltip:{{backgroundColor:'#22263a',borderColor:'#2e3350',borderWidth:1}}}},
  scales:{{
    x:{{ticks:{{color:'#7c85a2',font:{{size:10}}}},grid:{{color:'#2e3350'}}}},
    y:{{ticks:{{color:'#7c85a2',font:{{size:10}}}},grid:{{color:'#2e3350'}}}}
  }}
}};
const hBarOpts = {{
  ...baseOpts,
  indexAxis:'y',
  scales:{{
    x:{{...baseOpts.scales.x}},
    y:{{ticks:{{color:'#7c85a2',font:{{size:11}}}},grid:{{color:'#2e3350'}}}}
  }}
}};

// ── Datos ─────────────────────────────────────────────────────────────────────
const subcol = {json.dumps(subcol_data, ensure_ascii=False)};
const col    = {json.dumps(col_data,    ensure_ascii=False)};
const types  = {json.dumps(type_data,   ensure_ascii=False)};
const issues = {json.dumps(issue_data,  ensure_ascii=False)};
const years  = {json.dumps(year_data,   ensure_ascii=False)};

function barChart(id, data, opts=hBarOpts) {{
  const labels = Object.keys(data);
  const vals   = Object.values(data);
  new Chart(document.getElementById(id), {{
    type:'bar', data:{{
      labels,
      datasets:[{{data:vals,backgroundColor:COLORS.slice(0,labels.length),borderRadius:4,borderSkipped:false}}]
    }},
    options:opts
  }});
}}

barChart('chartSubcol', subcol);
barChart('chartCol',    col);
barChart('chartType',   types);
barChart('chartIssues', issues);

// Temporal: line chart
new Chart(document.getElementById('chartYear'), {{
  type:'line',
  data:{{
    labels: Object.keys(years),
    datasets:[{{
      data: Object.values(years),
      borderColor:'#3a86ff',backgroundColor:'rgba(58,134,255,.1)',
      fill:true,tension:.3,pointRadius:3,pointBackgroundColor:'#3a86ff'
    }}]
  }},
  options: {{
    ...baseOpts,
    plugins:{{...baseOpts.plugins,legend:{{display:false}}}}
  }}
}});

// Donut estado
new Chart(document.getElementById('chartStatus'), {{
  type:'doughnut',
  data:{{
    labels:['Sin inconsistencias','Con inconsistencias'],
    datasets:[{{
      data:[{ok},{with_issues}],
      backgroundColor:['#2ec4b6','#ff6b6b'],
      borderWidth:0,hoverOffset:6
    }}]
  }},
  options:{{
    responsive:true,
    plugins:{{
      legend:{{display:true,position:'bottom',labels:{{color:'#7c85a2',font:{{size:11}}}}}},
      tooltip:{{backgroundColor:'#22263a',borderColor:'#2e3350',borderWidth:1}}
    }}
  }}
}});

// ── Tabla filtros ─────────────────────────────────────────────────────────────
const rows       = Array.from(document.querySelectorAll('tbody tr'));
const search     = document.getElementById('search');
const fStatus    = document.getElementById('filterStatus');
const fCol       = document.getElementById('filterCol');
const fSub       = document.getElementById('filterSub');
const countEl    = document.getElementById('visible-count');

function applyFilters() {{
  const q  = search.value.toLowerCase();
  const fs = fStatus.value;
  const fc = fCol.value;
  const fsub = fSub.value;
  let visible = 0;
  rows.forEach(row => {{
    const text     = row.textContent.toLowerCase();
    const hasIssue = +row.dataset.issues > 0;
    const colVal   = row.dataset.col;
    const subVal   = row.dataset.sub;
    const mQ   = !q    || text.includes(q);
    const mS   = fs === 'all' || (fs === 'issues' && hasIssue) || (fs === 'ok' && !hasIssue);
    const mC   = !fc   || colVal === fc;
    const mSub = !fsub || subVal === fsub;
    const show = mQ && mS && mC && mSub;
    row.classList.toggle('hidden', !show);
    if (show) visible++;
  }});
  countEl.textContent = visible + ' registros';
}}

[search, fStatus, fCol, fSub].forEach(el => el.addEventListener('input', applyFilters));
[fStatus, fCol, fSub].forEach(el => el.addEventListener('change', applyFilters));

// Ordenamiento columnas
let lastCol = -1, lastAsc = true;
document.querySelectorAll('th[data-col]').forEach(th => {{
  th.addEventListener('click', () => {{
    const col = parseInt(th.dataset.col);
    const asc = lastCol === col ? !lastAsc : true;
    lastCol = col; lastAsc = asc;
    document.querySelectorAll('th').forEach(t => t.classList.remove('sorted-asc','sorted-desc'));
    th.classList.add(asc ? 'sorted-asc' : 'sorted-desc');
    const tbody = document.querySelector('tbody');
    [...rows].sort((a,b) => {{
      const va = a.cells[col]?.textContent.trim() || '';
      const vb = b.cells[col]?.textContent.trim() || '';
      return asc ? va.localeCompare(vb,'es') : vb.localeCompare(va,'es');
    }}).forEach(r => tbody.appendChild(r));
    applyFilters();
  }});
}});
</script>
</body>
</html>"""


# ── Main ──────────────────────────────────────────────────────────────────────
def main():
    import argparse

    parser = argparse.ArgumentParser(description="Auditoría XML Dublin Core → HTML")
    parser.add_argument("xml_file", help="Ruta al archivo XML")
    parser.add_argument("--output", "-o", default="auditoria_colecciones.html")
    args = parser.parse_args()

    xml_path = Path(args.xml_file)
    if not xml_path.exists():
        print(f"[ERROR] No se encontró: {xml_path}", file=sys.stderr)
        sys.exit(1)

    print(f"[1/4] Parseando {xml_path.name} …")
    tree = ET.parse(xml_path)
    root = tree.getroot()
    all_records = root.findall("record")
    print(f"      {len(all_records)} registros encontrados")

    print("[2/4] Clasificando todos los registros …")
    records = [clasificar_record(rec) for rec in all_records]

    print("[3/4] Detectando inconsistencias …")
    for r in records:
        r["inconsistencias"] = detectar_inconsistencias(r)
    issues_count = sum(1 for r in records if r["inconsistencias"])
    print(f"      {issues_count} registros con alguna inconsistencia")

    print(f"[4/4] Generando HTML → {args.output} …")
    html = build_html(records, str(xml_path))
    Path(args.output).write_text(html, encoding="utf-8")
    print(f"      Listo. Abre {Path(args.output).resolve()} en tu navegador.")


if __name__ == "__main__":
    main()
