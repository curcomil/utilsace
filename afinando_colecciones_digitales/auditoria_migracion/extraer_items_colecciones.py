"""
Recorre una carpeta buscando ZIPs que empiecen con COLLECTION@, extrae el
título de la colección y los handles de sus ítems desde el mets.xml interno,
y guarda el resultado en un archivo JSON.

Uso:
    python extraer_items_colecciones.py --carpeta <ruta> --salida colecciones.json
"""

import argparse
import json
import sys
import zipfile
import xml.etree.ElementTree as ET
from pathlib import Path

import pandas as pd

NS = {
    "mets": "http://www.loc.gov/METS/",
    "dim": "http://www.dspace.org/xmlns/dspace/dim",
    "xlink": "http://www.w3.org/1999/xlink",
}

XLINK_HREF = "{http://www.w3.org/1999/xlink}href"


def extraer_datos_coleccion(root: ET.Element) -> tuple[str | None, list[str]]:
    title = None
    for field in root.findall(".//dim:dim[@dspaceType='COLLECTION']/dim:field", NS):
        if field.get("element") == "title" and field.get("qualifier") is None:
            title = field.text
            break

    items = []
    struct_map = root.find(
        ".//mets:structMap[@TYPE='LOGICAL'][@LABEL='DSpace Object']", NS
    )
    if struct_map is not None:
        contents_div = struct_map.find("mets:div[@TYPE='DSpace Object Contents']", NS)
        if contents_div is not None:
            for item_div in contents_div.findall("mets:div[@TYPE='DSpace ITEM']", NS):
                mptr = item_div.find("mets:mptr[@LOCTYPE='HANDLE']", NS)
                if mptr is not None:
                    href = mptr.get(XLINK_HREF)
                    if href:
                        items.append(href)

    return title, items


def procesar_carpeta(carpeta: Path) -> list[dict]:
    colecciones = []
    zips = sorted(carpeta.glob("COLLECTION@*.zip"))
    if not zips:
        print(f"No se encontraron archivos COLLECTION@*.zip en {carpeta}")
        return colecciones

    for zip_path in zips:
        print(f"Procesando {zip_path.name}...", end=" ")
        with zipfile.ZipFile(zip_path, "r") as zf:
            mets_name = next(
                (n for n in zf.namelist() if n.lower().endswith("mets.xml")), None
            )
            if mets_name is None:
                print("[!] mets.xml no encontrado, se omite.")
                continue

            with zf.open(mets_name) as f:
                root = ET.parse(f).getroot()

        title, items = extraer_datos_coleccion(root)
        print(f"'{title}' — {len(items)} ítem(s)")
        colecciones.append({"titulo": title, "zip": zip_path.name, "items": items})

    return colecciones


def auditar_colecciones(colecciones: list[dict], excel_path: Path) -> list[dict]:
    df = pd.read_excel(excel_path)

    col_registro = "Número de registro"
    col_coleccion = "Nombre de la colección"

    excel_lookup: dict[str, str] = {}
    for _, row in df.iterrows():
        handle = str(row[col_registro]).strip()
        if handle.startswith("hdl:"):
            handle = handle[4:]
        excel_lookup[handle] = str(row[col_coleccion]).strip()

    resultados = []
    for col in colecciones:
        titulo = col["titulo"] or ""
        for item in col["items"]:
            if item not in excel_lookup:
                status = "NO_ENCONTRADO"
                coleccion_excel = None
            elif excel_lookup[item].lower() == titulo.lower():
                status = "OK"
                coleccion_excel = excel_lookup[item]
            else:
                status = "MISMATCH"
                coleccion_excel = excel_lookup[item]

            resultados.append(
                {
                    "handle": item,
                    "coleccion_mets": titulo,
                    "coleccion_excel": coleccion_excel,
                    "status": status,
                }
            )

    return resultados


def escribir_reporte(resultados: list[dict], reporte_path: Path) -> None:
    ok = [r for r in resultados if r["status"] == "OK"]
    mismatch = [r for r in resultados if r["status"] == "MISMATCH"]
    no_encontrado = [r for r in resultados if r["status"] == "NO_ENCONTRADO"]

    lines = [
        "REPORTE DE AUDITORÍA DE COLECCIONES",
        "=" * 60,
        f"Total ítems en METS:                {len(resultados)}",
        f"  ✔  Correctos (colección coincide): {len(ok)}",
        f"  ✘  Colección incorrecta (mismatch):{len(mismatch)}",
        f"  ?  No encontrados en Excel:        {len(no_encontrado)}",
        "",
    ]

    if mismatch:
        lines += ["ÍTEMS EN COLECCIÓN INCORRECTA", "-" * 60]
        for r in mismatch:
            lines += [
                f"  Handle:          {r['handle']}",
                f"  Colección METS:  {r['coleccion_mets']}",
                f"  Colección Excel: {r['coleccion_excel']}",
                "",
            ]

    if no_encontrado:
        lines += ["ÍTEMS NO ENCONTRADOS EN EXCEL", "-" * 60]
        for r in no_encontrado:
            lines += [
                f"  Handle:         {r['handle']}",
                f"  Colección METS: {r['coleccion_mets']}",
                "",
            ]

    reporte_path.write_text("\n".join(lines), encoding="utf-8")
    print(
        f"Reporte escrito en '{reporte_path}' "
        f"({len(mismatch)} mismatch, {len(no_encontrado)} no encontrados)."
    )


def main():
    parser = argparse.ArgumentParser(
        description="Extrae ítems de colecciones DSpace desde ZIPs METS y audita contra Excel."
    )
    parser.add_argument(
        "--carpeta",
        type=Path,
        default=Path(r"C:\Users\26193\Desktop\Mets\amc"),
        help="Carpeta donde buscar los ZIPs de colección.",
    )
    parser.add_argument(
        "--salida",
        type=Path,
        default=Path("colecciones_amc_items.json"),
        help="Ruta del archivo JSON de salida.",
    )
    parser.add_argument(
        "--excel",
        type=Path,
        default=Path("listado_completo.xlsx"),
        help="Excel con columnas 'Número de registro' y 'Nombre de la colección'.",
    )
    parser.add_argument(
        "--json",
        dest="json_entrada",
        type=Path,
        default=Path("colecciones_amc_items.json"),
        help="JSON previo para auditar sin re-extraer (omite --carpeta).",
    )
    parser.add_argument(
        "--reporte",
        type=Path,
        default=Path("reporte_auditoria_colecciones.txt"),
        help="Ruta del reporte TXT de auditoría.",
    )
    args = parser.parse_args()

    if args.json_entrada:
        with open(args.json_entrada, encoding="utf-8") as f:
            colecciones = json.load(f)
        print(
            f"JSON cargado desde '{args.json_entrada}' ({len(colecciones)} colecciones)."
        )
    else:
        if not args.carpeta.is_dir():
            print(f"Error: la carpeta '{args.carpeta}' no existe.", file=sys.stderr)
            sys.exit(1)
        colecciones = procesar_carpeta(args.carpeta)
        with open(args.salida, "w", encoding="utf-8") as f:
            json.dump(colecciones, f, ensure_ascii=False, indent=2)
        print(f"\nJSON guardado en '{args.salida}' ({len(colecciones)} colecciones).")

    if args.excel:
        if not args.excel.is_file():
            print(f"Error: el Excel '{args.excel}' no existe.", file=sys.stderr)
            sys.exit(1)
        print(f"\nAuditando contra '{args.excel}'...")
        resultados = auditar_colecciones(colecciones, args.excel)
        escribir_reporte(resultados, args.reporte)


if __name__ == "__main__":
    main()
