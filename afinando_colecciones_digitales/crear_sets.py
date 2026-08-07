import os
import json


def insertar_en_estructura(estructura, partes_ruta):
    if not partes_ruta:
        return

    nombre = partes_ruta[0]

    # Buscar nodo existente
    nodo_existente = next((n for n in estructura if n["filename"] == nombre), None)

    if not nodo_existente:
        nodo_existente = {
            "filename": nombre,
            "subpaths": []
        }
        estructura.append(nodo_existente)

    # Recursión al siguiente nivel
    insertar_en_estructura(nodo_existente["subpaths"], partes_ruta[1:])


def procesar_archivos_json(carpeta_json):
    estructura = []

    archivos = [f for f in os.listdir(carpeta_json) if f.endswith(".json")]

    for archivo in archivos:
        ruta = os.path.join(carpeta_json, archivo)

        try:
            with open(ruta, "r", encoding="utf-8") as f:
                data = json.load(f)
        except Exception:
            continue

        # Validación: `data` debe ser lista
        if not isinstance(data, list):
            continue

        for entrada in data:

            if not isinstance(entrada, dict):
                continue

            items = entrada.get("items", [])

            if not isinstance(items, list):
                continue

            for item in items:

                if not isinstance(item, dict):
                    continue

                metadata = item.get("metadata", {})
                if not isinstance(metadata, dict):
                    continue

                ruta_completa = metadata.get("collection")
                if not ruta_completa:
                    continue

                # Limpiar prefijo /db/xmlibris/
                if ruta_completa.startswith("/db/xmlibris/"):
                    ruta_recortada = ruta_completa[len("/db/xmlibris/"):]
                else:
                    ruta_recortada = ruta_completa

                ruta_recortada = ruta_recortada.strip("/")

                partes = [p for p in ruta_recortada.split("/") if p]

                insertar_en_estructura(estructura, partes)

    return estructura


if __name__ == "__main__":
    BASE_DIR = os.path.dirname(os.path.abspath(__file__))
    carpeta_json = os.path.join(BASE_DIR, "items_colecciones_publicados")

    estructura = procesar_archivos_json(carpeta_json)

    with open("estructura_sets.json", "w", encoding="utf-8") as f:
        json.dump(estructura, f, ensure_ascii=False, indent=4)

    print("✅ Archivo generado: estructura_sets.json")
