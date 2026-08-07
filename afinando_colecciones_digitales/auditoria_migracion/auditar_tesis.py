"""
auditar_tesis.py
Fuente de verdad: ZIPs ITEM de DSpace (tesis_doctorado/ y tesis_maestria/).
Simula cómo debería quedar Alma basándose en los metadatos METS de los ZIPs,
y lo compara contra lo que hay realmente en los XMLs de Alma
(tesis_doctorado_alma/ y tesis_maestria_alma/).

Reporte HTML por colección → subcolección:
  · Faltan en Alma  : ítem en ZIP pero no encontrado en Alma
  · Extra en Alma   : ítem en Alma que no tiene ZIP correspondiente
  · Subcols sin Alma: subcolección del ZIP sin XML en Alma
  · Subcols huérfanas: XML de Alma sin ningún ZIP asociado
  · Anomalías       : ítems en Alma con títulos claramente incorrectos

Uso:
    python auditar_tesis.py
    python auditar_tesis.py --base-dir . --output reporte.html --sin-excel
"""

import argparse
import json
import sys
import unicodedata
import xml.etree.ElementTree as ET
import zipfile
from collections import Counter, defaultdict
from datetime import datetime
from pathlib import Path

try:
    import pandas as pd
    PANDAS_OK = True
except ImportError:
    PANDAS_OK = False

# ─── Namespaces ────────────────────────────────────────────────────────────────
NS_DIM  = "http://www.dspace.org/xmlns/dspace/dim"
NS_METS = "http://www.loc.gov/METS/"
NS_MODS = "http://www.loc.gov/mods/v3"
NS_XL   = "http://www.w3.org/1999/xlink"
NS_EAD  = "urn:isbn:1-931666-22-9"

# ─── Configuración de colecciones ─────────────────────────────────────────────
COLECCIONES = {
    "tesis_doctorado": {
        "label":    "Tesis Doctorado",
        "zip_dir":  "tesis_doctorado",
        "alma_dir": "tesis_doctorado_alma",
    },
    "tesis_maestria": {
        "label":    "Tesis Maestría",
        "zip_dir":  "tesis_maestria",
        "alma_dir": "tesis_maestria_alma",
    },
}

# Títulos que no corresponden a una tesis
TITULOS_ANOMALOS = {
    "telegrama", "sin titulo", "sin título", "untitled", "prueba",
    "test", "n/a", "na", "sin nombre", "titulo", "título",
}


# ─── Helpers ───────────────────────────────────────────────────────────────────
def normalizar(texto: str) -> str:
    if not texto:
        return ""
    t = texto.strip().rstrip(".")
    t = unicodedata.normalize("NFKD", t).encode("ascii", "ignore").decode("ascii")
    return " ".join(t.lower().split())


def esc(text) -> str:
    return (
        str(text)
        .replace("&", "&amp;")
        .replace("<", "&lt;")
        .replace(">", "&gt;")
        .replace('"', "&quot;")
    )


def es_anomalo(titulo: str) -> str | None:
    """Retorna la razón de anomalía o None si el título parece válido."""
    if not titulo or not titulo.strip():
        return "Título vacío"
    if normalizar(titulo) in TITULOS_ANOMALOS:
        return f"Título no corresponde a tesis: «{titulo}»"
    if len(titulo.strip()) < 12:
        return f"Título demasiado corto ({len(titulo.strip())} chars)"
    return None


# ─── 1. Leer ZIPs (fuente de verdad) ──────────────────────────────────────────
def leer_zip_mets(zip_path: Path) -> dict | None:
    """
    Extrae metadatos METS de un ZIP ITEM.
    Retorna dict con: titulo, subcol_nombre, coleccion_tipo, creator, date, identifier.
    """
    try:
        with zipfile.ZipFile(zip_path, "r") as zf:
            xml_names = [n for n in zf.namelist() if n.endswith(".xml")]
            if not xml_names:
                return None
            mets_name = next((n for n in xml_names if "mets" in n.lower()), xml_names[0])
            with zf.open(mets_name) as f:
                root = ET.fromstring(f.read())

        titulo        = ""
        subcol_nombre = ""
        coleccion_tipo = ""
        creator       = ""
        date_val      = ""
        identifier    = ""

        for field in root.iter(f"{{{NS_DIM}}}field"):
            ms  = field.get("mdschema", "")
            el  = field.get("element", "")
            q   = field.get("qualifier")
            txt = (field.text or "").strip()

            if ms == "dc":
                if el == "title"    and q is None and not titulo:
                    titulo = txt
                elif el == "relation" and q is None and not subcol_nombre:
                    subcol_nombre = txt
                elif el == "relation" and q == "ispartof" and not coleccion_tipo:
                    coleccion_tipo = txt
                elif el == "creator"  and not creator:
                    creator = txt
                elif el == "date"     and q is None and not date_val:
                    date_val = txt[:10]
                elif el == "identifier" and q is None and not identifier:
                    identifier = txt

        return {
            "zip_name":       zip_path.name,
            "titulo":         titulo,
            "titulo_norm":    normalizar(titulo),
            "subcol_nombre":  subcol_nombre,
            "subcol_norm":    normalizar(subcol_nombre),
            "coleccion_tipo": coleccion_tipo,
            "creator":        creator,
            "date":           date_val,
            "identifier":     identifier,
            "anomalia":       es_anomalo(titulo),
        }
    except Exception as exc:
        return {"zip_name": zip_path.name, "titulo": "", "titulo_norm": "",
                "subcol_nombre": "ERROR", "subcol_norm": "error",
                "coleccion_tipo": "", "creator": "", "date": "",
                "identifier": "", "anomalia": None, "_error": str(exc)}


def leer_coleccion_zips(zip_dir: Path) -> list[dict]:
    """Lee todos los ITEM*.zip de una carpeta y extrae sus metadatos METS."""
    zips = sorted(z for z in zip_dir.glob("*.zip") if z.stem.upper().startswith("ITEM"))
    total = len(zips)
    items = []
    errores = []

    print(f"  → {total} ZIPs ITEM en {zip_dir.name}/")
    for i, zp in enumerate(zips, 1):
        if i % 300 == 0 or i == total:
            print(f"    {i}/{total}…", flush=True)
        result = leer_zip_mets(zp)
        if result:
            if result.get("_error"):
                errores.append(f"{zp.name}: {result['_error']}")
            else:
                items.append(result)

    if errores:
        print(f"  [AVISO] {len(errores)} ZIPs con error (primeros 5):")
        for e in errores[:5]:
            print(f"    · {e}")
    return items


def agrupar_por_subcol(zip_items: list[dict]) -> dict[str, list[dict]]:
    """Agrupa ítems ZIP por subcol_nombre. Preserva orden de inserción."""
    grupos: dict[str, list] = defaultdict(list)
    for it in zip_items:
        key = it["subcol_nombre"] or "Sin subcolección"
        grupos[key].append(it)
    return dict(sorted(grupos.items()))


# ─── 2. Leer XMLs de Alma ─────────────────────────────────────────────────────
def leer_subcol_xml(xml_path: Path) -> dict:
    """Parsea un XML EAD de Alma (una subcolección)."""
    tree = ET.parse(xml_path)
    root = tree.getroot()
    pfx = f"{{{NS_EAD}}}"

    nombre = ""
    archdesc = root.find(f".//{pfx}archdesc")
    if archdesc is not None:
        did = archdesc.find(f"{pfx}did")
        if did is not None:
            ut = did.find(f"{pfx}unittitle")
            nombre = ut.text.strip() if ut is not None and ut.text else ""

    items = []
    for c in root.iter(f"{pfx}c"):
        if c.get("level") != "item":
            continue
        mms_id = c.get("id", "")
        titulo = ""
        did = c.find(f"{pfx}did")
        if did is not None:
            ut = did.find(f"{pfx}unittitle")
            titulo = ut.text.strip() if ut is not None and ut.text else ""
        items.append({
            "mms_id":     mms_id,
            "titulo":     titulo,
            "titulo_norm": normalizar(titulo),
            "anomalia":   es_anomalo(titulo),
        })

    return {
        "pid":     xml_path.stem,
        "nombre":  nombre,
        "nombre_norm": normalizar(nombre),
        "archivo": xml_path.name,
        "items":   items,
    }


def leer_coleccion_alma(alma_dir: Path) -> list[dict]:
    return [leer_subcol_xml(x) for x in sorted(alma_dir.glob("*.xml"))]


# ─── 3. Comparar ─────────────────────────────────────────────────────────────
def comparar_coleccion(zip_grupos: dict[str, list], alma_subcols: list[dict]) -> dict:
    """
    ZIP es la fuente de verdad.
    Para cada subcolección del ZIP busca su par en Alma (por nombre normalizado).
    Retorna los resultados por subcolección y totales.
    """
    # Índice Alma: nombre_norm → subcol
    alma_idx: dict[str, dict] = {sc["nombre_norm"]: sc for sc in alma_subcols}
    alma_matcheadas: set[str] = set()

    subcols_resultado = []
    totales = dict(
        zip_subcols=len(zip_grupos),
        alma_subcols=len(alma_subcols),
        zip_items=0,
        alma_items=sum(len(sc["items"]) for sc in alma_subcols),
        matched=0,
        solo_zip=0,
        solo_alma=0,
        anomalos=0,
        subcols_sin_alma=0,
    )

    for subcol_nombre, zip_items in zip_grupos.items():
        subcol_norm = normalizar(subcol_nombre)
        alma_sc = alma_idx.get(subcol_norm)

        if alma_sc:
            alma_matcheadas.add(subcol_norm)

        # Comparar por título normalizado
        alma_by_norm: dict[str, dict] = {}
        if alma_sc:
            for it in alma_sc["items"]:
                alma_by_norm.setdefault(it["titulo_norm"], it)

        zip_norms  = {it["titulo_norm"] for it in zip_items}
        alma_norms = set(alma_by_norm.keys())

        matched_norms   = zip_norms & alma_norms
        solo_zip_norms  = zip_norms - alma_norms
        solo_alma_norms = alma_norms - zip_norms

        matched_items   = [it for it in zip_items if it["titulo_norm"] in matched_norms]
        solo_zip_items  = [it for it in zip_items if it["titulo_norm"] in solo_zip_norms]
        solo_alma_items = [alma_by_norm[n] for n in sorted(solo_alma_norms)]
        anomalos_items  = [it for it in solo_alma_items if it.get("anomalia")]

        totales["zip_items"]  += len(zip_items)
        totales["matched"]    += len(matched_items)
        totales["solo_zip"]   += len(solo_zip_items)
        totales["solo_alma"]  += len(solo_alma_items)
        totales["anomalos"]   += len(anomalos_items)
        if not alma_sc:
            totales["subcols_sin_alma"] += 1

        subcols_resultado.append({
            "subcol_nombre":  subcol_nombre,
            "subcol_norm":    subcol_norm,
            "alma_pid":       alma_sc["pid"]    if alma_sc else None,
            "alma_nombre":    alma_sc["nombre"] if alma_sc else None,
            "zip_items":      zip_items,
            "matched":        matched_items,
            "solo_zip":       solo_zip_items,
            "solo_alma":      solo_alma_items,
            "anomalos":       anomalos_items,
            "sin_alma_match": alma_sc is None,
        })

    # Alma subcols sin ZIP
    alma_huerfanas = [
        sc for sc in alma_subcols
        if sc["nombre_norm"] not in alma_matcheadas
    ]

    return {
        "subcols":         subcols_resultado,
        "alma_huerfanas":  alma_huerfanas,
        "totales":         totales,
    }


# ─── Excel (opcional) ──────────────────────────────────────────────────────────
def _buscar_col(df, *cands: str) -> str | None:
    def norm(t):
        return unicodedata.normalize("NFKD", t).encode("ascii", "ignore").decode("ascii").lower().strip()
    normadas = {norm(c): c for c in df.columns}
    for c in cands:
        hit = normadas.get(norm(c))
        if hit:
            return hit
    return None


def leer_excel(excel_path: Path) -> list[dict]:
    if not PANDAS_OK:
        return []
    df = pd.read_excel(excel_path, dtype=str)
    c_reg = _buscar_col(df, "Número de registro", "Numero de registro")
    c_tit = _buscar_col(df, "Título", "Titulo")
    c_mms = _buscar_col(df, "ID MMS", "MMS ID")
    c_col = _buscar_col(df, "Nombre de la colección", "Nombre de la coleccion")
    items = []
    for _, row in df.iterrows():
        num_reg = str(row[c_reg] if c_reg else "").strip()
        if not num_reg or num_reg.lower() == "nan":
            continue
        id_num = num_reg.split("/")[-1].strip()
        items.append({
            "id_numerico": id_num,
            "num_registro": num_reg,
            "titulo": str(row[c_tit] if c_tit else "").strip(),
            "id_mms": str(row[c_mms] if c_mms else "").strip(),
            "coleccion": str(row[c_col] if c_col else "").strip(),
        })
    return items


def leer_ids_zips_rapido(base_dir: Path) -> dict[str, dict]:
    resultado = {}
    for key, cfg in COLECCIONES.items():
        carpeta = base_dir / cfg["zip_dir"]
        ids = {}
        if carpeta.exists():
            for zp in carpeta.glob("*.zip"):
                if zp.stem.upper().startswith("ITEM") and "-" in zp.stem:
                    id_num = zp.stem.split("-")[-1]
                    ids[id_num] = zp.name
        resultado[key] = ids
    return resultado


def comparar_excel_vs_zips(excel_items: list, zip_ids_por_folder: dict) -> dict:
    global_idx: dict[str, tuple] = {}
    for folder, ids_map in zip_ids_por_folder.items():
        for id_num, zname in ids_map.items():
            global_idx[id_num] = (folder, zname)

    por_folder: dict[str, list] = {k: [] for k in COLECCIONES}
    solo_excel: list[dict] = []
    for item in excel_items:
        hit = global_idx.get(item["id_numerico"])
        if hit:
            folder, zname = hit
            por_folder[folder].append({**item, "zip_name": zname})
        else:
            solo_excel.append(item)

    excel_ids_global = {it["id_numerico"] for it in excel_items}
    res_folder = {}
    for key, cfg in COLECCIONES.items():
        zip_ids = zip_ids_por_folder.get(key, {})
        en_folder = sorted(por_folder[key], key=lambda x: x["titulo"])
        solo_zip = sorted(
            [{"id_numerico": k, "zip_name": v}
             for k, v in zip_ids.items() if k not in excel_ids_global],
            key=lambda x: x["zip_name"],
        )
        res_folder[key] = {
            "label": cfg["label"],
            "total_zip": len(zip_ids),
            "total_excel": len(en_folder),
            "solo_zip": solo_zip,
            "colecciones_count": dict(Counter(it["coleccion"] for it in en_folder if it["coleccion"]).most_common()),
        }
    return {
        "por_folder": res_folder,
        "solo_excel": sorted(solo_excel, key=lambda x: x["titulo"]),
        "total_excel": len(excel_items),
        "total_matched": sum(r["total_excel"] for r in res_folder.values()),
        "total_solo_excel": len(solo_excel),
        "total_solo_zip": sum(len(r["solo_zip"]) for r in res_folder.values()),
    }


# ─── HTML helpers ──────────────────────────────────────────────────────────────
def _tbl_search(table_id: str, n: int) -> str:
    return (
        f'<div class="tbl-search-wrap">'
        f'<input class="tbl-search" data-table="{table_id}" type="search" placeholder="Buscar…">'
        f'<span class="tbl-count">{n} registros</span></div>'
    )


def _tbl_zip_items(items: list[dict], table_id: str, show_creator: bool = True) -> str:
    if not items:
        return '<p class="ok-msg">✓ Sin diferencias.</p>'
    parts = []
    for i, it in enumerate(items, 1):
        titulo   = it.get("titulo", "")
        subcol   = it.get("subcol_nombre", "")
        creator  = it.get("creator", "")
        date_v   = it.get("date", "")
        id_v     = it.get("identifier", "")
        t_esc    = esc(titulo)
        t_short  = esc(titulo[:90]) + ("…" if len(titulo) > 90 else "")
        creator_td = f"<td>{esc(creator[:50])}</td>" if show_creator else ""
        parts.append(
            f"<tr><td class='num muted'>{i}</td>"
            f"<td class='td-title' title='{t_esc}'>{t_short}</td>"
            f"<td>{esc(subcol[:40])}</td>"
            f"{creator_td}"
            f"<td>{date_v[:4]}</td>"
            f"<td><code class='mms'>{esc(id_v)}</code></td></tr>"
        )
    rows = "".join(parts)
    creator_th = "<th>Autor</th>" if show_creator else ""
    return (
        f"{_tbl_search(table_id, len(items))}"
        f"<div class='tbl-wrap'><table id='{table_id}'>"
        f"<thead><tr><th>#</th><th>Título</th><th>Subcolección</th>"
        f"{creator_th}<th>Año</th><th>ID</th></tr></thead>"
        f"<tbody>{rows}</tbody></table></div>"
    )


def _tbl_alma_items(items: list[dict], table_id: str) -> str:
    if not items:
        return '<p class="ok-msg">✓ Sin ítems extra en Alma.</p>'
    parts = []
    for i, it in enumerate(items, 1):
        titulo  = it.get("titulo", "")
        mms     = it.get("mms_id", "")
        anomal  = it.get("anomalia", "")
        t_esc   = esc(titulo)
        t_short = esc(titulo[:90]) + ("…" if len(titulo) > 90 else "")
        anom_td = f"<td class='anomalia-razon'>{esc(anomal)}</td>" if anomal else "<td></td>"
        parts.append(
            f"<tr><td class='num muted'>{i}</td>"
            f"<td class='td-title' title='{t_esc}'>{t_short}</td>"
            f"<td><code class='mms'>{esc(mms)}</code></td>"
            f"{anom_td}</tr>"
        )
    rows = "".join(parts)
    return (
        f"{_tbl_search(table_id, len(items))}"
        f"<div class='tbl-wrap'><table id='{table_id}'>"
        f"<thead><tr><th>#</th><th>Título</th><th>MMS ID</th><th>Anomalía</th></tr></thead>"
        f"<tbody>{rows}</tbody></table></div>"
    )


# ─── Panel por colección ───────────────────────────────────────────────────────
def _panel_coleccion(resultado: dict) -> str:
    t = resultado["totales"]
    pct = round(t["matched"] / t["zip_items"] * 100) if t["zip_items"] else 0
    bar_cls = "bar-green" if pct == 100 else ("bar-yellow" if pct >= 80 else "bar-red")

    subcol_cards = []
    for sc in resultado["subcols"]:
        sc_id  = sc["subcol_norm"].replace(" ", "_")[:30]
        n_zip  = len(sc["zip_items"])
        n_mat  = len(sc["matched"])
        n_sz   = len(sc["solo_zip"])
        n_sa   = len(sc["solo_alma"])
        n_an   = len(sc["anomalos"])
        sc_pct = round(n_mat / n_zip * 100) if n_zip else 0
        sc_bar = "bar-green" if sc_pct == 100 else ("bar-yellow" if sc_pct >= 80 else "bar-red")

        # Header badge
        if sc["sin_alma_match"]:
            header_extra = "<span class='badge-sin-alma'>⚠ Sin XML en Alma</span>"
        elif sc["alma_pid"]:
            header_extra = f"<code class='pid'>{esc(sc['alma_pid'])}</code>"
        else:
            header_extra = ""

        # Detail sections
        sz_sec = (
            f'<details {"open" if n_sz > 0 else ""}>'
            f'<summary class="det-summary warn">'
            f'<span>Faltan en Alma (en ZIP pero no en Alma)</span>'
            f'<span class="badge-count n-red">{n_sz}</span></summary>'
            f'<div class="det-body">'
            f'{_tbl_zip_items(sc["solo_zip"], f"sz-{sc_id}", show_creator=True)}'
            f'</div></details>'
        )

        sa_sec = (
            f'<details {"open" if n_sa > 0 else ""}>'
            f'<summary class="det-summary info">'
            f'<span>Extra en Alma (en Alma pero sin ZIP)</span>'
            f'<span class="badge-count n-yellow">{n_sa}</span></summary>'
            f'<div class="det-body">'
            f'{_tbl_alma_items(sc["solo_alma"], f"sa-{sc_id}")}'
            f'</div></details>'
        )

        anomal_sec = ""
        if n_an:
            anomal_sec = (
                f'<details open>'
                f'<summary class="det-summary anomaly">'
                f'<span>Ítems anómalos (títulos incorrectos)</span>'
                f'<span class="badge-count n-orange">{n_an}</span></summary>'
                f'<div class="det-body">'
                f'{_tbl_alma_items(sc["anomalos"], f"an-{sc_id}")}'
                f'</div></details>'
            )

        empty_cls = " subcol-card-empty" if sc["sin_alma_match"] else ""

        cls_sz   = "n-red"    if n_sz else "n-green"
        cls_sa   = "n-yellow" if n_sa else "n-green"
        span_an  = f'<span class="ms n-orange">{n_an} ⚠</span>' if n_an else ""
        subcol_cards.append(
            f'<div class="subcol-card{empty_cls}">'
            f'<div class="subcol-header">'
            f'<div class="subcol-title"><span class="subcol-name">{esc(sc["subcol_nombre"])}</span>'
            f'{header_extra}</div>'
            f'<div class="subcol-mini-stats">'
            f'<span class="ms n-purple">{n_zip} ZIP</span>'
            f'<span class="ms n-green">{n_mat} ✓</span>'
            f'<span class="ms {cls_sz}">{n_sz} falt.</span>'
            f'<span class="ms {cls_sa}">{n_sa} extra</span>'
            f'{span_an}'
            f'</div></div>'
            f'<div class="subcol-progress">'
            f'<div class="progress-bar {sc_bar}" style="width:{sc_pct}%"></div></div>'
            f'{anomal_sec}{sz_sec}{sa_sec}'
            f'</div>'
        )

    # Alma subcols huérfanas
    huerfanas_html = ""
    if resultado["alma_huerfanas"]:
        rows_h = "".join(
            f"<tr><td>{esc(sc['nombre'])}</td>"
            f"<td><code class='mms'>{esc(sc['pid'])}</code></td>"
            f"<td class='num muted'>{len(sc['items'])}</td></tr>"
            for sc in resultado["alma_huerfanas"]
        )
        huerfanas_html = (
            f'<details style="margin-top:1.2rem">'
            f'<summary class="det-summary" style="background:var(--surface2);color:var(--muted)">'
            f'<span>Subcolecciones en Alma sin ZIPs asociados</span>'
            f'<span class="badge-count">{len(resultado["alma_huerfanas"])}</span></summary>'
            f'<div class="det-body"><div class="tbl-wrap"><table>'
            f'<thead><tr><th>Nombre en Alma</th><th>PID</th><th class="num">Ítems</th></tr></thead>'
            f'<tbody>{rows_h}</tbody></table></div></div></details>'
        )

    return (
        f'<div class="stats" style="margin-bottom:1.2rem">'
        f'<div class="stat"><div class="n n-purple">{t["zip_items"]}</div><div class="l">Ítems en ZIPs</div></div>'
        f'<div class="stat"><div class="n n-blue">{t["alma_items"]}</div><div class="l">Ítems en Alma</div></div>'
        f'<div class="stat"><div class="n n-green">{t["matched"]}</div><div class="l">Coinciden</div></div>'
        f'<div class="stat"><div class="n n-red">{t["solo_zip"]}</div><div class="l">Faltan en Alma</div></div>'
        f'<div class="stat"><div class="n n-yellow">{t["solo_alma"]}</div><div class="l">Extra en Alma</div></div>'
        f'<div class="stat"><div class="n n-orange">{t["anomalos"]}</div><div class="l">Anómalos en Alma</div></div>'
        f'<div class="stat"><div class="n {("n-red" if t["subcols_sin_alma"] else "n-green")}">'
        f'{t["subcols_sin_alma"]}</div><div class="l">Subcols sin Alma</div></div>'
        f'</div>'
        f'<div class="progress-wrap" style="margin-bottom:1.5rem;border-radius:6px;overflow:hidden">'
        f'<div class="progress-bar {bar_cls}" style="width:{pct}%"></div>'
        f'<span class="progress-label">{pct}% de ítems ZIP encontrados en Alma</span>'
        f'</div>'
        + "".join(subcol_cards)
        + huerfanas_html
    )


def _panel_anomalias(data: dict) -> str:
    total = 0
    rows_all = []
    for col_data in data.values():
        label = col_data["cfg"]["label"]
        for sc in col_data["resultado"]["subcols"]:
            for it in sc["anomalos"]:
                total += 1
                titulo = it.get("titulo", "")
                mms    = it.get("mms_id", "")
                razon  = it.get("anomalia", "")
                t_esc  = esc(titulo)
                rows_all.append(
                    f"<tr><td>{esc(label)}</td>"
                    f"<td>{esc(sc['subcol_nombre'])}</td>"
                    f"<td class='td-title' title='{t_esc}'>{t_esc}</td>"
                    f"<td><code class='mms'>{esc(mms)}</code></td>"
                    f"<td class='anomalia-razon'>{esc(razon)}</td></tr>"
                )

    if not rows_all:
        return '<p class="ok-msg" style="padding:2rem">✓ No se encontraron ítems anómalos en Alma.</p>'

    rows = "".join(rows_all)
    return (
        f'<div class="stats" style="margin-bottom:1.2rem">'
        f'<div class="stat"><div class="n n-orange">{total}</div><div class="l">Ítems anómalos</div></div>'
        f'</div>'
        f'{_tbl_search("tbl-an", total)}'
        f'<div class="tbl-wrap"><table id="tbl-an">'
        f'<thead><tr><th>Colección</th><th>Subcolección</th>'
        f'<th>Título</th><th>MMS ID</th><th>Razón</th></tr></thead>'
        f'<tbody>{rows}</tbody></table></div>'
    )


def _panel_excel(excel_data: dict) -> str:
    te  = excel_data["total_excel"]
    tm  = excel_data["total_matched"]
    tse = excel_data["total_solo_excel"]
    tsz = excel_data["total_solo_zip"]
    total_zip_global = sum(r["total_zip"] for r in excel_data["por_folder"].values())

    res_rows = ""
    for key, r in excel_data["por_folder"].items():
        diff = r["total_excel"] - r["total_zip"]
        dc   = "n-red" if diff < 0 else ("n-yellow" if diff > 0 else "n-green")
        res_rows += (
            f"<tr><td>{esc(r['label'])}</td>"
            f"<td class='num n-blue'>{r['total_excel']}</td>"
            f"<td class='num n-purple'>{r['total_zip']}</td>"
            f"<td class='num {dc}'>{diff:+d}</td>"
            f"<td class='num {('n-yellow' if r['solo_zip'] else 'n-green')}'>{len(r['solo_zip'])}</td></tr>"
        )
    total_diff = te - total_zip_global
    res_rows += (
        f"<tr style='border-top:2px solid var(--border);font-weight:700'>"
        f"<td>TOTAL</td><td class='num n-blue'>{te}</td>"
        f"<td class='num n-purple'>{total_zip_global}</td>"
        f"<td class='num'>{total_diff:+d}</td>"
        f"<td class='num n-yellow'>{tsz}</td></tr>"
    )

    folder_secs = ""
    for key, r in excel_data["por_folder"].items():
        pct = round(r["total_excel"] / r["total_zip"] * 100) if r["total_zip"] else 0
        bar = "bar-green" if pct >= 95 else ("bar-yellow" if pct >= 75 else "bar-red")
        col_rows = "".join(
            f"<tr><td>{esc(col)}</td><td class='num'>{cnt}</td></tr>"
            for col, cnt in r["colecciones_count"].items()
        )
        col_tbl = (
            f"<div class='tbl-wrap'><table>"
            f"<thead><tr><th>Subcolección</th><th class='num'>Registros</th></tr></thead>"
            f"<tbody>{col_rows}</tbody></table></div>"
            if col_rows else ""
        )
        sz_parts = []
        for i, it in enumerate(r["solo_zip"], 1):
            sz_parts.append(
                f"<tr><td class='num muted'>{i}</td>"
                f"<td><code class='mms'>{esc(it['id_numerico'])}</code></td>"
                f"<td><code class='mms'>{esc(it['zip_name'])}</code></td></tr>"
            )
        sz_rows = "".join(sz_parts)
        sz_sec = (
            f"<details><summary class='det-summary info'>"
            f"<span>Solo en ZIP</span>"
            f"<span class='badge-count n-yellow'>{len(r['solo_zip'])}</span></summary>"
            f"<div class='det-body'>"
            f"{_tbl_search(f'xsz-{key}', len(r['solo_zip']))}"
            f"<div class='tbl-wrap'><table id='xsz-{key}'>"
            f"<thead><tr><th>#</th><th>ID</th><th>ZIP</th></tr></thead>"
            f"<tbody>{sz_rows}</tbody></table></div></div></details>"
            if r["solo_zip"] else '<p class="ok-msg">✓ No hay ZIPs sin Excel.</p>'
        )
        folder_secs += (
            f'<div class="type-card" id="xsec-{key}">'
            f'<div class="type-header"><h2>{esc(r["label"])}</h2></div>'
            f'<div class="progress-wrap"><div class="progress-bar {bar}" style="width:{pct}%"></div>'
            f'<span class="progress-label">{pct}%</span></div>'
            f'<div class="type-stats">'
            f'<div class="tstat"><div class="tn n-blue">{r["total_excel"]}</div><div class="tl">Excel</div></div>'
            f'<div class="tstat"><div class="tn n-purple">{r["total_zip"]}</div><div class="tl">ZIPs</div></div>'
            f'<div class="tstat"><div class="tn {("n-green" if r["total_excel"]==r["total_zip"] else "n-red")}">{r["total_excel"]-r["total_zip"]:+d}</div><div class="tl">Diferencia</div></div>'
            f'<div class="tstat"><div class="tn {("n-yellow" if r["solo_zip"] else "n-green")}">{len(r["solo_zip"])}</div><div class="tl">Solo ZIP</div></div>'
            f'</div>'
            f'<details><summary class="det-summary" style="color:var(--muted)">'
            f'<span>Por subcolección</span><span class="badge-count">{r["total_excel"]}</span></summary>'
            f'<div class="det-body">{col_tbl or "<p class=ok-msg>Sin datos.</p>"}</div></details>'
            f'{sz_sec}</div>'
        )

    se_parts = []
    for i, it in enumerate(excel_data["solo_excel"], 1):
        titulo  = it.get("titulo", "")
        id_num  = it.get("id_numerico", "")
        colec   = it.get("coleccion", "")
        id_mms  = it.get("id_mms", "")
        t_esc   = esc(titulo)
        t_short = esc(titulo[:90]) + ("…" if len(titulo) > 90 else "")
        se_parts.append(
            f"<tr><td class='num muted'>{i}</td>"
            f"<td class='td-title' title='{t_esc}'>{t_short}</td>"
            f"<td><code class='mms'>{esc(id_num)}</code></td>"
            f"<td>{esc(colec)}</td>"
            f"<td><code class='mms'>{esc(id_mms)}</code></td></tr>"
        )
    se_rows = "".join(se_parts)
    se_body = (
        '<p class="ok-msg">✓ Todos los registros del Excel tienen ZIP.</p>'
        if not excel_data["solo_excel"] else (
            f"{_tbl_search('xse', len(excel_data['solo_excel']))}"
            f"<div class='tbl-wrap'><table id='xse'>"
            f"<thead><tr><th>#</th><th>Título</th><th>ID</th><th>Subcolección</th><th>MMS</th></tr></thead>"
            f"<tbody>{se_rows}</tbody></table></div>"
        )
    )

    return (
        f'<div class="stats">'
        f'<div class="stat"><div class="n n-blue">{te}</div><div class="l">En Excel</div></div>'
        f'<div class="stat"><div class="n n-green">{tm}</div><div class="l">Encontrados</div></div>'
        f'<div class="stat"><div class="n n-red">{tse}</div><div class="l">Sin ZIP</div></div>'
        f'<div class="stat"><div class="n n-yellow">{tsz}</div><div class="l">ZIP sin Excel</div></div>'
        f'</div>'
        f'<div class="resumen-wrap"><h3>Por colección</h3><table>'
        f'<thead><tr><th>Colección</th><th class="num">Excel</th><th class="num">ZIPs</th>'
        f'<th class="num">Diff</th><th class="num">Solo ZIP</th></tr></thead>'
        f'<tbody>{res_rows}</tbody></table></div>'
        f'{folder_secs}'
        f'<div class="type-card">'
        f'<div class="type-header" style="background:rgba(255,107,107,.08)">'
        f'<h2 style="color:var(--warn)">En Excel sin ZIP ({len(excel_data["solo_excel"])})</h2></div>'
        f'<div style="padding:1rem 1.5rem">{se_body}</div></div>'
    )


# ─── Build HTML ────────────────────────────────────────────────────────────────
def build_html(data: dict, excel_data: dict | None, fecha: str) -> str:
    # Totales globales
    g_zip  = sum(d["resultado"]["totales"]["zip_items"]  for d in data.values())
    g_alma = sum(d["resultado"]["totales"]["alma_items"] for d in data.values())
    g_mat  = sum(d["resultado"]["totales"]["matched"]    for d in data.values())
    g_sz   = sum(d["resultado"]["totales"]["solo_zip"]   for d in data.values())
    g_sa   = sum(d["resultado"]["totales"]["solo_alma"]  for d in data.values())
    g_an   = sum(d["resultado"]["totales"]["anomalos"]   for d in data.values())

    chart_labels = [d["cfg"]["label"] for d in data.values()]
    chart_zip    = [d["resultado"]["totales"]["zip_items"]  for d in data.values()]
    chart_alma   = [d["resultado"]["totales"]["alma_items"] for d in data.values()]
    chart_mat    = [d["resultado"]["totales"]["matched"]    for d in data.values()]
    chart_sz     = [d["resultado"]["totales"]["solo_zip"]   for d in data.values()]
    chart_sa     = [d["resultado"]["totales"]["solo_alma"]  for d in data.values()]

    resumen_rows = ""
    for key, d in data.items():
        t = d["resultado"]["totales"]
        pct = f"{t['matched']/t['zip_items']*100:.1f}" if t["zip_items"] else "—"
        resumen_rows += (
            f"<tr>"
            f"<td><a href='#panel-{key}' class='link-anchor' "
            f"onclick=\"showPanel('{key}',document.querySelector('[data-panel=\\'{key}\\']'))\">"
            f"{esc(d['cfg']['label'])}</a></td>"
            f"<td class='num'>{t['zip_subcols']}</td>"
            f"<td class='num n-purple'>{t['zip_items']}</td>"
            f"<td class='num n-blue'>{t['alma_items']}</td>"
            f"<td class='num n-green'>{t['matched']}</td>"
            f"<td class='num n-red'>{t['solo_zip']}</td>"
            f"<td class='num n-yellow'>{t['solo_alma']}</td>"
            f"<td class='num n-orange'>{t['anomalos']}</td>"
            f"<td class='num'>{pct}%</td></tr>"
        )

    col_nav_btns = ""
    col_panels   = ""
    for key, d in data.items():
        col_nav_btns += f'<button data-panel="{key}" onclick="showPanel(\'{key}\',this)">{esc(d["cfg"]["label"])}</button>\n  '
        panel_html = _panel_coleccion(d["resultado"])
        col_panels += f'<div class="panel" id="panel-{key}">{panel_html}</div>\n'

    excel_btn   = '<button data-panel="excel" onclick="showPanel(\'excel\',this)">Reporte Excel</button>' if excel_data else ""
    excel_panel = f'<div class="panel" id="panel-excel">{_panel_excel(excel_data)}</div>' if excel_data else ""

    return f"""<!DOCTYPE html>
<html lang="es">
<head>
<meta charset="UTF-8">
<meta name="viewport" content="width=device-width,initial-scale=1">
<title>Auditoría Tesis — Simulación de Migración</title>
<script src="https://cdnjs.cloudflare.com/ajax/libs/Chart.js/4.4.1/chart.umd.min.js"></script>
<style>
*{{box-sizing:border-box;margin:0;padding:0}}
:root{{
  --bg:#0f1117;--surface:#1a1d27;--surface2:#22263a;--border:#2e3350;
  --text:#e2e8f0;--muted:#7c85a2;--accent:#3a86ff;--green:#2ec4b6;
  --warn:#ff6b6b;--yellow:#ffd166;--purple:#b48af7;--orange:#f4a261;
  --font:'Inter','Segoe UI',system-ui,sans-serif;
}}
body{{font-family:var(--font);background:var(--bg);color:var(--text);min-height:100vh}}
a{{color:var(--accent);text-decoration:none}}a:hover{{text-decoration:underline}}
header{{background:var(--surface);border-bottom:1px solid var(--border);padding:1rem 2rem}}
header h1{{font-size:1.2rem;font-weight:700}}
header p{{font-size:.75rem;color:var(--muted);margin-top:.2rem}}
nav{{background:var(--surface);border-bottom:1px solid var(--border);display:flex;padding:0 2rem;overflow-x:auto}}
nav button{{background:none;border:none;color:var(--muted);padding:.65rem 1rem;font-size:.82rem;
  cursor:pointer;border-bottom:2px solid transparent;transition:.15s;white-space:nowrap;flex-shrink:0}}
nav button:hover{{color:var(--text)}}
nav button.active{{color:var(--accent);border-bottom-color:var(--accent)}}
.panel{{display:none;padding:1.3rem 2rem;max-width:1400px;margin:0 auto}}
.panel.active{{display:block}}
.stats{{display:flex;flex-wrap:wrap;gap:.85rem;margin-bottom:1.2rem}}
.stat{{background:var(--surface);border:1px solid var(--border);border-radius:10px;
  padding:.85rem 1.1rem;min-width:110px;flex:1}}
.stat .n{{font-size:1.8rem;font-weight:800;line-height:1}}
.stat .l{{font-size:.66rem;text-transform:uppercase;letter-spacing:.07em;color:var(--muted);margin-top:.2rem}}
.n-blue{{color:var(--accent)}}.n-green{{color:var(--green)}}.n-red{{color:var(--warn)}}
.n-yellow{{color:var(--yellow)}}.n-purple{{color:var(--purple)}}.n-orange{{color:var(--orange)}}
.resumen-wrap{{background:var(--surface);border:1px solid var(--border);border-radius:10px;
  overflow:hidden;margin-bottom:1.3rem}}
.resumen-wrap h3{{padding:.65rem 1.1rem;font-size:.76rem;text-transform:uppercase;
  letter-spacing:.07em;color:var(--muted);border-bottom:1px solid var(--border)}}
.resumen-wrap table{{width:100%;border-collapse:collapse;font-size:.81rem}}
.resumen-wrap thead{{background:var(--surface2)}}
.resumen-wrap th{{padding:.5rem .85rem;text-align:left;font-size:.68rem;text-transform:uppercase;
  letter-spacing:.06em;color:var(--muted);font-weight:600}}
.resumen-wrap td{{padding:.48rem .85rem;border-top:1px solid var(--border)}}
.resumen-wrap tr:hover td{{background:rgba(255,255,255,.02)}}
.num{{text-align:right;font-variant-numeric:tabular-nums;font-weight:600}}
.charts-grid{{display:grid;grid-template-columns:repeat(auto-fit,minmax(360px,1fr));gap:1rem;margin-bottom:1.3rem}}
.chart-card{{background:var(--surface);border:1px solid var(--border);border-radius:10px;padding:1rem}}
.chart-card h3{{font-size:.76rem;text-transform:uppercase;letter-spacing:.07em;color:var(--muted);margin-bottom:.8rem}}
.chart-card canvas{{max-height:260px}}
.progress-wrap{{position:relative;height:5px;background:var(--surface2)}}
.progress-bar{{height:100%;transition:width .4s}}
.bar-green{{background:var(--green)}}.bar-yellow{{background:var(--yellow)}}.bar-red{{background:var(--warn)}}
.progress-label{{position:absolute;right:.6rem;top:-1.25rem;font-size:.68rem;color:var(--muted)}}
.type-card{{background:var(--surface);border:1px solid var(--border);border-radius:10px;
  margin-bottom:1.1rem;overflow:hidden}}
.type-header{{display:flex;align-items:baseline;gap:1rem;padding:.9rem 1.3rem;
  border-bottom:1px solid var(--border);background:var(--surface2)}}
.type-header h2{{font-size:.98rem;font-weight:700}}
.type-stats{{display:flex;flex-wrap:wrap;gap:.65rem;padding:.85rem 1.3rem;border-bottom:1px solid var(--border)}}
.tstat{{background:var(--surface2);border:1px solid var(--border);border-radius:8px;
  padding:.55rem .85rem;min-width:105px;flex:1}}
.tn{{font-size:1.45rem;font-weight:800;line-height:1}}
.tl{{font-size:.64rem;text-transform:uppercase;letter-spacing:.06em;color:var(--muted);margin-top:.2rem}}
.subcol-card{{background:var(--surface);border:1px solid var(--border);border-radius:9px;
  margin-bottom:.8rem;overflow:hidden}}
.subcol-card-empty{{border-color:var(--warn);border-width:2px}}
.subcol-header{{display:flex;align-items:center;justify-content:space-between;
  padding:.8rem 1.1rem;background:var(--surface2);gap:.8rem;flex-wrap:wrap}}
.subcol-title{{display:flex;align-items:baseline;gap:.6rem;flex-wrap:wrap}}
.subcol-name{{font-weight:700;font-size:.88rem}}
.pid{{font-size:.68rem;color:var(--muted);font-family:monospace}}
.badge-sin-alma{{font-size:.7rem;font-weight:700;color:var(--warn);padding:.1rem .4rem;
  border:1px solid var(--warn);border-radius:4px}}
.subcol-mini-stats{{display:flex;gap:.4rem;font-size:.76rem;font-weight:600;flex-shrink:0}}
.ms{{padding:.1rem .4rem;border-radius:4px;background:var(--surface)}}
.subcol-progress{{height:4px;background:var(--border)}}
details{{border-top:1px solid var(--border)}}
.det-summary{{display:flex;align-items:center;justify-content:space-between;
  padding:.75rem 1.1rem;cursor:pointer;user-select:none;list-style:none;
  font-size:.83rem;font-weight:600}}
.det-summary:hover{{background:rgba(255,255,255,.03)}}
.det-summary.warn{{color:#ffb0b0}}.det-summary.info{{color:#a0c4ff}}
.det-summary.anomaly{{color:var(--orange)}}
.badge-count{{font-size:.76rem;padding:.13rem .45rem;border-radius:20px;
  background:var(--surface2);border:1px solid var(--border);font-weight:700}}
.det-body{{padding:.85rem 1.1rem 1.1rem}}
.tbl-search-wrap{{display:flex;align-items:center;gap:.65rem;margin-bottom:.65rem}}
.tbl-search{{background:var(--surface2);border:1px solid var(--border);color:var(--text);
  padding:.38rem .7rem;border-radius:6px;font-size:.79rem;outline:none;flex:1;max-width:320px}}
.tbl-search:focus{{border-color:var(--accent)}}
.tbl-count{{font-size:.73rem;color:var(--muted)}}
.tbl-wrap{{overflow-x:auto;border-radius:6px;border:1px solid var(--border)}}
table{{width:100%;border-collapse:collapse;font-size:.77rem}}
thead{{background:var(--surface2)}}
th{{padding:.52rem .82rem;text-align:left;font-weight:600;font-size:.68rem;text-transform:uppercase;
  letter-spacing:.06em;color:var(--muted)}}
tbody tr{{border-top:1px solid var(--border)}}
tbody tr:hover{{background:var(--surface2)}}
td{{padding:.43rem .82rem;vertical-align:middle}}
.td-title{{max-width:480px;overflow:hidden;text-overflow:ellipsis;white-space:nowrap}}
.mms{{font-size:.68rem;color:var(--muted);font-family:monospace}}
.anomalia-razon{{font-size:.7rem;color:var(--orange)}}
.ok-msg{{color:var(--green);font-size:.83rem;padding:.45rem 0}}
.link-anchor{{color:var(--accent)}}
.hidden{{display:none!important}}
</style>
</head>
<body>
<header>
  <h1>Auditoría Tesis — Simulación de Migración DSpace → Alma</h1>
  <p>Fuente de verdad: ZIPs ITEM &nbsp;·&nbsp; Generado: {fecha} &nbsp;·&nbsp; Licenciatura omitida</p>
</header>
<nav>
  <button class="active" data-panel="dashboard" onclick="showPanel('dashboard',this)">Dashboard</button>
  {col_nav_btns}
  <button data-panel="anomalias" onclick="showPanel('anomalias',this)">⚠ Anomalías ({g_an})</button>
  {excel_btn}
</nav>

<div class="panel active" id="panel-dashboard">
  <div class="stats">
    <div class="stat"><div class="n n-purple">{g_zip}</div><div class="l">Ítems en ZIPs (esperado)</div></div>
    <div class="stat"><div class="n n-blue">{g_alma}</div><div class="l">Ítems en Alma (actual)</div></div>
    <div class="stat"><div class="n n-green">{g_mat}</div><div class="l">Coinciden</div></div>
    <div class="stat"><div class="n n-red">{g_sz}</div><div class="l">Faltan en Alma</div></div>
    <div class="stat"><div class="n n-yellow">{g_sa}</div><div class="l">Extra en Alma</div></div>
    <div class="stat"><div class="n n-orange">{g_an}</div><div class="l">Anómalos en Alma</div></div>
  </div>
  <div class="resumen-wrap">
    <h3>Resumen por colección (fuente: ZIPs)</h3>
    <table><thead><tr>
      <th>Colección</th><th class="num">Subcols</th>
      <th class="num">ZIPs (esperado)</th><th class="num">Alma (actual)</th>
      <th class="num">Coinciden</th><th class="num">Faltan en Alma</th>
      <th class="num">Extra en Alma</th><th class="num">Anómalos</th><th class="num">% Match</th>
    </tr></thead>
    <tbody>{resumen_rows}</tbody></table>
  </div>
  <div class="charts-grid">
    <div class="chart-card">
      <h3>ZIPs vs Alma por colección</h3>
      <canvas id="chartComp"></canvas>
    </div>
    <div class="chart-card">
      <h3>Estado global (base: ZIPs)</h3>
      <canvas id="chartDonut"></canvas>
    </div>
  </div>
</div>

{col_panels}

<div class="panel" id="panel-anomalias">
  {_panel_anomalias(data)}
</div>

{excel_panel}

<script>
function showPanel(id, btn) {{
  document.querySelectorAll('.panel').forEach(p => p.classList.remove('active'));
  document.querySelectorAll('nav button').forEach(b => b.classList.remove('active'));
  document.getElementById('panel-' + id).classList.add('active');
  if (btn) btn.classList.add('active');
}}
Chart.defaults.color = '#7c85a2';
Chart.defaults.borderColor = '#2e3350';
const bOpts = {{
  responsive:true,
  plugins:{{
    legend:{{display:true,position:'bottom',labels:{{color:'#7c85a2',font:{{size:11}}}}}},
    tooltip:{{backgroundColor:'#22263a',borderColor:'#2e3350',borderWidth:1}}
  }},
  scales:{{
    x:{{ticks:{{color:'#7c85a2'}},grid:{{color:'#2e3350'}}}},
    y:{{ticks:{{color:'#7c85a2'}},grid:{{color:'#2e3350'}}}}
  }}
}};
new Chart(document.getElementById('chartComp'),{{
  type:'bar',
  data:{{
    labels:{json.dumps(chart_labels, ensure_ascii=False)},
    datasets:[
      {{label:'ZIPs (esperado)',data:{json.dumps(chart_zip)},   backgroundColor:'rgba(180,138,247,.75)',borderRadius:4}},
      {{label:'Alma (actual)',  data:{json.dumps(chart_alma)},  backgroundColor:'rgba(58,134,255,.75)', borderRadius:4}},
      {{label:'Coinciden',     data:{json.dumps(chart_mat)},   backgroundColor:'rgba(46,196,182,.75)', borderRadius:4}},
      {{label:'Faltan en Alma',data:{json.dumps(chart_sz)},    backgroundColor:'rgba(255,107,107,.75)',borderRadius:4}},
      {{label:'Extra en Alma', data:{json.dumps(chart_sa)},    backgroundColor:'rgba(255,209,102,.75)',borderRadius:4}},
    ]
  }},
  options:{{...bOpts}}
}});
new Chart(document.getElementById('chartDonut'),{{
  type:'doughnut',
  data:{{
    labels:['Coinciden','Faltan en Alma','Extra en Alma','Anómalos'],
    datasets:[{{
      data:[{g_mat},{g_sz},{g_sa},{g_an}],
      backgroundColor:['#2ec4b6','#ff6b6b','#ffd166','#f4a261'],
      borderWidth:0,hoverOffset:6
    }}]
  }},
  options:{{responsive:true,plugins:{{
    legend:{{display:true,position:'bottom',labels:{{color:'#7c85a2',font:{{size:11}}}}}},
    tooltip:{{backgroundColor:'#22263a',borderColor:'#2e3350',borderWidth:1}}
  }}}}
}});
document.querySelectorAll('.tbl-search').forEach(inp=>{{
  inp.addEventListener('input',()=>{{
    const q=inp.value.toLowerCase();
    const tbl=document.getElementById(inp.dataset.table);
    if(!tbl)return;
    let vis=0;
    tbl.querySelectorAll('tbody tr').forEach(row=>{{
      const show=row.textContent.toLowerCase().includes(q);
      row.classList.toggle('hidden',!show);
      if(show)vis++;
    }});
    const cnt=inp.parentElement.querySelector('.tbl-count');
    if(cnt)cnt.textContent=vis+' registros';
  }});
}});
</script>
</body>
</html>"""


# ─── Main ──────────────────────────────────────────────────────────────────────
def main():
    parser = argparse.ArgumentParser(
        description="Simulación de migración: ZIPs METS (fuente) vs XMLs Alma."
    )
    parser.add_argument("--base-dir", default=".", help="Carpeta raíz del proyecto (default: .)")
    parser.add_argument("--output", "-o", default="reporte_tesis.html")
    parser.add_argument("--excel", default="reporte_tesis.xlsx")
    parser.add_argument("--sin-excel", action="store_true")
    args = parser.parse_args()

    base  = Path(args.base_dir)
    fecha = datetime.now().strftime("%Y-%m-%d %H:%M")
    data: dict[str, dict] = {}

    for key, cfg in COLECCIONES.items():
        zip_dir  = base / cfg["zip_dir"]
        alma_dir = base / cfg["alma_dir"]

        print(f"\n[{cfg['label']}]")

        # 1. ZIPs (fuente de verdad)
        if not zip_dir.exists():
            print(f"  [OMITIDO] Carpeta ZIP no encontrada: {zip_dir}")
            continue
        zip_items = leer_coleccion_zips(zip_dir)
        zip_grupos = agrupar_por_subcol(zip_items)
        print(f"  → {len(zip_items)} ítems ZIP en {len(zip_grupos)} subcolecciones")

        # 2. Alma (estado actual)
        alma_subcols: list[dict] = []
        if alma_dir.exists():
            alma_subcols = leer_coleccion_alma(alma_dir)
            n_alma_items = sum(len(sc["items"]) for sc in alma_subcols)
            print(f"  → {len(alma_subcols)} XMLs Alma, {n_alma_items} ítems")
        else:
            print(f"  [AVISO] Carpeta Alma no encontrada: {alma_dir}")

        # 3. Comparar
        resultado = comparar_coleccion(zip_grupos, alma_subcols)
        t = resultado["totales"]
        print(
            f"  → Coinciden: {t['matched']} | "
            f"Faltan en Alma: {t['solo_zip']} | "
            f"Extra en Alma: {t['solo_alma']} | "
            f"Anómalos: {t['anomalos']} | "
            f"Subcols sin Alma: {t['subcols_sin_alma']}"
        )

        data[key] = {"cfg": cfg, "resultado": resultado}

    if not data:
        print("[ERROR] No se procesó ninguna colección.", file=sys.stderr)
        sys.exit(1)

    # Excel (opcional)
    excel_data = None
    if not args.sin_excel:
        excel_path = Path(args.excel)
        if not PANDAS_OK:
            print("\n[AVISO] pandas no instalado — se omite Excel.")
        elif not excel_path.exists():
            print(f"\n[AVISO] '{excel_path}' no encontrado — se omite Excel.")
        else:
            print(f"\n[Excel] Leyendo {excel_path.name} …")
            excel_items = leer_excel(excel_path)
            print(f"  → {len(excel_items)} registros")
            zip_ids = leer_ids_zips_rapido(base)
            excel_data = comparar_excel_vs_zips(excel_items, zip_ids)
            print(
                f"  → Encontrados: {excel_data['total_matched']} | "
                f"Solo Excel: {excel_data['total_solo_excel']} | "
                f"Solo ZIP: {excel_data['total_solo_zip']}"
            )

    output_path = Path(args.output)
    print(f"\nGenerando {output_path} …")
    output_path.write_text(build_html(data, excel_data, fecha), encoding="utf-8")
    print(f"Listo → {output_path.resolve()}")


if __name__ == "__main__":
    main()
