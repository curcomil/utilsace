import os
from pathlib import Path
import zipfile
import sys
import xml.etree.ElementTree as ET
from collections import defaultdict
import json
from datetime import date
from openpyxl import Workbook
from openpyxl.styles import Font, PatternFill, Alignment, Border, Side
from openpyxl.utils import get_column_letter


def crear_colecciones(ruta):
    colecciones = []
    for zip in Path(ruta).rglob("*.zip"):
        if zip.name.startswith("COLLECTION"):
            try:
                with zipfile.ZipFile(zip, "r") as zip_ref:
                    for file in zip_ref.namelist():
                        if file.startswith("mets.xml"):
                            collection_dict = {}
                            with zip_ref.open(file) as xml_file:
                                tree = ET.parse(xml_file)
                                root = tree.getroot()
                                ns = {
                                    "mets": "http://www.loc.gov/METS/",
                                    "dim": "http://www.dspace.org/xmlns/dspace/dim",
                                    "xlink": "http://www.w3.org/1999/xlink",
                                }
                                nodo_titulo = root.find(
                                    ".//dim:field[@element='title']", ns
                                )
                                nombre_coleccion = (
                                    nodo_titulo.text
                                    if nodo_titulo is not None
                                    else "Título no encontrado"
                                )
                                collection_dict["nombre_coleccion"] = nombre_coleccion
                                items_handles = []
                                nodos_items = root.findall(
                                    ".//mets:div[@TYPE='DSpace ITEM']/mets:mptr", ns
                                )

                                for nodo in nodos_items:
                                    href = nodo.get(
                                        "{http://www.w3.org/1999/xlink}href"
                                    )
                                    if href:
                                        items_handles.append(href)
                                collection_dict["items_handles"] = items_handles
                                colecciones.append(collection_dict)

            except Exception as e:
                print(f"Error al procesar {zip.name}: {e}")
        else:
            continue
    print(f"Total de colecciones encontradas: {len(colecciones)}")
    return colecciones


def indexar_items_en_disco(ruta: str) -> set:
    return {f.name for f in Path(ruta).glob("ITEM*.zip")}


def enlistar_items(colecciones: list, ruta: str, items_en_disco: set) -> list:
    for coleccion in colecciones:
        items = []
        items_faltantes = []
        for handle in coleccion["items_handles"]:
            name_zip = f"ITEM@{handle.replace('/', '-')}.zip"
            if name_zip in items_en_disco:
                with zipfile.ZipFile(os.path.join(ruta, name_zip), "r") as zip_ref:
                    for file in zip_ref.namelist():
                        if file.startswith("mets.xml"):
                            with zip_ref.open(file) as xml_file:
                                tree = ET.parse(xml_file)
                                root = tree.getroot()
                                ns = {"dim": "http://www.dspace.org/xmlns/dspace/dim"}
                                nodo_dim = root.find(
                                    ".//dim:dim[@dspaceType='ITEM']", ns
                                )
                                nodo_titulo = nodo_dim.find(
                                    "./dim:field[@element='title']", ns
                                )
                                titulo = (
                                    nodo_titulo.text
                                    if nodo_titulo is not None
                                    else "Sin título"
                                )
                                nodo_id = nodo_dim.find(
                                    "./dim:field[@element='identifier']", ns
                                )
                                identificador = (
                                    nodo_id.text if nodo_id is not None else "Sin ID"
                                )
                                items.append({"titulo": titulo, "identificador": identificador})
            else:
                items_faltantes.append(handle)
        coleccion["items"] = items
        coleccion["items_faltantes"] = items_faltantes

    return colecciones


def generar_xlsx(reporte: list, ruta_salida: str, total_en_disco: int = 0, huerfanos: list = None, total_referencias: int = 0, total_unicos: int = 0, items_compartidos: dict = None):
    wb = Workbook()
    COLOR_HEADER = "1F4E79"
    COLOR_SUBHEADER = "2E75B6"
    COLOR_FILA_PAR = "DEEAF1"
    borde = Border(
        left=Side(style="thin"),
        right=Side(style="thin"),
        top=Side(style="thin"),
        bottom=Side(style="thin"),
    )

    def estilo_header(cell, size=12):
        cell.font = Font(bold=True, color="FFFFFF", size=size)
        cell.fill = PatternFill("solid", fgColor=COLOR_HEADER)
        cell.alignment = Alignment(horizontal="center", vertical="center")
        cell.border = borde

    def estilo_subheader(cell):
        cell.font = Font(bold=True, color="FFFFFF", size=11)
        cell.fill = PatternFill("solid", fgColor=COLOR_SUBHEADER)
        cell.alignment = Alignment(horizontal="center", vertical="center")
        cell.border = borde

    def estilo_celda(cell, negrita=False, alineacion="left", fila_par=False):
        cell.font = Font(bold=negrita, size=10)
        cell.alignment = Alignment(horizontal=alineacion, vertical="center", wrap_text=True)
        cell.border = borde
        if fila_par:
            cell.fill = PatternFill("solid", fgColor=COLOR_FILA_PAR)

    # ── Hoja 1: Resumen ──────────────────────────────────────────
    ws_resumen = wb.active
    ws_resumen.title = "Resumen"
    total_faltantes = sum(len(c.get("items_faltantes", [])) for c in reporte)
    COLOR_ALERTA = "C00000"

    ws_resumen.merge_cells("A1:D1")
    titulo_cell = ws_resumen["A1"]
    titulo_cell.value = "REPORTE DE ESTRUCTURA DE TESIS"
    estilo_header(titulo_cell, size=14)
    ws_resumen.row_dimensions[1].height = 30

    huerfanos = huerfanos or []

    ws_resumen.merge_cells("A2:C2")
    ws_resumen["A2"].value = "Total de colecciones"
    ws_resumen["A2"].font = Font(bold=True, size=10)
    ws_resumen["A2"].alignment = Alignment(horizontal="right")
    ws_resumen["D2"].value = len(reporte)
    ws_resumen["D2"].alignment = Alignment(horizontal="center")

    ws_resumen.merge_cells("A3:C3")
    ws_resumen["A3"].value = "Tesis únicas (handles únicos)"
    ws_resumen["A3"].font = Font(bold=True, size=10)
    ws_resumen["A3"].alignment = Alignment(horizontal="right")
    ws_resumen["D3"].value = total_unicos
    ws_resumen["D3"].alignment = Alignment(horizontal="center")

    ws_resumen.merge_cells("A4:C4")
    ws_resumen["A4"].value = "Referencias totales (con repeticiones)"
    ws_resumen["A4"].font = Font(bold=True, size=10)
    ws_resumen["A4"].alignment = Alignment(horizontal="right")
    ws_resumen["D4"].value = total_referencias
    ws_resumen["D4"].alignment = Alignment(horizontal="center")

    items_compartidos = items_compartidos or {}
    COLOR_COMPARTIDO = "7030A0"

    ws_resumen.merge_cells("A5:C5")
    ws_resumen["A5"].value = "Items compartidos (en 2+ colecciones)"
    ws_resumen["A5"].font = Font(bold=True, size=10, color=COLOR_COMPARTIDO if items_compartidos else "000000")
    ws_resumen["A5"].alignment = Alignment(horizontal="right")
    ws_resumen["D5"].value = len(items_compartidos)
    ws_resumen["D5"].font = Font(bold=True, color=COLOR_COMPARTIDO if items_compartidos else "000000")
    ws_resumen["D5"].alignment = Alignment(horizontal="center")

    ws_resumen.merge_cells("A6:C6")
    ws_resumen["A6"].value = "Items faltantes"
    ws_resumen["A6"].font = Font(bold=True, size=10, color=COLOR_ALERTA)
    ws_resumen["A6"].alignment = Alignment(horizontal="right")
    ws_resumen["D6"].value = total_faltantes
    ws_resumen["D6"].font = Font(bold=True, color=COLOR_ALERTA if total_faltantes else "000000")
    ws_resumen["D6"].alignment = Alignment(horizontal="center")

    ws_resumen.merge_cells("A7:C7")
    ws_resumen["A7"].value = "ITEM*.zip en disco"
    ws_resumen["A7"].font = Font(bold=True, size=10)
    ws_resumen["A7"].alignment = Alignment(horizontal="right")
    ws_resumen["D7"].value = total_en_disco
    ws_resumen["D7"].alignment = Alignment(horizontal="center")

    ws_resumen.merge_cells("A8:C8")
    ws_resumen["A8"].value = "Huérfanos (en disco, no referenciados)"
    ws_resumen["A8"].font = Font(bold=True, size=10, color=COLOR_ALERTA if huerfanos else "000000")
    ws_resumen["A8"].alignment = Alignment(horizontal="right")
    ws_resumen["D8"].value = len(huerfanos)
    ws_resumen["D8"].font = Font(bold=True, color=COLOR_ALERTA if huerfanos else "000000")
    ws_resumen["D8"].alignment = Alignment(horizontal="center")

    ws_resumen.append([])

    headers_resumen = ["#", "Colección", "Tesis encontradas", "Items faltantes"]
    ws_resumen.append(headers_resumen)
    for col, _ in enumerate(headers_resumen, 1):
        estilo_subheader(ws_resumen.cell(ws_resumen.max_row, col))

    for i, coleccion in enumerate(reporte, 1):
        n = len(coleccion.get("items", []))
        nf = len(coleccion.get("items_faltantes", []))
        fila = [i, coleccion["nombre_coleccion"], n, nf if nf else "-"]
        ws_resumen.append(fila)
        par = i % 2 == 0
        estilo_celda(ws_resumen.cell(ws_resumen.max_row, 1), alineacion="center", fila_par=par)
        estilo_celda(ws_resumen.cell(ws_resumen.max_row, 2), fila_par=par)
        estilo_celda(ws_resumen.cell(ws_resumen.max_row, 3), alineacion="center", fila_par=par)
        cell_faltantes = ws_resumen.cell(ws_resumen.max_row, 4)
        estilo_celda(cell_faltantes, alineacion="center", fila_par=par)
        if nf:
            cell_faltantes.font = Font(bold=True, color=COLOR_ALERTA, size=10)

    ws_resumen.column_dimensions["A"].width = 6
    ws_resumen.column_dimensions["B"].width = 50
    ws_resumen.column_dimensions["C"].width = 20
    ws_resumen.column_dimensions["D"].width = 18
    ws_resumen.freeze_panes = "A11"

    # ── Hoja 2: Detalle ───────────────────────────────────────────
    ws_detalle = wb.create_sheet("Detalle")

    headers_detalle = ["#", "Colección", "# Tesis", "Título", "Identificador"]
    ws_detalle.append(headers_detalle)
    for col, _ in enumerate(headers_detalle, 1):
        estilo_subheader(ws_detalle.cell(1, col))
    ws_detalle.row_dimensions[1].height = 22
    ws_detalle.freeze_panes = "A2"

    fila_global = 1
    for i, coleccion in enumerate(reporte, 1):
        items = coleccion.get("items", [])
        if not items:
            fila_global += 1
            ws_detalle.append([i, coleccion["nombre_coleccion"], "-", "(sin tesis)", "-"])
            par = fila_global % 2 == 0
            for col in range(1, 6):
                estilo_celda(ws_detalle.cell(ws_detalle.max_row, col), fila_par=par)
            continue
        for j, item in enumerate(items, 1):
            fila_global += 1
            par = fila_global % 2 == 0
            ws_detalle.append([i, coleccion["nombre_coleccion"], j, item["titulo"], item["identificador"]])
            estilo_celda(ws_detalle.cell(ws_detalle.max_row, 1), alineacion="center", fila_par=par)
            estilo_celda(ws_detalle.cell(ws_detalle.max_row, 2), fila_par=par)
            estilo_celda(ws_detalle.cell(ws_detalle.max_row, 3), alineacion="center", fila_par=par)
            estilo_celda(ws_detalle.cell(ws_detalle.max_row, 4), fila_par=par)
            estilo_celda(ws_detalle.cell(ws_detalle.max_row, 5), alineacion="center", fila_par=par)

    ws_detalle.column_dimensions["A"].width = 6
    ws_detalle.column_dimensions["B"].width = 45
    ws_detalle.column_dimensions["C"].width = 10
    ws_detalle.column_dimensions["D"].width = 60
    ws_detalle.column_dimensions["E"].width = 20

    # ── Hoja 3: Faltantes ─────────────────────────────────────────
    ws_faltantes = wb.create_sheet("Faltantes")

    ws_faltantes.merge_cells("A1:C1")
    enc_faltantes = ws_faltantes["A1"]
    enc_faltantes.value = "ITEMS REFERENCIADOS SIN ARCHIVO .ZIP"
    enc_faltantes.font = Font(bold=True, color="FFFFFF", size=13)
    enc_faltantes.fill = PatternFill("solid", fgColor=COLOR_ALERTA)
    enc_faltantes.alignment = Alignment(horizontal="center", vertical="center")
    enc_faltantes.border = borde
    ws_faltantes.row_dimensions[1].height = 28

    headers_faltantes = ["#", "Colección", "Handle faltante"]
    ws_faltantes.append(headers_faltantes)
    for col, _ in enumerate(headers_faltantes, 1):
        estilo_subheader(ws_faltantes.cell(2, col))
    ws_faltantes.freeze_panes = "A3"

    fila_f = 0
    for i, coleccion in enumerate(reporte, 1):
        for handle in coleccion.get("items_faltantes", []):
            fila_f += 1
            par = fila_f % 2 == 0
            ws_faltantes.append([i, coleccion["nombre_coleccion"], handle])
            estilo_celda(ws_faltantes.cell(ws_faltantes.max_row, 1), alineacion="center", fila_par=par)
            estilo_celda(ws_faltantes.cell(ws_faltantes.max_row, 2), fila_par=par)
            estilo_celda(ws_faltantes.cell(ws_faltantes.max_row, 3), fila_par=par)

    if fila_f == 0:
        ws_faltantes.append(["", "No se encontraron items faltantes", ""])
        ws_faltantes.cell(ws_faltantes.max_row, 2).font = Font(italic=True, size=10)
        ws_faltantes.cell(ws_faltantes.max_row, 2).alignment = Alignment(horizontal="center")

    ws_faltantes.column_dimensions["A"].width = 6
    ws_faltantes.column_dimensions["B"].width = 50
    ws_faltantes.column_dimensions["C"].width = 40

    # ── Hoja 4: Huérfanos ─────────────────────────────────────────
    ws_huerfanos = wb.create_sheet("Huérfanos")

    ws_huerfanos.merge_cells("A1:B1")
    enc_huerfanos = ws_huerfanos["A1"]
    enc_huerfanos.value = "ITEMS EN DISCO NO REFERENCIADOS POR NINGUNA COLECCIÓN"
    enc_huerfanos.font = Font(bold=True, color="FFFFFF", size=13)
    enc_huerfanos.fill = PatternFill("solid", fgColor=COLOR_ALERTA)
    enc_huerfanos.alignment = Alignment(horizontal="center", vertical="center")
    enc_huerfanos.border = borde
    ws_huerfanos.row_dimensions[1].height = 28

    headers_huerfanos = ["#", "Archivo .zip huérfano"]
    ws_huerfanos.append(headers_huerfanos)
    for col, _ in enumerate(headers_huerfanos, 1):
        estilo_subheader(ws_huerfanos.cell(2, col))
    ws_huerfanos.freeze_panes = "A3"

    if huerfanos:
        for k, nombre_zip in enumerate(sorted(huerfanos), 1):
            par = k % 2 == 0
            ws_huerfanos.append([k, nombre_zip])
            estilo_celda(ws_huerfanos.cell(ws_huerfanos.max_row, 1), alineacion="center", fila_par=par)
            estilo_celda(ws_huerfanos.cell(ws_huerfanos.max_row, 2), fila_par=par)
    else:
        ws_huerfanos.append(["", "No se encontraron archivos huérfanos"])
        ws_huerfanos.cell(ws_huerfanos.max_row, 2).font = Font(italic=True, size=10)
        ws_huerfanos.cell(ws_huerfanos.max_row, 2).alignment = Alignment(horizontal="center")

    ws_huerfanos.column_dimensions["A"].width = 6
    ws_huerfanos.column_dimensions["B"].width = 55

    # ── Hoja 5: Compartidos ───────────────────────────────────────
    ws_comp = wb.create_sheet("Compartidos")

    ws_comp.merge_cells("A1:D1")
    enc_comp = ws_comp["A1"]
    enc_comp.value = "ITEMS COMPARTIDOS ENTRE COLECCIONES"
    enc_comp.font = Font(bold=True, color="FFFFFF", size=13)
    enc_comp.fill = PatternFill("solid", fgColor=COLOR_COMPARTIDO)
    enc_comp.alignment = Alignment(horizontal="center", vertical="center")
    enc_comp.border = borde
    ws_comp.row_dimensions[1].height = 28

    headers_comp = ["#", "Handle", "# Colecciones", "Colecciones"]
    ws_comp.append(headers_comp)
    for col, _ in enumerate(headers_comp, 1):
        estilo_subheader(ws_comp.cell(2, col))
    ws_comp.freeze_panes = "A3"

    if items_compartidos:
        for k, (handle, cols) in enumerate(sorted(items_compartidos.items()), 1):
            par = k % 2 == 0
            ws_comp.append([k, handle, len(cols), "\n".join(cols)])
            estilo_celda(ws_comp.cell(ws_comp.max_row, 1), alineacion="center", fila_par=par)
            estilo_celda(ws_comp.cell(ws_comp.max_row, 2), fila_par=par)
            estilo_celda(ws_comp.cell(ws_comp.max_row, 3), alineacion="center", fila_par=par)
            cell_cols = ws_comp.cell(ws_comp.max_row, 4)
            estilo_celda(cell_cols, fila_par=par)
            ws_comp.row_dimensions[ws_comp.max_row].height = 15 * len(cols)
    else:
        ws_comp.append(["", "No se encontraron items compartidos entre colecciones", "", ""])
        ws_comp.cell(ws_comp.max_row, 2).font = Font(italic=True, size=10)
        ws_comp.cell(ws_comp.max_row, 2).alignment = Alignment(horizontal="center")

    ws_comp.column_dimensions["A"].width = 6
    ws_comp.column_dimensions["B"].width = 30
    ws_comp.column_dimensions["C"].width = 16
    ws_comp.column_dimensions["D"].width = 60

    wb.save(ruta_salida)


if __name__ == "__main__":
    if len(sys.argv) != 2:
        print("Uso: python generar_reporte_estructura_tesis.py <ruta_a_los_zip>")
        sys.exit(1)

    ruta_zip = sys.argv[1]
    items_en_disco = indexar_items_en_disco(ruta_zip)
    print(f"ITEM*.zip encontrados en disco: {len(items_en_disco)}")

    colecciones = crear_colecciones(ruta_zip)
    reporte = enlistar_items(colecciones, ruta_zip, items_en_disco)

    todos_los_zips_referenciados = {
        f"ITEM@{h.replace('/', '-')}.zip"
        for c in reporte
        for h in c["items_handles"]
    }
    huerfanos = sorted(items_en_disco - todos_los_zips_referenciados)

    # referencias totales (con repeticiones entre colecciones) vs únicos
    total_referencias = sum(len(c["items_handles"]) for c in reporte)
    total_unicos = len(todos_los_zips_referenciados)
    total_faltantes = sum(len(c.get("items_faltantes", [])) for c in reporte)

    # items compartidos: handles que aparecen en más de una colección
    handle_a_colecciones = defaultdict(list)
    for coleccion in reporte:
        for handle in coleccion["items_handles"]:
            handle_a_colecciones[handle].append(coleccion["nombre_coleccion"])
    items_compartidos = {
        handle: cols
        for handle, cols in handle_a_colecciones.items()
        if len(cols) > 1
    }

    ruta_reporte = "reporte_estructura_tesis.txt"
    with open(ruta_reporte, "w", encoding="utf-8") as f:
        f.write("=" * 60 + "\n")
        f.write("        REPORTE DE ESTRUCTURA DE TESIS\n")
        f.write("=" * 60 + "\n")
        f.write(f"  Total de colecciones          : {len(reporte)}\n")
        f.write(f"  Tesis únicas (handles únicos) : {total_unicos}\n")
        f.write(f"  Referencias totales           : {total_referencias}\n")
        f.write(f"  Items compartidos (2+ cols.)  : {len(items_compartidos)}\n")
        f.write(f"  ITEM*.zip en disco            : {len(items_en_disco)}\n")
        if total_faltantes:
            f.write(f"  Items faltantes               : {total_faltantes}  [!]\n")
        if huerfanos:
            f.write(f"  Huérfanos en disco            : {len(huerfanos)}  [!]\n")
        f.write("=" * 60 + "\n\n")

        f.write("RESUMEN\n")
        f.write("-" * 60 + "\n")
        for i, coleccion in enumerate(reporte, 1):
            n = len(coleccion.get("items", []))
            nf = len(coleccion.get("items_faltantes", []))
            nombre = coleccion["nombre_coleccion"]
            faltantes_str = f"  [{nf} faltante(s)]" if nf else ""
            f.write(f"  [{i:02d}] {nombre:<40} {n:>4} tesis{faltantes_str}\n")
        f.write("\n")

        f.write("=" * 60 + "\n")
        f.write("DETALLE\n")
        f.write("=" * 60 + "\n\n")
        for i, coleccion in enumerate(reporte, 1):
            items = coleccion.get("items", [])
            faltantes = coleccion.get("items_faltantes", [])
            f.write(f"[{i:02d}] {coleccion['nombre_coleccion']} ({len(items)} tesis)\n")
            f.write("-" * 60 + "\n")
            if items:
                for j, item in enumerate(items, 1):
                    f.write(f"    {j:>3}. {item['titulo']} (ID: {item['identificador']})\n")
            else:
                f.write("    (sin tesis)\n")
            if faltantes:
                f.write(f"\n  ITEMS FALTANTES ({len(faltantes)}):\n")
                for handle in faltantes:
                    f.write(f"    [!] {handle}\n")
            f.write("\n")

        f.write("=" * 60 + "\n\n")
        f.write(f"ITEMS COMPARTIDOS ENTRE COLECCIONES ({len(items_compartidos)})\n")
        f.write("=" * 60 + "\n\n")
        if items_compartidos:
            for k, (handle, cols) in enumerate(sorted(items_compartidos.items()), 1):
                f.write(f"  [{k:04d}] {handle}  ({len(cols)} colecciones)\n")
                for col in cols:
                    f.write(f"          - {col}\n")
                f.write("\n")
        else:
            f.write("  No se encontraron items compartidos entre colecciones.\n\n")
        f.write("=" * 60 + "\n")
    print(f"Reporte generado en: {ruta_reporte}")

    ruta_xlsx = "reporte_estructura_tesis.xlsx"
    generar_xlsx(reporte, ruta_xlsx, total_en_disco=len(items_en_disco), huerfanos=huerfanos, total_referencias=total_referencias, total_unicos=total_unicos, items_compartidos=items_compartidos)
    print(f"Reporte Excel generado en: {ruta_xlsx}")

    if total_faltantes:
        print(f"ADVERTENCIA: {total_faltantes} item(s) referenciados no tienen archivo .zip. Ver hoja 'Faltantes' en el Excel.")
    if huerfanos:
        print(f"ADVERTENCIA: {len(huerfanos)} archivo(s) .zip en disco no están referenciados por ninguna colección. Ver hoja 'Huérfanos' en el Excel.")
    if items_compartidos:
        print(f"INFO: {len(items_compartidos)} item(s) pertenecen a más de una colección. Ver hoja 'Compartidos' en el Excel.")

    ruta_json = "auditoria_handles_compartidos.json"
    hallazgos = {
        "fecha": str(date.today()),
        "ruta_analizada": ruta_zip,
        "resumen": {
            "total_colecciones": len(reporte),
            "tesis_unicas": total_unicos,
            "referencias_totales": total_referencias,
            "items_compartidos": len(items_compartidos),
            "referencias_extra_por_comparticion": total_referencias - total_unicos,
            "items_faltantes": total_faltantes,
            "zips_en_disco": len(items_en_disco),
            "huerfanos": len(huerfanos),
        },
        "items_compartidos": [
            {
                "handle": handle,
                "zip_esperado": f"ITEM@{handle.replace('/', '-')}.zip",
                "num_colecciones": len(cols),
                "colecciones": cols,
            }
            for handle, cols in sorted(items_compartidos.items())
        ],
    }
    with open(ruta_json, "w", encoding="utf-8") as f:
        json.dump(hallazgos, f, ensure_ascii=False, indent=2)
    print(f"Auditoría JSON generada en: {ruta_json}")
