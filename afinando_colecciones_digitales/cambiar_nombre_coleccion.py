"""Estoy haciendo este script porque se me solicitó el cambio de Sala de Archivo a Sala de Archivos"""

from pymongo.mongo_client import MongoClient
from pymongo.server_api import ServerApi
from rich import print

URI = "mongodb+srv://curcomil:acab1312@data.ewee0ue.mongodb.net/?appName=Data"
client = MongoClient(URI, server_api=ServerApi("1"))

items_oai = client["OAI"]["items"]


def get_items_and_update() -> list[dict]:
    try:
        items = list(
            items_oai.find({"coleccion": "Sala de Archivo y Colecciones Especiales"})
        )
        print(f"Items encontrados: {len(items)}")
        for item in items:
            item_id = item["_id"]
            new_coleccion = "Sala de Archivos y Colecciones Especiales"
            items_oai.update_one(
                {"_id": item_id}, {"$set": {"coleccion": new_coleccion}}
            )
    except Exception as e:
        print(f"❌ Error al traer items: {e}")
        return []


def main():
    print("Iniciando proceso de actualización de colección...")
    get_items_and_update()
    print("Proceso completado.")


if __name__ == "__main__":
    main()
