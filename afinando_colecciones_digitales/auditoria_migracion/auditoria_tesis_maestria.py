"""
hay una subcoleccion faltante
"""

from pymongo.mongo_client import MongoClient
from pymongo.server_api import ServerApi
from pathlib import Path
from rich import print
from bson.objectid import ObjectId

uri = "mongodb+srv://curcomil:acab1312@data.ewee0ue.mongodb.net/?appName=Data"

client = MongoClient(uri, server_api=ServerApi("1"))
db = client["OAI"]
estructura = db["estructura_tesis"]
items = db["items_tesis"]


def get_items() -> list:
    items_ = list(items.find({"coleccion": "Tesis Maestría"}))
    print(f"[blue]Total items found: {len(items_)}[/blue]")
    return items_


def get_subcolecciones(items_list) -> list:
    sub_in_items = set()
    for item in items_list:
        if item.get("status") == "restringido":
            continue
        subcoleccion = item.get("subcoleccion", "")
        sub_in_items.add(subcoleccion)
    print(f"[blue]Subcolecciones in items: {len(sub_in_items)}")
    return sub_in_items


def main():
    items_from_db = get_items()
    get_subcolecciones(items_from_db)


if __name__ == "__main__":
    main()
