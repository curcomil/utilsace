"""
A la coleccion Telegramas de Porfirio le faltan 30 subcolecciones, recuperar estrcutura y comparar con zips
"""

from difflib import get_close_matches
from pymongo.mongo_client import MongoClient
from pymongo.server_api import ServerApi
from pathlib import Path
from rich import print
from bson.objectid import ObjectId

uri = "mongodb+srv://curcomil:acab1312@data.ewee0ue.mongodb.net/?appName=Data"

client = MongoClient(uri, server_api=ServerApi("1"))
db = client["OAI"]
estructura = db["estructura"]
items = db["items"]


def get_estructura_subcolecciones():
    estructura_db = estructura.find_one({"_id": ObjectId("698f96736e63b5b8011bcfcd")})
    subcolecciones = estructura_db.get("subcolecciones", [])
    sub = []
    for subcol in subcolecciones:
        sub.append(subcol.get("name_subcollection", ""))

    return sub


def get_subcolecciones_items():
    items_ = list(items.find({"coleccion": "Archivo Porfirio Díaz Telegramas 1910"}))
    print(f"[blue]Total items found: {len(items_)}[/blue]")
    subcolecciones_items = set()
    for item in items_:
        subcoleccion = item.get("subcoleccion", "")
        if subcoleccion:
            subcolecciones_items.add(subcoleccion)
    return subcolecciones_items


def not_in_estructura(subcolecciones_items, subcolecciones_estructura):
    not_in_estructura = []
    for sub in subcolecciones_items:
        if sub not in subcolecciones_estructura:
            not_in_estructura.append(sub)
    return not_in_estructura


def not_in_items(subcolecciones_items, subcolecciones_estructura):
    not_in_items = []
    for sub in subcolecciones_estructura:
        if sub not in subcolecciones_items:
            not_in_items.append(sub)
    return not_in_items


def find_similares(not_in_items_list, subcolecciones_items):
    similares = {}
    for sub in not_in_items_list:
        matches = get_close_matches(sub, subcolecciones_items, n=3, cutoff=0.6)
        if matches:
            similares[sub] = matches
    return similares


def delete_from_estructura(
    subcoleccion_name: list,
    similares: dict = None,
    log_path: str = "eliminados_estructura_log.txt",
):
    similares = similares or {}
    eliminados = []
    for sub in subcoleccion_name:
        try:
            result = estructura.update_one(
                {"_id": ObjectId("698f96736e63b5b8011bcfcd")},
                {"$pull": {"subcolecciones": {"name_subcollection": sub}}},
            )
            if result.modified_count > 0:
                print(f"[green]Subcolección '{sub}' eliminada de la estructura[/green]")
                eliminados.append(sub)
            else:
                print(
                    f"[yellow]Subcolección '{sub}' no encontrada en la estructura[/yellow]"
                )
        except Exception as e:
            print(f"[red]Error al eliminar la subcolección '{sub}': {e}[/red]")

    with open(log_path, "w", encoding="utf-8") as f:
        f.write(f"Subcolecciones eliminadas de la estructura: {len(eliminados)}\n\n")
        for sub in eliminados:
            matches = similares.get(sub, [])
            f.write(f"{sub} -> {matches}\n")

    print(f"[blue]Log de eliminación guardado en {log_path}[/blue]")
    return eliminados


def main():
    subcolecciones_estructura = get_estructura_subcolecciones()
    subcolecciones_items = get_subcolecciones_items()
    print(
        f"[green]Subcolecciones en estructura: {len(subcolecciones_estructura)}[/green]"
    )
    print(f"[green]Subcolecciones en items: {len(subcolecciones_items)}[/green]")
    not_in_estructura_list = not_in_estructura(
        subcolecciones_items, subcolecciones_estructura
    )
    print(
        f"[green]Subcolecciones en items pero no en estructura: {len(not_in_estructura_list)}[/green]"
    )
    for sub in not_in_estructura_list:
        print(f"[yellow]{sub}[/yellow]")

    not_in_items_list = not_in_items(subcolecciones_items, subcolecciones_estructura)
    print(
        f"[green]Subcolecciones en estructura pero no en items: {len(not_in_items_list)}[/green]"
    )
    for sub in not_in_items_list:
        print(f"[red]{sub}[/red]")

    similares = find_similares(not_in_items_list, subcolecciones_items)
    print(
        f"[green]Posibles renombres no propagados a estructura: {len(similares)}[/green]"
    )
    for sub, matches in similares.items():
        print(f"[red]{sub}[/red] -> [cyan]{matches}[/cyan]")

    delete_from_estructura(not_in_items_list, similares)


if __name__ == "__main__":
    main()
