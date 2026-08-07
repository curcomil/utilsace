"""
Se hizo una depuración en amc en donde se eliminaron registros, quiero saber cuantos
se eliminaron de cada subcolección
"""

import json

from rich import print

RESPALDO_JSON = "OAI_items_30-06-26.json"

IDS = [
    "17709342880063253",
    "17709342880678516",
    "17709343258473260",
    "17709343534117305",
    "17709343537302456",
    "17709343557154544",
    "17709343562702893",
    "17709343687399474",
    "17709343698047046",
    "17709343701316958",
    "17709343749988202",
    "17709343836833908",
    "17709343870199926",
    "17709343874013918",
    "17709343874619106",
    "17709343875226329",
    "17709343875846150",
    "17709343988737930",
    "17709343997953659",
    "17709344029037860",
    "17709344114852377",
    "17709344123261787",
    "17709344157966740",
    "17709344159983728",
    "17709344570548442",
    "17709344742668033",
    "17709344747038818",
    "17709344749574704",
    "17709344750237498",
    "17709344750831326",
    "17709344752098746",
    "17709345111576702",
    "17709345112197205",
    "17709345112935823",
    "17709345113521161",
    "17709345114164924",
    "17709345496537007",
    "17709345523986936",
    "17709345529258026",
    "17709345616745091",
    "17709345937465276",
]


def cargar_respaldo(filename: str = RESPALDO_JSON) -> dict[str, dict]:
    with open(filename, encoding="utf-8") as f:
        data = json.load(f)
    return {item["internal_id"]: item for item in data}


def call(list_ids: list[str]):
    por_internal_id = cargar_respaldo()
    items_deleted = []
    for id in list_ids:
        item = por_internal_id.get(id)
        if item is None:
            print(f"[red]No se encontró el item con internal_id: {id}[/red]")
            continue
        items_deleted.append(item)
    return items_deleted


def agrupar_por_subcoleccion(items_deleted: list[dict]) -> dict[str, int]:
    subcolecciones_count = {}
    for item in items_deleted:
        subcoleccion = item.get("subcoleccion", "Sin subcolección")
        if subcoleccion not in subcolecciones_count:
            subcolecciones_count[subcoleccion] = 0
        subcolecciones_count[subcoleccion] += 1
    return subcolecciones_count


def create_report_txt(
    subcolecciones_count: dict[str, int], filename: str = "reporte_eliminados.txt"
):
    with open(filename, "w", encoding="utf-8") as f:
        f.write("Reporte de registros eliminados por subcolección\n")
        f.write("=" * 50 + "\n")
        for subcoleccion, count in subcolecciones_count.items():
            f.write(f"{subcoleccion}: {count} registros eliminados\n")
    print(f"[green]Reporte generado en {filename}[/green]")


if __name__ == "__main__":
    items_deleted = call(IDS)
    subcolecciones_count = agrupar_por_subcoleccion(items_deleted)
    create_report_txt(subcolecciones_count)
