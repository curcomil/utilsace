from pymongo.mongo_client import MongoClient
from pymongo.server_api import ServerApi
from pymongo.errors import PyMongoError, DuplicateKeyError
from bson import ObjectId
from pathlib import Path
from rich.console import Console
from rich.progress import track
from rich.table import Table
from rich.panel import Panel
import json
import sys

# ─────────────────────────────────────────────
# Config
# ─────────────────────────────────────────────
URI = "mongodb+srv://curcomil:acab1312@data.ewee0ue.mongodb.net/?appName=Data"
AMC_ID = "698f96736e63b5b8011bcfc7"
COLECCION_TARGET = "Archivo Miguel Covarrubias"
OUTPUT_DIR = Path("output")

console = Console()


# ─────────────────────────────────────────────
# Conexión
# ─────────────────────────────────────────────
def get_collections():
    try:
        client = MongoClient(URI, server_api=ServerApi("1"), serverSelectionTimeoutMS=5000)
        client.admin.command("ping")
        console.log("[green]✓ Conexión exitosa a MongoDB[/green]")

        db = client["OAI"]
        amc_db = client["xmlibris"]
        return {
            "items": db["items"],
            "estructura": db["estructura"],
            "destino": amc_db["amc"],
        }
    except PyMongoError as e:
        console.log(f"[red]✗ Error de conexión: {e}[/red]")
        sys.exit(1)


# ─────────────────────────────────────────────
# Transformadores
# ─────────────────────────────────────────────
def transform_carpeta(carpeta: dict) -> dict:
    return {
        "ubicacion_fisica": "Sala de Archivos y Colecciones Especiales",
        "nombre_expediente": carpeta["name_subcollection"],
        "nombre_expediente_normalizado": carpeta["setspec_subcollection"],
        "items": [],
        "notas": "",
        "referencia_control": "",
        "url": f"https://catarina.udlap.mx/xmLibris/projects/covarrubias/browse/folder.jsp?id={carpeta['setspec_subcollection']}",
        "type": "carpeta",
        "keywords": [],
    }


def transform_item(item: dict) -> dict:
    metadata = item.get("metadata", {})
    return {
        "numero_inventario": 0,
        "tipologia": metadata.get("tipo_de_objeto", ""),
        "titulo": metadata.get("titulo", ""),
        "autor": metadata.get("autor", ""),
        "fecha": "",
        "dimensiones": metadata.get("medidas", ""),
        "descripcion": metadata.get("descripcion", ""),
        "notas": "",
        "referencia_control": "",
        "url": item.get("item_url", ""),
        "imagen_url": item.get("portada_url", ""),
        "type": "item",
        "avaluo": "",
        "keywords": [],
        "father_id": "",
        "coleccion": item.get("coleccion", ""),
        "subcoleccion": item.get("subcoleccion", ""),
    }


# ─────────────────────────────────────────────
# Guardado en disco
# ─────────────────────────────────────────────
def save_json(filename: str, data: dict):
    OUTPUT_DIR.mkdir(exist_ok=True)
    clean = json.loads(json.dumps(data, default=str))
    with open(OUTPUT_DIR / filename, "w", encoding="utf-8") as f:
        json.dump(clean, f, indent=4, ensure_ascii=False)


# ─────────────────────────────────────────────
# Validación / dry-run
# ─────────────────────────────────────────────
def validar_carpetas(subcolecciones: list, destino) -> tuple[list, list]:
    """Transforma y detecta problemas sin insertar nada. Retorna (validas, errores)."""
    validas = []
    errores = []

    for carpeta in subcolecciones:
        nombre = carpeta.get("name_subcollection", "sin nombre")
        try:
            if not carpeta.get("name_subcollection") or not carpeta.get("setspec_subcollection"):
                raise ValueError("Faltan campos obligatorios: name_subcollection o setspec_subcollection")

            doc = transform_carpeta(carpeta)
            existente = destino.find_one({"nombre_expediente_normalizado": doc["nombre_expediente_normalizado"]})

            validas.append({
                "doc": doc,
                "duplicado": existente is not None,
                "existing_id": existente["_id"] if existente else None,
            })
        except Exception as e:
            errores.append({"nombre": nombre, "error": str(e)})

    return validas, errores


def validar_items(items_col, destino) -> tuple[list, list]:
    """Transforma y detecta problemas sin insertar nada. Retorna (validos, errores)."""
    validos = []
    errores = []

    try:
        item_list = list(items_col.find({"coleccion": COLECCION_TARGET}))
    except PyMongoError as e:
        console.log(f"[red]✗ Error al obtener items: {e}[/red]")
        return [], [{"item_id": "N/A", "error": str(e)}]

    for item in item_list:
        item_id = str(item.get("_id", "desconocido"))
        try:
            if not item.get("coleccion"):
                raise ValueError("Item sin campo 'coleccion'")

            doc = transform_item(item)
            validos.append({"original_id": item_id, "doc": doc})
        except Exception as e:
            errores.append({"item_id": item_id, "error": str(e)})

    return validos, errores


# ─────────────────────────────────────────────
# Reporte en consola
# ─────────────────────────────────────────────
def mostrar_reporte(carpetas_validas, errores_carpetas, items_validos, errores_items):
    console.print()
    console.print(Panel("[bold]Reporte de validación[/bold]", style="blue"))

    # Tabla carpetas
    t_carpetas = Table(title="Carpetas", show_lines=True)
    t_carpetas.add_column("Nombre", style="cyan")
    t_carpetas.add_column("Normalizado", style="cyan")
    t_carpetas.add_column("Estado", justify="center")

    for c in carpetas_validas:
        estado = "[yellow]Duplicado (se omitirá)[/yellow]" if c["duplicado"] else "[green]Nueva[/green]"
        t_carpetas.add_row(
            c["doc"]["nombre_expediente"],
            c["doc"]["nombre_expediente_normalizado"],
            estado,
        )
    for e in errores_carpetas:
        t_carpetas.add_row(e["nombre"], "—", f"[red]✗ {e['error']}[/red]")

    console.print(t_carpetas)

    # Resumen items (no listamos todos para no saturar la consola)
    nuevos = len(items_validos)
    console.print()
    console.print(Panel(
        f"[green]Items válidos:[/green] {nuevos}\n"
        f"[red]Items con error:[/red] {len(errores_items)}",
        title="Items",
        style="blue",
    ))

    if errores_items:
        t_items = Table(title="Errores en items", show_lines=True)
        t_items.add_column("Item ID", style="dim")
        t_items.add_column("Error", style="red")
        for e in errores_items:
            t_items.add_row(e["item_id"], e["error"])
        console.print(t_items)

    console.print()


# ─────────────────────────────────────────────
# Confirmación interactiva
# ─────────────────────────────────────────────
def pedir_confirmacion(carpetas_validas, errores_carpetas, items_validos, errores_items) -> bool:
    nuevas = sum(1 for c in carpetas_validas if not c["duplicado"])
    duplicadas = sum(1 for c in carpetas_validas if c["duplicado"])

    console.print(Panel(
        f"  Carpetas a insertar:  [green]{nuevas}[/green]\n"
        f"  Carpetas duplicadas:  [yellow]{duplicadas}[/yellow] (se omitirán)\n"
        f"  Carpetas con error:   [red]{len(errores_carpetas)}[/red]\n\n"
        f"  Items a insertar:     [green]{len(items_validos)}[/green]\n"
        f"  Items con error:      [red]{len(errores_items)}[/red]",
        title="[bold]Resumen — ¿Deseas continuar con la inserción?[/bold]",
        style="bold yellow",
    ))

    while True:
        respuesta = input("  Escribe [s] para continuar o [n] para cancelar: ").strip().lower()
        if respuesta == "s":
            return True
        elif respuesta == "n":
            return False
        else:
            console.print("[yellow]  Por favor escribe 's' o 'n'[/yellow]")


# ─────────────────────────────────────────────
# Inserción (solo se llama tras confirmar)
# ─────────────────────────────────────────────
def importar_carpetas(carpetas_validas: list, destino) -> dict:
    carpetas_map = {}

    for entrada in track(carpetas_validas, description="Insertando carpetas..."):
        doc = entrada["doc"]
        nombre = doc["nombre_expediente"]

        if entrada["duplicado"]:
            carpetas_map[nombre] = entrada["existing_id"]
            console.log(f"[yellow]⚠ Omitido (duplicado): {nombre}[/yellow]")
            continue

        try:
            result = destino.insert_one(doc)
            carpetas_map[nombre] = result.inserted_id
            save_json(f"carpeta_{doc['nombre_expediente_normalizado']}.json", doc)
            console.log(f"[green]✓ Carpeta insertada:[/green] {nombre} → {result.inserted_id}")
        except PyMongoError as e:
            console.log(f"[red]✗ Error al insertar carpeta '{nombre}': {e}[/red]")

    return carpetas_map


def importar_items(items_validos: list, destino, carpetas_map: dict):
    vinculados = 0
    sin_carpeta = 0
    errores = []

    for entrada in track(items_validos, description="Insertando items..."):
        doc = entrada["doc"]
        original_id = entrada["original_id"]

        try:
            result = destino.insert_one(doc)
            inserted_id = result.inserted_id
            subcoleccion = doc.get("subcoleccion", "")

            if subcoleccion:
                father_id = carpetas_map.get(subcoleccion)

                if not father_id:
                    padre_doc = destino.find_one({"nombre_expediente": subcoleccion})
                    if padre_doc:
                        father_id = padre_doc["_id"]
                        carpetas_map[subcoleccion] = father_id

                if father_id:
                    destino.update_one({"_id": inserted_id}, {"$set": {"father_id": father_id}})
                    destino.update_one({"_id": father_id}, {"$push": {"items": inserted_id}})
                    vinculados += 1
                    console.log(f"[green]✓ Item vinculado:[/green] {inserted_id} → {subcoleccion}")
                else:
                    sin_carpeta += 1
                    console.log(f"[yellow]⚠ Carpeta no encontrada para item {inserted_id}: '{subcoleccion}'[/yellow]")
            else:
                sin_carpeta += 1

            save_json(f"item_{original_id}.json", doc)

        except PyMongoError as e:
            errores.append({"item_id": original_id, "error": str(e)})
            console.log(f"[red]✗ Error al insertar item '{original_id}': {e}[/red]")

    console.print()
    console.print(Panel(
        f"  Insertados:   [green]{len(items_validos) - len(errores)}[/green]\n"
        f"  Vinculados:   [green]{vinculados}[/green]\n"
        f"  Sin carpeta:  [yellow]{sin_carpeta}[/yellow]\n"
        f"  Errores:      [red]{len(errores)}[/red]",
        title="Resumen final — Items",
        style="blue",
    ))

    if errores:
        save_json("errores_items_insercion.json", {"errores": errores})


# ─────────────────────────────────────────────
# Main
# ─────────────────────────────────────────────
def main():
    cols = get_collections()

    # 1. Leer estructura fuente
    try:
        amc = cols["estructura"].find_one({"_id": ObjectId(AMC_ID)})
        if not amc:
            console.log(f"[red]✗ Estructura con ID '{AMC_ID}' no encontrada[/red]")
            sys.exit(1)
        subcolecciones = amc.get("subcolecciones", [])
    except Exception as e:
        console.log(f"[red]✗ Error al leer estructura: {e}[/red]")
        sys.exit(1)

    # 2. Validar sin insertar nada
    console.print("\n[blue]Validando datos...[/blue]")
    carpetas_validas, errores_carpetas = validar_carpetas(subcolecciones, cols["destino"])
    items_validos, errores_items = validar_items(cols["items"], cols["destino"])

    # 3. Mostrar reporte detallado
    mostrar_reporte(carpetas_validas, errores_carpetas, items_validos, errores_items)

    # 4. Guardar errores de validación en disco antes de preguntar
    if errores_carpetas:
        save_json("errores_carpetas_validacion.json", {"errores": errores_carpetas})
        console.print("[yellow]⚠ Errores de carpetas guardados en output/errores_carpetas_validacion.json[/yellow]")
    if errores_items:
        save_json("errores_items_validacion.json", {"errores": errores_items})
        console.print("[yellow]⚠ Errores de items guardados en output/errores_items_validacion.json[/yellow]")

    # 5. Confirmación — el proceso se detiene aquí hasta que el usuario decida
    if not pedir_confirmacion(carpetas_validas, errores_carpetas, items_validos, errores_items):
        console.print("\n[yellow]Proceso cancelado por el usuario.[/yellow]")
        sys.exit(0)

    # 6. Inserción real
    console.print("\n[blue]Iniciando inserción...[/blue]\n")
    carpetas_map = importar_carpetas(carpetas_validas, cols["destino"])
    importar_items(items_validos, cols["destino"], carpetas_map)

    console.print("\n[bold green]✓ Proceso completado[/bold green]")


if __name__ == "__main__":
    main()