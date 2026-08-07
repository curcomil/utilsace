"""
Este script lo hago para saber si algun numero repetido en los
registros
"""

from pymongo.mongo_client import MongoClient
from pymongo.server_api import ServerApi

uri = "mongodb+srv://curcomil:acab1312@data.ewee0ue.mongodb.net/?appName=Data"

client = MongoClient(uri, server_api=ServerApi("1"))
db = client["OAI"]
collection = db["items"]


def get_items():
    return list(collection.find({"coleccion": "Archivo Porfirio Díaz Telegramas 1910"}))


def separar_sin_fecha(items: list) -> tuple[list, list, list, list]:
    con_fecha = []
    con_null = []
    con_null_string = []
    sin_clave = []
    for item in items:
        metadata = item.get("metadata", {})
        fecha = metadata.get("fecha")
        if "fecha" not in metadata:
            sin_clave.append(item.get("internal_id"))
        elif fecha is None:
            con_null.append(item.get("internal_id"))
        elif fecha == "NULL":
            con_null_string.append(item.get("internal_id"))
        else:
            con_fecha.append(item)
    return con_fecha, con_null, con_null_string, sin_clave


MESES = {
    "01": "enero", "02": "febrero", "03": "marzo", "04": "abril",
    "05": "mayo", "06": "junio", "07": "julio", "08": "agosto",
    "09": "septiembre", "10": "octubre", "11": "noviembre", "12": "diciembre",
}


def formatear_fecha(fecha: str) -> str:
    partes = fecha.split("-")
    if len(partes) == 3:
        anio, mes, dia = partes
        nombre_mes = MESES.get(mes, mes)
        return f"{dia} de {nombre_mes} de {anio}"
    return fecha


def parsear_nuevo_titulo(items: list) -> list:
    for item in items:
        fecha = item.get("metadata", {}).get("fecha", "")
        nuevo_titulo = f"Telegrama del {formatear_fecha(fecha)}"
        item["metadata"]["titulo"] = nuevo_titulo

    return items


def revisar_repetidos(items: list) -> tuple[list, dict]:
    conteo_total = {}
    registro_consecutivos = {}

    for item in items:
        if "metadata" not in item:
            item["metadata"] = {}
        titulo = item.get("metadata", {}).get("titulo", "Sin título")

        conteo_total[titulo] = conteo_total.get(titulo, 0) + 1

    for item in items:
        titulo = item.get("metadata", {}).get("titulo", "Sin título")

        if conteo_total[titulo] > 1:

            registro_consecutivos[titulo] = registro_consecutivos.get(titulo, 0) + 1
            numero_actual = registro_consecutivos[titulo]
            item["metadata"]["titulo"] = f"{titulo} [{numero_actual}]"

    return items, conteo_total


def imprimir_resultados(items: list, conteo_total: dict):
    repetidos = {t: c for t, c in conteo_total.items() if c > 1}

    print(f"\nTotal de items procesados : {len(items)}")
    print(f"Títulos únicos repetidos  : {len(repetidos)}")

    if repetidos:
        print("\nDetalle de repetidos (título original → cantidad):")
    else:
        print("No se encontraron títulos repetidos.")


def crear_archivo_preview(
    items: list,
    con_null: list,
    con_null_string: list,
    sin_clave: list,
    ruta: str = "preview_titulos_porfirio.txt",
):
    with open(ruta, "w", encoding="utf-8") as f:
        if con_null_string:
            f.write(f"Items con fecha \"NULL\" como string ({len(con_null_string)}) — excluidos del proceso:\n")
            for internal_id in con_null_string:
                f.write(f"  {internal_id}\n")
            f.write("\n")

        if con_null:
            f.write(f"Items con fecha None ({len(con_null)}) — excluidos del proceso:\n")
            for internal_id in con_null:
                f.write(f"  {internal_id}\n")
            f.write("\n")

        if sin_clave:
            f.write(f"Items sin clave fecha ({len(sin_clave)}) — excluidos del proceso:\n")
            for internal_id in sin_clave:
                f.write(f"  {internal_id}\n")
            f.write("\n")

        f.write(f"Preview de nuevos títulos — {len(items)} items\n")
        f.write("=" * 60 + "\n\n")
        for i, item in enumerate(items, 1):
            titulo = item.get("metadata", {}).get("titulo", "Sin título")
            f.write(f"{i:4}.  {titulo}\n")

    print(f"\nArchivo de preview guardado en: {ruta}")


def actualizar_mongodb(items: list):
    actualizados = 0
    errores = 0
    for item in items:
        try:
            collection.update_one(
                {"_id": item["_id"]},
                {"$set": {"metadata.titulo": item["metadata"]["titulo"]}},
            )
            actualizados += 1
        except Exception as e:
            print(f"  Error en _id {item['_id']}: {e}")
            errores += 1

    print(f"\nActualizados : {actualizados}")
    if errores:
        print(f"Errores      : {errores}")


def main():
    print("Obteniendo items de MongoDB...")
    items = get_items()
    print(f"Items encontrados: {len(items)}")

    items, con_null, con_null_string, sin_clave = separar_sin_fecha(items)

    if con_null_string:
        print(f"\nItems con fecha \"NULL\" como string ({len(con_null_string)}) — excluidos:")
        for internal_id in con_null_string:
            print(f"  {internal_id}")

    if con_null:
        print(f"\nItems con fecha None ({len(con_null)}) — excluidos:")
        for internal_id in con_null:
            print(f"  {internal_id}")

    if sin_clave:
        print(f"\nItems sin clave fecha ({len(sin_clave)}) — excluidos:")
        for internal_id in sin_clave:
            print(f"  {internal_id}")

    if not con_null and not con_null_string and not sin_clave:
        print("Todos los items tienen fecha válida.")

    items = parsear_nuevo_titulo(items)
    items, conteo_total = revisar_repetidos(items)

    imprimir_resultados(items, conteo_total)
    crear_archivo_preview(items, con_null, con_null_string, sin_clave)

    print("\n" + "=" * 60)
    confirmacion = input("¿Actualizar registros en MongoDB? (s/n): ").strip().lower()

    if confirmacion == "s":
        actualizar_mongodb(items)
    else:
        print("Operación cancelada. No se realizaron cambios.")


if __name__ == "__main__":
    main()
