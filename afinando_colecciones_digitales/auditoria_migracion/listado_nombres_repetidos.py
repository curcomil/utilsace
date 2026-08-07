"""
Este script lo estoy haciendo porque necesito detectar si hay nombres repetidos
que Majo y Mari los van a cambiar
"""

from pymongo.mongo_client import MongoClient
from pymongo.server_api import ServerApi
import openpyxl
from openpyxl.styles import Font, PatternFill, Alignment, Border, Side
from openpyxl.utils import get_column_letter

uri = "mongodb+srv://curcomil:acab1312@data.ewee0ue.mongodb.net/?appName=Data"

client = MongoClient(uri, server_api=ServerApi("1"))
db = client["OAI"]
collection = db["items"]


def get_items():
    return list(collection.find({"coleccion": "Archivo Miguel Covarrubias"}))


def organizar_repetidos(items: list):
    primera_vez = {}
    ya_en_repetidos = set()
    repetidos = []

    for item in items:
        titulo = item.get("metadata", {}).get("titulo", "").lower()

        if titulo not in primera_vez:
            primera_vez[titulo] = item
        else:
            if titulo not in ya_en_repetidos:
                repetidos.append(primera_vez[titulo])
                ya_en_repetidos.add(titulo)
            repetidos.append(item)

    unicos = [
        item for titulo, item in primera_vez.items() if titulo not in ya_en_repetidos
    ]

    return repetidos, unicos


def con_titulo_corchete(items: list):
    return [
        item
        for item in items
        if item.get("metadata", {}).get("titulo", "").startswith("[")
    ]


def con_medidas_vacias(items: list):
    return [
        item
        for item in items
        if item.get("metadata", {}).get("medidas", None) == ""
    ]


def _aplicar_estilo_hoja(ws, headers: list, filas: list):
    HEADER_FILL = PatternFill("solid", fgColor="1F4E79")
    HEADER_FONT = Font(bold=True, color="FFFFFF", size=11)
    ALT_FILL = PatternFill("solid", fgColor="D6E4F0")
    BORDER = Border(
        left=Side(style="thin"),
        right=Side(style="thin"),
        top=Side(style="thin"),
        bottom=Side(style="thin"),
    )

    ws.append(headers)
    for cell in ws[1]:
        cell.fill = HEADER_FILL
        cell.font = HEADER_FONT
        cell.alignment = Alignment(horizontal="center", vertical="center")
        cell.border = BORDER

    for row_idx, fila in enumerate(filas, start=2):
        ws.append(fila)
        for cell in ws[row_idx]:
            if row_idx % 2 == 0:
                cell.fill = ALT_FILL
            cell.border = BORDER
            cell.alignment = Alignment(horizontal="left", vertical="center", wrap_text=True)

    # Ancho de columnas basado en el contenido (máximo 60)
    col_widths = [len(h) for h in headers]
    for fila in filas:
        for col_idx, valor in enumerate(fila):
            col_widths[col_idx] = max(col_widths[col_idx], min(len(str(valor or "")), 60))
    for col_idx, ancho in enumerate(col_widths, start=1):
        ws.column_dimensions[get_column_letter(col_idx)].width = ancho + 4

    ws.freeze_panes = "A2"


def _fila_base(item):
    return [
        item.get("metadata", {}).get("titulo", ""),
        "",
        item.get("subcoleccion", ""),
        item.get("item_url", ""),
        item.get("internal_id", ""),
    ]


def crear_xlsx(
    repetidos: list,
    corchetes: list,
    medidas_vacias: list,
    nombre_archivo: str = "titulos_repetidos.xlsx",
):
    wb = openpyxl.Workbook()

    ws1 = wb.active
    ws1.title = "Títulos repetidos"
    _aplicar_estilo_hoja(
        ws1,
        headers=["titulo", "nuevo_titulo", "subcoleccion", "url", "id"],
        filas=[_fila_base(item) for item in repetidos],
    )

    ws2 = wb.create_sheet("Título con corchete")
    _aplicar_estilo_hoja(
        ws2,
        headers=["titulo", "nuevo_titulo", "subcoleccion", "url", "id"],
        filas=[_fila_base(item) for item in corchetes],
    )

    ws3 = wb.create_sheet("Medidas vacías")
    _aplicar_estilo_hoja(
        ws3,
        headers=["titulo", "nuevas_medidas", "subcoleccion", "url", "id"],
        filas=[_fila_base(item) for item in medidas_vacias],
    )

    wb.save(nombre_archivo)
    return nombre_archivo


if __name__ == "__main__":
    print("Obteniendo items de la colección...")
    items = get_items()
    print(f"Total de items en la colección: {len(items)}")

    repetidos, unicos = organizar_repetidos(items)
    corchetes = con_titulo_corchete(items)
    medidas_vacias = con_medidas_vacias(items)

    print(f"\nTítulos únicos (sin repetición):  {len(unicos)}")
    print(f"Items con título repetido:         {len(repetidos)}")
    print(f"Items con título entre corchetes:  {len(corchetes)}")
    print(f"Items con medidas vacías:          {len(medidas_vacias)}")

    if any([repetidos, corchetes, medidas_vacias]):
        archivo = crear_xlsx(repetidos, corchetes, medidas_vacias)
        print(f"\nArchivo generado: {archivo}")
    else:
        print("\nNo se encontraron registros a revisar.")
