"""
Script para detectar y corregir registros con internal_id duplicado en items_tesis.
Genera un archivo JSON de previsualización antes de aplicar cambios.
Los nuevos IDs usan timestamp_ms + aleatoriedad de 6 dígitos con pausa entre generaciones.
"""

import time
import random
import json
from datetime import datetime
from bson import ObjectId
from pymongo.mongo_client import MongoClient
from pymongo.server_api import ServerApi

uri = "mongodb+srv://curcomil:acab1312@data.ewee0ue.mongodb.net/?appName=Data"

client = MongoClient(uri, server_api=ServerApi("1"))
db = client["OAI"]
collection = db["items_tesis"]


def generar_internal_id() -> str:
    time.sleep(0.002)
    return f"{random.randint(100000, 999999)}{int(time.time()*1000)}"


def encontrar_ids_duplicados() -> list:
    pipeline = [
        {"$group": {"_id": "$internal_id", "count": {"$sum": 1}}},
        {"$match": {"count": {"$gt": 1}}},
        {"$sort": {"count": -1}},
    ]
    return list(collection.aggregate(pipeline))


def generar_preview(duplicados: list) -> list:
    cambios = []

    for entrada in duplicados:
        id_repetido = entrada["_id"]
        registros = list(collection.find({"internal_id": id_repetido}, {"_id": 1}))

        grupo = {
            "internal_id_original": id_repetido,
            "total_afectados": len(registros),
            "registros": [
                {"mongo_id": str(r["_id"]), "nuevo_internal_id": generar_internal_id()}
                for r in registros
            ],
        }
        cambios.append(grupo)

    return cambios


def exportar_preview(cambios: list) -> str:
    timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
    nombre_archivo = f"preview_duplicados_{timestamp}.json"

    with open(nombre_archivo, "w", encoding="utf-8") as f:
        json.dump(cambios, f, ensure_ascii=False, indent=2)

    return nombre_archivo


def aplicar_cambios(cambios: list):
    total_modificados = 0

    for grupo in cambios:
        for registro in grupo["registros"]:
            collection.update_one(
                {"_id": ObjectId(registro["mongo_id"])},
                {"$set": {"internal_id": registro["nuevo_internal_id"]}},
            )
            total_modificados += 1
        print(
            f"  ID original: {grupo['internal_id_original']}  →  {grupo['total_afectados']} registros reasignados"
        )

    print(
        f"\n✓ Corrección completada: {total_modificados} registros modificados en total."
    )


def main():
    print("=== Detección de duplicados ===")
    duplicados = encontrar_ids_duplicados()

    if not duplicados:
        print("✓ No se encontraron internal_ids duplicados.")
        return

    total_registros = sum(d["count"] for d in duplicados)
    print(
        f"⚠ {len(duplicados)} internal_id(s) duplicados afectan {total_registros} registros en total."
    )

    print("\n=== Generando previsualización ===")
    cambios = generar_preview(duplicados)
    archivo = exportar_preview(cambios)
    print(f"✓ Archivo generado: {archivo}")
    print("  Revísalo antes de continuar.\n")

    confirmacion = input("¿Proceder con la corrección? (s/n): ").strip().lower()
    if confirmacion == "s":
        print("\n=== Aplicando cambios ===")
        aplicar_cambios(cambios)
    else:
        print("Operación cancelada. El archivo JSON queda como registro.")


if __name__ == "__main__":
    main()
