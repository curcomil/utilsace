"""
Estoy haciendo este script porque tengo que cambiar el formato de fecha de los items en la colección Porfirio Diaz
"""

from pymongo.mongo_client import MongoClient
from pymongo.server_api import ServerApi
from rich import print

URI = "mongodb+srv://curcomil:acab1312@data.ewee0ue.mongodb.net/?appName=Data"
client = MongoClient(URI, server_api=ServerApi("1"))

items_oai = client["OAI"]["items"]

fechas_dict = {
    "01": "enero",
    "02": "febrero",
    "03": "marzo",
    "04": "abril",
    "05": "mayo",
    "06": "junio",
    "07": "julio",
    "08": "agosto",
    "09": "septiembre",
    "10": "octubre",
    "11": "noviembre",
    "12": "diciembre",
}


def get_items() -> list[dict]:
    try:
        items = list(
            items_oai.find({"coleccion": "Archivo Porfirio Díaz Telegramas 1910"})
        )
        print(f"Items encontrados: {len(items)}")
        return items
    except Exception as e:
        print(f"❌ Error al traer items: {e}")
        return []


def cambiar_fecha() -> list[dict]:
    items = get_items()
    for item in items:
        metadata = item.get("metadata", {})
        fecha = metadata.get("fecha", "")
        fecha_split = fecha.split("-")
        if len(fecha_split) != 3:
            print(f"⚠️ Fecha inválida en item {item.get('_id')}: {fecha!r}")
            continue
        nueva_fecha = (
            f"{fecha_split[2]} de {fechas_dict[fecha_split[1]]}, {fecha_split[0]}"
        )
        item["metadata"]["fecha"] = nueva_fecha
    return items


def actualizar_fecha_db(items: list[dict]) -> None:
    for item in items:
        try:
            items_oai.update_one(
                {"_id": item["_id"]},
                {"$set": {"metadata.fecha": item["metadata"]["fecha"]}},
            )
            print(f"✅ Actualizado {item['_id']} - {item['metadata']['fecha']}")
        except Exception as e:
            print(f"❌ Error al actualizar item {item.get('_id')}: {e}")


if __name__ == "__main__":
    print("Iniciando proceso")
    items = cambiar_fecha()
    actualizar_fecha_db(items)
