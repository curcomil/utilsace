import os
import json

def genesis(ruta):
    root = []
    archivos = [f for f in os.listdir(ruta) if f.endswith(".json")]

    for archivo in archivos:
        try:
            ruta_completa = os.path.join(ruta, archivo)

            with open(ruta_completa, "r", encoding="utf-8") as f:
                data = json.load(f)

            coleccion = {
                "coleccion": data.get("coleccion"),
                "subcolecciones": [s.get("name") for s in data.get("subcolecciones", [])]
            }

            root.append(coleccion)

        except Exception as e:
            print(f"Algo salió mal con {archivo}: {e}")

    return root

if __name__ == "__main__":
    ruta = "items_colecciones_publicados"

    with open("estructura_sets.json", "w", encoding="utf-8") as f:
        json.dump(genesis(ruta), f, indent=4, ensure_ascii=False)

    print("✅ Archivo generado: estructura_sets.json")
