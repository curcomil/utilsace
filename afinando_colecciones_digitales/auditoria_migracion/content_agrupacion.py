"""
Tengo que ver que tipo de content existe en cada elemento para poder mapear un index correcto
"""

from pymongo.mongo_client import MongoClient
from pymongo.server_api import ServerApi
from rich import print

uri = "mongodb+srv://curcomil:acab1312@data.ewee0ue.mongodb.net/?appName=Data"

client = MongoClient(uri, server_api=ServerApi("1"))
db = client["OAI"]
collection = db["items_tesis"]


def get_all_items():
    items = collection.find({})
    return list(items)


def main():
    items = get_all_items()
    contenido_dict = {}
    for item in items:
        if item.get("status") == "restringido":
            continue
        print(f"[blue]Procesando item {item.get('internal_id')}[/blue]")
        content = item.get("content", [])
        if content:
            for file in content:
                if file.get("file_name", "").startswith("etd"):
                    break
                else:
                    name = file.get("file_name", "<file_name_not_found>")
                    if name in contenido_dict:
                        contenido_dict[name] += 1
                    else:
                        contenido_dict[name] = 1
    return contenido_dict


def create_report(contenido_dict):
    with open("content_report.txt", "w") as f:
        for name, count in contenido_dict.items():
            f.write(f"{name}: {count}\n")


if __name__ == "__main__":
    contenido_dict = main()
    create_report(contenido_dict)
    print("[green]Reporte generado en content_report.txt[/green]")
