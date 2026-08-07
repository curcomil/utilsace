"""
Sebastian me pidio estadisticas de los archivos de migracion, estoy creando
este script para generarlas
"""

import re
from pathlib import Path

from pymongo.mongo_client import MongoClient
from pymongo.server_api import ServerApi
from rich import print
import openpyxl
from openpyxl.styles import Alignment, Border, Font, PatternFill, Side

URI = "mongodb+srv://curcomil:acab1312@data.ewee0ue.mongodb.net/?appName=Data"

client = MongoClient(URI, server_api=ServerApi("1"))
db = client["OAI"]
estructura = db["estructura"]
items = db["items"]
estructura_tesis = db["estructura_tesis"]
items_tesis = db["items_tesis"]

TITLE_FONT = Font(bold=True, size=14)
SECTION_FONT = Font(bold=True, size=11, color="FFFFFF")
SECTION_FILL = PatternFill(start_color="4472C4", end_color="4472C4", fill_type="solid")
HEADER_FONT = Font(bold=True)
HEADER_FILL = PatternFill(start_color="D9E1F2", end_color="D9E1F2", fill_type="solid")
THIN_SIDE = Side(style="thin", color="B7B7B7")
THIN_BORDER = Border(left=THIN_SIDE, right=THIN_SIDE, top=THIN_SIDE, bottom=THIN_SIDE)
INVALID_SHEET_CHARS = "[]:*?/\\"
SINGLE_OBJECT_COLLECTIONS = {
    "Archivo Porfirio Díaz Telegramas 1910",
    "Periódicos Universitarios",
}
REPORT_FILES = {
    "Tesis Doctorado": "tesis_doctorado_informe.txt",
    "Tesis Maestría": "tesis_maestria_informe.txt",
    "Tesis Licenciatura": "tesis_licenciatura_informe.txt",
}
MISSING_FILES_RE = re.compile(
    r"internal_id:\s*(\S+)\s*\n\s*Archivos faltantes \((\d+)\):"
)
CRITICAL_ERROR_RE = re.compile(r"\[\d+\]\s*ZIP\s*:\s*\S+\s*\n\s*internal_id\s*:\s*(\S+)")
_missing_files_cache: dict[str, dict[str, int]] = {}
_critical_errors_cache: dict[str, set[str]] = {}


def _read_report(collection_name: str) -> str | None:
    filename = REPORT_FILES.get(collection_name)
    if not filename:
        return None
    report_path = Path(__file__).resolve().parent / filename
    if not report_path.exists():
        print(
            f"[yellow]No se encontro el informe '{filename}' para '{collection_name}'.[/yellow]"
        )
        return None
    return report_path.read_text(encoding="utf-8")


def load_missing_files_report(collection_name: str) -> dict[str, int]:
    """Mapa internal_id -> cantidad de archivos faltantes, segun el informe .txt de la coleccion."""
    if collection_name in _missing_files_cache:
        return _missing_files_cache[collection_name]

    missing_by_id: dict[str, int] = {}
    text = _read_report(collection_name)
    if text:
        for internal_id, missing_count in MISSING_FILES_RE.findall(text):
            missing_by_id[internal_id] = int(missing_count)

    _missing_files_cache[collection_name] = missing_by_id
    return missing_by_id


def load_critical_errors_report(collection_name: str) -> set[str]:
    """Set de internal_id cuyo ZIP fue omitido por completo (ERRORES CRITICOS DE ITEM)."""
    if collection_name in _critical_errors_cache:
        return _critical_errors_cache[collection_name]

    critical_ids: set[str] = set()
    text = _read_report(collection_name)
    if text:
        critical_ids.update(CRITICAL_ERROR_RE.findall(text))

    _critical_errors_cache[collection_name] = critical_ids
    return critical_ids


def get_items_per_collection(
    collection_id: str, estructura_col, items_col
) -> tuple[list[dict], dict]:
    collection_name = estructura_col.find_one({"coleccion.internal_id": collection_id})
    if not collection_name:
        print(f"[red]Collection with internal_id {collection_id} not found.[/red]")
        return [], {}
    name = collection_name.get("coleccion", {}).get(
        "name_collection", "Unknown Collection"
    )
    items_ = list(items_col.find({"coleccion": name}))
    if not items_:
        print(f"[yellow]No items found in collection '{name}'.[/yellow]")
        return [], collection_name

    print(f"[blue]Total items found in collection '{name}': {len(items_)}[/blue]")
    return items_, collection_name


def collect_collections(estructura_col, items_col) -> list[dict]:
    total_collections = list(estructura_col.find({}))
    collections__ = []
    for collection in total_collections:
        internal_id = collection.get("coleccion", {}).get("internal_id", "")
        if not internal_id:
            print(f"[red]Collection with missing internal_id: {collection}[/red]")
            continue
        items_, collection_name = get_items_per_collection(
            internal_id, estructura_col, items_col
        )
        if not collection_name:
            continue
        collections__.append({"collection data": collection_name, "items": items_})
    return collections__


def find_subID(subcollection_name: str, estructura_collection: dict) -> str:
    subcollections = estructura_collection.get("subcolecciones", [])
    for sub in subcollections:
        if sub.get("name_subcollection") == subcollection_name:
            return sub.get("internal_id", "")
    return ""


def sanitize_sheet_title(title: str, used_titles: set[str]) -> str:
    for ch in INVALID_SHEET_CHARS:
        title = title.replace(ch, "-")
    title = title.strip() or "Coleccion"
    title = title[:31]

    base, counter = title, 1
    while title in used_titles:
        suffix = f" ({counter})"
        title = base[: 31 - len(suffix)] + suffix
        counter += 1
    used_titles.add(title)
    return title


def style_row(
    ws, row_idx: int, ncols: int, font: Font, fill: PatternFill, center: bool = False
):
    for col in range(1, ncols + 1):
        cell = ws.cell(row=row_idx, column=col)
        cell.font = font
        cell.fill = fill
        cell.border = THIN_BORDER
        if center:
            cell.alignment = Alignment(horizontal="center")


def write_section_title(ws, text: str):
    ws.append([text])
    cell = ws.cell(row=ws.max_row, column=1)
    cell.font = SECTION_FONT
    cell.fill = SECTION_FILL


def write_table(ws, headers: list[str], rows: list[list]):
    header_row = ws.max_row + 1
    ws.append(headers)
    style_row(ws, header_row, len(headers), HEADER_FONT, HEADER_FILL, center=True)
    for row in rows:
        ws.append(row)
        for col in range(1, len(headers) + 1):
            ws.cell(row=ws.max_row, column=col).border = THIN_BORDER


def autofit_columns(ws, min_width: int = 10, max_width: int = 60):
    widths: dict[str, int] = {}
    for row in ws.iter_rows():
        for cell in row:
            if cell.value is None:
                continue
            widths[cell.column_letter] = max(
                widths.get(cell.column_letter, min_width), len(str(cell.value)) + 2
            )
    for col, width in widths.items():
        ws.column_dimensions[col].width = min(width, max_width)


def create_excel(data: list[dict]):
    wb = openpyxl.Workbook()
    default_sheet = wb.active
    used_titles: set[str] = set()
    first_sheet = True

    for collection in data:
        collection_estruct = collection.get("collection data", {})
        items_ = collection.get("items", [])
        coleccion_info = collection_estruct.get("coleccion", {})

        raw_title = (
            coleccion_info.get("setspec_collection")
            or coleccion_info.get("name_collection")
            or "Coleccion"
        )
        sheet_title = sanitize_sheet_title(raw_title, used_titles)

        if first_sheet:
            ws = default_sheet
            ws.title = sheet_title
            first_sheet = False
        else:
            ws = wb.create_sheet(title=sheet_title)

        ws.append([coleccion_info.get("name_collection", "Coleccion sin nombre")])
        ws.cell(row=1, column=1).font = TITLE_FONT
        ws.append([])

        collection_name = coleccion_info.get("name_collection")
        missing_lookup = (
            load_missing_files_report(collection_name)
            if collection_name in REPORT_FILES
            else None
        )
        critical_ids = (
            load_critical_errors_report(collection_name)
            if collection_name in REPORT_FILES
            else set()
        )
        included_items = [
            item
            for item in items_
            if item.get("status") != "restringido"
            and str(item.get("internal_id", "")) not in critical_ids
        ]

        write_section_title(ws, "Coleccion")
        write_table(
            ws,
            ["Nombre", "Identificador", "Subcolecciones", "Registros"],
            [
                [
                    coleccion_info.get("name_collection", ""),
                    coleccion_info.get("internal_id", ""),
                    len(collection_estruct.get("subcolecciones", [])),
                    len(included_items),
                ]
            ],
        )
        ws.append([])

        write_section_title(ws, "Subcolecciones")
        sub_rows = []
        for sub in collection_estruct.get("subcolecciones", []):
            sub_id = sub.get("internal_id", "")
            sub_name = sub.get("name_subcollection", "")
            sub_items_count = sum(
                1 for item in included_items if item.get("subcoleccion") == sub_name
            )
            sub_rows.append([sub_name, sub_id, sub_items_count])
        write_table(ws, ["Nombre", "Identificador", "Registros"], sub_rows)
        ws.append([])

        write_section_title(ws, "Items")
        item_rows = []
        for item in included_items:
            item_id = str(item.get("internal_id", ""))
            content = item.get("content", [])
            if collection_name in SINGLE_OBJECT_COLLECTIONS:
                total_objects = 1
            elif missing_lookup is not None:
                missing = missing_lookup.get(item_id, 0)
                total_objects = max(len(content) - missing, 0)
            else:
                total_objects = (
                    sum(len(c.get("pages", [])) for c in content) if content else 1
                )
            item_rows.append(
                [
                    item.get("metadata", {}).get("titulo", ""),
                    item.get("subcoleccion", ""),
                    find_subID(item.get("subcoleccion", ""), collection_estruct),
                    1,
                    total_objects,
                ]
            )
        write_table(
            ws,
            [
                "Titulo",
                "Subcoleccion",
                "Identificador Subcoleccion",
                "Representaciones",
                "Objetos",
            ],
            item_rows,
        )

        ws.freeze_panes = "A3"
        autofit_columns(ws)

    wb.save("estadisticas_migracion.xlsx")
    print("[green]Archivo generado![/green]")


def main():
    collections_generales = collect_collections(estructura, items)
    collections_tesis = collect_collections(estructura_tesis, items_tesis)
    create_excel(collections_generales + collections_tesis)


if __name__ == "__main__":
    main()
