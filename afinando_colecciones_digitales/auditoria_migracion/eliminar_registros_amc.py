"""
Estoy haciendo este script porque tengo que eliminar algunos registros repetidos en AMC
"""

from pymongo.mongo_client import MongoClient
from pymongo.server_api import ServerApi
from rich import print

uri = "mongodb+srv://curcomil:acab1312@data.ewee0ue.mongodb.net/?appName=Data"

client = MongoClient(uri, server_api=ServerApi("1"))
db = client["OAI"]
collection = db["items"]

IDS_A_ELIMINAR = [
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


def delete_items(items: list):
    for item in items:
        try:
            result = collection.delete_one({"internal_id": item})
            if result.deleted_count == 1:
                print(f"[green]Item {item} eliminado correctamente[/green]")
            else:
                print(f"[yellow]Item {item} no encontrado[/yellow]")
        except Exception as e:
            print(f"[red]Error eliminando item {item}: {e}[/red]")


if __name__ == "__main__":
    print(
        f"[blue]Eliminando {len(IDS_A_ELIMINAR)} items de la colección Archivo Miguel Covarrubias 'items'[/blue]"
    )
    delete_items(IDS_A_ELIMINAR)
