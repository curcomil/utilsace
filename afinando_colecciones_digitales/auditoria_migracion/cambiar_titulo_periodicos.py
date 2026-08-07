"""
Estoy haciendo este script para cambiar el titulo de la colección de periodicos universitarios y su fecha
"""

from pymongo.mongo_client import MongoClient
from pymongo.server_api import ServerApi
from rich import print

uri = "mongodb+srv://curcomil:acab1312@data.ewee0ue.mongodb.net/?appName=Data"

client = MongoClient(uri, server_api=ServerApi("1"))
db = client["OAI"]
collection = db["items"]

meses_dict = {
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


def get_items():
    items = list(collection.find({"coleccion": "Periódicos Universitarios"}))
    print(f"[green]Total items found: {len(items)}[/green]")
    return items


def cambiar_fecha_y_titulo(items):
    missing_volornum = []
    for item in items:
        print(f"[blue]Processing item: {item['_id']}[/blue]")
        metadata = item.get("metadata", {})
        volumen = metadata.get("volumen", "")
        numero = metadata.get("numero", "")
        if not volumen or not numero:
            print(
                f"[yellow]Skipping item {item['internal_id']} due to missing 'volumen' or 'numero'[/yellow]"
            )
            missing_volornum.append(item)
            continue
        new_title = f"{metadata.get('titulo_de_la_publicacion', '')}, Vol. {volumen} No. {numero}"
        item["metadata"]["titulo"] = new_title
        fecha = metadata.get("fecha_de_publicacion", "")
        if not fecha:
            print(
                f"[yellow]Skipping item {item['internal_id']} due to missing 'fecha_de_publicacion'[/yellow]"
            )
            continue
        fecha_parts = fecha.split("-")
        new_fecha = f"{fecha_parts[2]} de {meses_dict.get(fecha_parts[1].lower(), fecha_parts[1])}, {fecha_parts[0]}"
        item["metadata"]["fecha"] = new_fecha
    return missing_volornum, items


def check_for_repeat(items):
    titulos_unicos = set()
    titulos_repetidos = []
    for item in items:
        titulo = item.get("metadata", {}).get("titulo", "")
        if titulo in titulos_unicos:
            titulos_repetidos.append(item)
        else:
            titulos_unicos.add(titulo)
    return titulos_repetidos


def update_items(items):
    for item in items:
        print(f"[blue]Updating item: {item['_id']}[/blue]")
        try:
            result = collection.update_one(
                {"_id": item["_id"]},
                {
                    "$set": {
                        "metadata.titulo": item["metadata"]["titulo"],
                        "metadata.fecha": item["metadata"]["fecha"],
                    }
                },
            )
            if result.matched_count == 0:
                print(f"[yellow]No matched: {item}[/yellow]")
        except Exception as e:
            print(f"[red]Error updating item {item['_id']}: {e}[/red]")


def main():
    items = get_items()
    missing_volornum, updated_items = cambiar_fecha_y_titulo(items)
    print(
        f"[red]Items with missing 'volumen' or 'numero': {len(missing_volornum)}[/red]"
    )
    print(
        f"[green]Total items updated: {len(updated_items) - len(missing_volornum)}[/green]"
    )
    titulos_repetidos = check_for_repeat(updated_items)
    print(f"[yellow]Items with repeated titles: {len(titulos_repetidos)}[/yellow]")
    for item in titulos_repetidos:
        print(
            f"[yellow]Repeated title: {item['metadata']['titulo']} Id: {item['internal_id']}[/yellow]"
        )
    print(items[0]["metadata"])
    confirm = input(
        f"¿Actualizar {len(updated_items) - len(missing_volornum)} items en la base de datos? (s/n): "
    )
    if confirm.strip().lower() != "s":
        print("[red]Actualización cancelada[/red]")
        return
    update_items(updated_items)


if __name__ == "__main__":
    main()
