"""
estoy escribiendo este id para asignar un id único a cada colección
"""

import time
import random
from pymongo.mongo_client import MongoClient
from pymongo.server_api import ServerApi
from rich import print

uri = "mongodb+srv://curcomil:acab1312@data.ewee0ue.mongodb.net/?appName=Data"

client = MongoClient(uri, server_api=ServerApi("1"))
db = client["OAI"]
collection = db["estructura_tesis"]


def generar_internal_id() -> str:
    time.sleep(0.11)
    return f"{random.randint(100000, 999999)}{int(time.time()*1000)}"


def get_items():
    items = list(collection.find({}))
    new_items = []
    for item in items:
        print(f"[blue]Processing item: {item['_id']}[/blue]")
        id = generar_internal_id()
        item["coleccion"]["internal_id"] = id
        new_item = {
            "type": "coleccion",
            "mongo_id": item["_id"],
            "internal_id": item["coleccion"]["internal_id"],
        }
        new_items.append(new_item)
        for indexsubcol, subcol in enumerate(item.get("subcolecciones", [])):
            subcol["internal_id"] = generar_internal_id()
            new_subcol = {
                "type": "subcoleccion",
                "mongo_id": item["_id"],
                "subcoleccion_index": indexsubcol,
                "internal_id": subcol["internal_id"],
            }
            new_items.append(new_subcol)
    print(f"[green]Total items processed: {len(new_items)}[/green]")
    return new_items


def update_items(new_items):
    for item in new_items:
        print(f"[blue]Updating item: {item}[/blue]")
        try:
            if item["type"] == "coleccion":
                result = collection.update_one(
                    {"_id": item["mongo_id"]},
                    {"$set": {"coleccion.internal_id": item["internal_id"]}},
                )
            else:
                result = collection.update_one(
                    {"_id": item["mongo_id"]},
                    {
                        "$set": {
                            f"subcolecciones.{item['subcoleccion_index']}.internal_id": item[
                                "internal_id"
                            ]
                        }
                    },
                )
            if result.matched_count == 0:
                print(f"[yellow]No matched: {item}[/yellow]")
        except Exception as e:
            print(f"[red]Error al actualizar {item}: {e}[/red]")


if __name__ == "__main__":
    new_items = get_items()
    update_items(new_items)
    print(f"[green]Items updated: {len(new_items)}[/green]")
