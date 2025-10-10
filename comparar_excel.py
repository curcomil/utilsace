# comparar_y_exportar_fuzzy_volumenes_display.py
import sys
import re
import json
import unicodedata
import argparse
import pandas as pd
from openpyxl import load_workbook, Workbook
from openpyxl.styles import PatternFill
from rapidfuzz import process, fuzz

# ===================== Normalización de texto y encabezados =====================

PUNCT_TO_SPACE = r"[^\w\s]"
DASHES = "‐-‒–—―"

def strip_accents(s: str) -> str:
    return "".join(ch for ch in unicodedata.normalize("NFKD", s) if unicodedata.category(ch) != "Mn")

def normalize_title(text: str) -> str:
    """Clave canónica para Título (dedupe): sin tildes, casefold, sin puntuación, espacios colapsados."""
    if text is None:
        return ""
    s = str(text)
    s = strip_accents(s).casefold()
    for ch in "/\\" + DASHES + "_":
        s = s.replace(ch, " ")
    s = re.sub(PUNCT_TO_SPACE, " ", s, flags=re.UNICODE)
    s = re.sub(r"\s+", " ", s).strip()
    return s

def normalize_classif(text: str) -> str:
    """Clave canónica para Clasificación/volumen en dedupe."""
    if text is None:
        return ""
    s = strip_accents(str(text)).casefold().strip()
    s = re.sub(r"\s+", " ", s)
    return s

def canon_header(h: str) -> str:
    """Encabezado en UPPER sin acentos para lógica interna."""
    return strip_accents(h).strip().upper()

def pretty_header(h: str) -> str:
    """Encabezado final bonito."""
    uh = canon_header(h)
    if uh in ("TITULO", "TIULO"):
        return "Titulo"
    if uh in ("CLASIFICACION", "CLASIFICACIÓN"):
        return "Clasificacion"
    return h.title()

# ===================== Limpieza para mostrar (exportar) =====================

def clean_display_title(text: str) -> str:
    """Limpieza visual para exportar: quita comillas (rectas y tipográficas), quita / y \\ y colapsa espacios."""
    if text is None:
        return ""
    s = str(text)
    # Comillas tipográficas + rectas
    s = (s.replace("\u201c", "")
           .replace("\u201d", "")
           .replace("\u2018", "")
           .replace("\u2019", "")
           .replace('"', ""))
    # Slashes
    s = s.replace("/", " ").replace("\\", " ")
    # Colapsar espacios y recortar
    s = re.sub(r"\s+", " ", s).strip()
    # Limpieza por si quedaron separadores en extremos
    s = re.sub(r"^[\/\s]+", "", s)
    s = re.sub(r"[\/\s]+$", "", s)
    return s

# ===================== Colores (lectura y escritura) =====================

def get_cell_argb_or_none(cell):
    fill = getattr(cell, "fill", None)
    if not fill or getattr(fill, "patternType", None) != "solid":
        return None
    fg = getattr(fill, "fgColor", None)
    if not fg or getattr(fg, "type", None) != "rgb":
        return None
    argb = fg.rgb
    if not isinstance(argb, str):
        return None
    argb = argb.upper()
    if argb in ("00000000", "000000", ""):
        return None
    if len(argb) not in (6, 8):
        return None
    return argb

def apply_argb_fill(cell, argb: str):
    if not isinstance(argb, str) or not argb:
        return
    argb = argb.upper()
    if argb in ("00000000", "000000", ""):
        return
    if len(argb) == 6:  # RRGGBB -> AARRGGBB
        argb = "FF" + argb
    if len(argb) != 8:
        return
    try:
        cell.fill = PatternFill(fill_type="solid", start_color=argb, end_color=argb)
    except Exception:
        pass

# ===================== Lectura de archivos con color =====================

def read_with_color(path: str):
    """
    Lee un Excel con pandas y extrae color ARGB del Titulo usando openpyxl.
    Devuelve: (rows:list[dict], cols_upper:list[str])
    """
    df = pd.read_excel(path)
    wb = load_workbook(path, data_only=True)
    ws = wb.active

    original_cols = list(df.columns)
    cols_upper = [canon_header(c) for c in original_cols]
    df.columns = cols_upper

    # TITULO
    titulo_key = None
    for guess in ("TITULO", "TIULO"):
        if guess in df.columns:
            titulo_key = "TITULO"
            if guess != "TITULO":
                df.rename(columns={guess: "TITULO"}, inplace=True)
            break
    if not titulo_key:
        raise KeyError(f"No encuentro columna de Título en {path} (busqué TIULO/TITULO)")

    # CLASIFICACION (opcional)
    clasif_key = None
    for g in ("CLASIFICACION", "CLASIFICACIÓN"):
        if g in df.columns:
            if g != "CLASIFICACION":
                df.rename(columns={g: "CLASIFICACION"}, inplace=True)
            clasif_key = "CLASIFICACION"
            break

    titulo_col_index = list(df.columns).index("TITULO") + 1  # openpyxl 1-based

    rows = []
    for idx, row in df.iterrows():
        cell = ws.cell(row=idx + 2, column=titulo_col_index)
        argb = get_cell_argb_or_none(cell)
        rec = row.to_dict()
        rec["TITULO"] = rec.get("TITULO")
        if clasif_key:
            rec["CLASIFICACION"] = rec.get("CLASIFICACION")
        rec["__COLOR__"] = argb
        rows.append(rec)

    return rows, list(df.columns)

# ===================== Fuzzy helper =====================

def find_fuzzy_key(query_key: str, existing_keys, threshold: int) -> str | None:
    if not existing_keys:
        return None
    match = process.extractOne(query_key, existing_keys, scorer=fuzz.QRatio)
    if not match:
        return None
    best_key, score, _ = match
    return best_key if score >= threshold else None

# ===================== Pipeline principal =====================

def main():
    parser = argparse.ArgumentParser(
        description="Comparar Excels, deduplicar por (Titulo, Clasificacion), fuzzy opcional, unión de columnas y exportar con colores."
    )
    parser.add_argument("otros", nargs="*", help="Rutas de archivos extra.")
    parser.add_argument("--fuzzy", action="store_true", help="Agrupar títulos casi iguales (solo por Titulo).")
    parser.add_argument("--threshold", type=int, default=90, help="Umbral fuzzy 0-100 (default 90).")
    parser.add_argument("--main", default="C:/Users/26193/Desktop/Work/Tests/tesis_digi_main.xlsx",
                        help="Ruta del main.xlsx (default conocida).")
    args = parser.parse_args()

    main_path = args.main
    other_paths = args.otros
    use_fuzzy = args.fuzzy
    threshold = max(0, min(100, args.threshold))

    # 1) Carga MAIN
    main_rows, main_cols_upper = read_with_color(main_path)

    # 2) Diccionario maestro por clave compuesta (titulo_norm, clasif_norm)
    master: dict[tuple[str, str], dict] = {}

    def make_key_parts(record: dict) -> tuple[str, str]:
        t = normalize_title(record.get("TITULO", ""))
        c = normalize_classif(record.get("CLASIFICACION", ""))
        return t, c

    def upsert(record):
        title_key, class_key = make_key_parts(record)
        target = (title_key, class_key)

        if use_fuzzy and master:
            existing_title_keys = list({k[0] for k in master.keys()})
            cand_title = find_fuzzy_key(title_key, existing_title_keys, threshold)
            if cand_title is not None:
                candidate_key = (cand_title, class_key)
                target = candidate_key if candidate_key in master else (title_key, class_key)

        if target not in master:
            master[target] = record
        else:
            if not master[target].get("__COLOR__") and record.get("__COLOR__"):
                master[target]["__COLOR__"] = record["__COLOR__"]

    for r in main_rows:
        upsert(r)

    # 3) Lee OTROS, mezcla y reúne todas las columnas (unión)
    all_cols_upper = set(main_cols_upper)
    for path in other_paths:
        try:
            rows, cols_upper = read_with_color(path)
        except Exception as e:
            print(f"Error leyendo {path}: {e}")
            continue
        for r in rows:
            upsert(r)
        for c in cols_upper:
            all_cols_upper.add(c)

    # 4) Orden de salida: Titulo, Clasificacion (si existe), luego main, luego extras
    all_cols_upper = list(all_cols_upper)

    want_order = []
    if "TITULO" in all_cols_upper or "TIULO" in all_cols_upper:
        want_order.append("Titulo")
    if "CLASIFICACION" in all_cols_upper or "CLASIFICACIÓN" in all_cols_upper:
        want_order.append("Clasificacion")

    def is_core(h): return canon_header(h) in ("TITULO", "TIULO", "CLASIFICACION", "CLASIFICACIÓN")

    # columnas originales del main en orden
    for c in main_cols_upper:
        if not is_core(c):
            ph = pretty_header(c)
            if ph not in want_order:
                want_order.append(ph)

    # columnas nuevas (no estaban en main)
    main_pretty = {pretty_header(c) for c in main_cols_upper}
    extras = []
    for c in all_cols_upper:
        ph = pretty_header(c)
        if ph not in want_order and ph not in main_pretty:
            extras.append(ph)
    for ph in sorted(set(extras)):
        want_order.append(ph)

    # 5) Construye dataset final (usa clean_display_title para exportar el Titulo)
    dataset = []
    for (_, _), rec in master.items():
        out = {}
        # Titulo limpio para mostrar
        raw_title = rec.get("TITULO")
        out["Titulo"] = clean_display_title(raw_title)

        # Clasificacion si aplica
        if "Clasificacion" in want_order:
            out["Clasificacion"] = rec.get("CLASIFICACION", "")

        # Resto de columnas
        for raw_col in all_cols_upper:
            ch = canon_header(raw_col)
            if ch in ("TITULO", "TIULO", "CLASIFICACION", "CLASIFICACIÓN"):
                continue
            ph = pretty_header(raw_col)
            out[ph] = rec.get(ch, rec.get(raw_col, ""))

        out["__COLOR__"] = rec.get("__COLOR__")
        dataset.append(out)

    # 6) Exporta JSON
    with open("resultado.json", "w", encoding="utf-8") as f:
        json.dump(dataset, f, ensure_ascii=False, indent=2)

    # 7) Exporta Excel con color replicado en 'Titulo'
    wb = Workbook()
    ws = wb.active
    ws.title = "Resultado"

    # Encabezados
    for j, col in enumerate(want_order, start=1):
        ws.cell(row=1, column=j, value=col)

    titulo_col_idx = want_order.index("Titulo") + 1

    for i, rec in enumerate(dataset, start=2):
        for j, col in enumerate(want_order, start=1):
            ws.cell(row=i, column=j, value=rec.get(col, ""))
        # pinta Titulo con color original si hay
        apply_argb_fill(ws.cell(row=i, column=titulo_col_idx), rec.get("__COLOR__"))

    wb.save("resultado.xlsx")
    print(f"✅ Listo: {len(dataset)} registros únicos por (Título, Clasificación) → resultado.json y resultado.xlsx")
    if use_fuzzy:
        print(f"🤖 Fuzzy ON (umbral {threshold}).")

if __name__ == "__main__":
    main()
