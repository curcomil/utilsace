"""
Estoy creando este script para actualizar los nombres de varios items
corregidos por Majo y María
"""

import pandas as pd
from pymongo.mongo_client import MongoClient
from pymongo.server_api import ServerApi
from pathlib import Path
from rich import print

uri = "mongodb+srv://curcomil:acab1312@data.ewee0ue.mongodb.net/?appName=Data"

client = MongoClient(uri, server_api=ServerApi("1"))
db = client["OAI"]
collection = db["items"]

excel = pd.read_excel(Path(__file__).parent / "nuevos_titulos_amc.xlsx", dtype={"id": str})
excel_filtrado = excel[["nuevo_titulo", "subcoleccion", "id"]]

array_filas = excel_filtrado.to_dict(orient="records")

print(f"Se van a actualizar {len(array_filas)} items")
errores = []
done = []


def quitar_espacios_en_blanco_al_final(titulo: str) -> str:
    return str(titulo).strip() if titulo else ""


for x in array_filas:
    x["nuevo_titulo"] = quitar_espacios_en_blanco_al_final(x["nuevo_titulo"])
    x["subcoleccion"] = x["subcoleccion"].strip() if isinstance(x["subcoleccion"], str) else x["subcoleccion"]
    if not x["nuevo_titulo"]:
        print(f"[yellow]El item {x['id']} no tiene un nuevo título, se omite.[/yellow]")
        continue
    try:
        result = collection.update_one(
            {"internal_id": x["id"], "subcoleccion": x["subcoleccion"]},
            {"$set": {"metadata.titulo": x["nuevo_titulo"]}},
        )
        if result.matched_count == 0:
            print(f"[yellow]No se encontró el item {x['id']} en la colección, se omite.[/yellow]")
            continue
        done.append(x["id"])
        print(
            f"[green]Se actualizó el item {x['id']} con el nuevo título: {x['nuevo_titulo']}[/green]"
        )
    except Exception as e:
        errores.append({"id": x["id"], "error": str(e)})
        print(f"[red]Error al actualizar el item {x['id']}: {str(e)}[/red]")

print(f"\n[bold]Resumen: {len(done)} actualizados, {len(errores)} errores.[/bold]")
if errores:
    print(errores)
