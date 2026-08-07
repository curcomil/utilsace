"""
En este script voy a comparar los registros migrados dados por un excel
que se creo previamente con un script vs el xml que entrega alma con los registros
por colección

"""

import sys
import xml.etree.ElementTree as ET
from pathlib import Path

import openpyxl
from rich import print

EAD_NS = "urn:isbn:1-931666-22-9"
NS = {"e": EAD_NS}


def read_section(ws, section_title: str) -> list[dict]:
    """Lee una seccion (titulo + encabezados + filas) escrita por estadisticas_migracion.py."""
    rows = list(ws.iter_rows(values_only=True))
    start = None
    for idx, row in enumerate(rows):
        if row and row[0] == section_title:
            start = idx
            break
    if start is None or start + 1 >= len(rows):
        return []

    headers = [h for h in rows[start + 1] if h is not None]
    data = []
    for row in rows[start + 2 :]:
        if not row or all(value is None for value in row):
            break
        data.append(dict(zip(headers, row)))
    return data


def find_sheet_for_collection(wb, collection_name: str):
    for ws in wb.worksheets:
        coleccion = read_section(ws, "Coleccion")
        if coleccion and coleccion[0].get("Nombre") == collection_name:
            return ws
    return None


def parse_xml_collections(xml_path: str) -> tuple[str, dict[str, list[str]]]:
    """Devuelve (titulo_coleccion_padre, {nombre_subcoleccion: [titulos_de_items]})."""
    tree = ET.parse(xml_path)
    root = tree.getroot()

    archdesc = root.find("e:archdesc", NS)
    parent_title_el = archdesc.find("e:did/e:unittitle", NS)
    parent_title = parent_title_el.text if parent_title_el is not None else ""

    subcollections: dict[str, list[str]] = {}
    dsc = archdesc.find("e:dsc", NS)
    for c in dsc.findall("e:c", NS):
        if c.get("level") != "collection":
            continue
        title_el = c.find("e:did/e:unittitle", NS)
        name = title_el.text if title_el is not None else ""
        items = []
        for item_c in c.findall("e:c", NS):
            if item_c.get("level") != "item":
                continue
            item_title_el = item_c.find("e:did/e:unittitle", NS)
            items.append(item_title_el.text if item_title_el is not None else "")
        subcollections[name] = items

    return parent_title, subcollections


def compare(excel_file: str, xml_file: str) -> list[str]:
    parent_title, xml_subcollections = parse_xml_collections(xml_file)

    report = [f"Coleccion (XML): {parent_title}", "=" * 70, ""]

    wb = openpyxl.load_workbook(excel_file, data_only=True)
    ws = find_sheet_for_collection(wb, parent_title)
    if ws is None:
        print(f"[red]No se encontro una hoja en el excel para '{parent_title}'.[/red]")
        report.append(f"No se encontro una hoja en el excel para '{parent_title}'.")
        return report

    excel_subcollections = read_section(ws, "Subcolecciones")
    excel_items = read_section(ws, "Items")

    ok_count = 0
    mismatch_count = 0

    for sub in excel_subcollections:
        nombre = sub.get("Nombre")
        registros = sub.get("Registros")

        if nombre not in xml_subcollections:
            mismatch_count += 1
            print(f"[red]No encontrada en XML: {nombre}[/red]")
            report.append(f"[NO ENCONTRADA EN XML] {nombre} (excel Registros={registros})")
            report.append("")
            continue

        xml_items = xml_subcollections[nombre]
        counts_match = int(registros or 0) == len(xml_items)

        excel_titles = {
            row.get("Titulo")
            for row in excel_items
            if row.get("Subcoleccion") == nombre
        }
        xml_titles = set(xml_items)
        faltantes = sorted(t for t in (excel_titles - xml_titles) if t)

        if counts_match and not faltantes:
            ok_count += 1
            continue

        mismatch_count += 1
        print(f"[yellow]Desajuste en '{nombre}': excel={registros}, xml={len(xml_items)}[/yellow]")
        if counts_match:
            report.append(f"[DESAJUSTE] {nombre}: registros coinciden ({registros}) pero hay titulos distintos")
        else:
            report.append(
                f"[DESAJUSTE] {nombre}: excel Registros={registros}, xml items={len(xml_items)}"
            )

        if faltantes:
            report.append("  Archivos faltantes en Alma:")
            for titulo in faltantes:
                report.append(f"    - {titulo}")
        else:
            report.append("  No se identificaron titulos especificos (revisar duplicados).")
        report.append("")

    report.append("=" * 70)
    report.append(f"Subcolecciones correctas: {ok_count} / {len(excel_subcollections)}")
    report.append(f"Subcolecciones con diferencias: {mismatch_count}")

    print(f"[green]Correctas: {ok_count} / {len(excel_subcollections)}[/green]")
    if mismatch_count:
        print(f"[red]Con diferencias: {mismatch_count}[/red]")

    return report


def main():
    if len(sys.argv) != 3:
        print("[red]Uso: python comparativo_excel_y_xml.py <excel> <xml>[/red]")
        sys.exit(1)

    excel_file = sys.argv[1]
    xml_file = sys.argv[2]

    report = compare(excel_file, xml_file)

    output_path = Path("comparativo_excel_y_xml.txt")
    output_path.write_text("\n".join(report), encoding="utf-8")
    print(f"[green]Reporte generado en: {output_path}[/green]")


if __name__ == "__main__":
    main()
