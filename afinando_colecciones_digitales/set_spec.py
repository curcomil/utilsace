import unicodedata
import re
import json

def normalizar_setspec(texto: str) -> str:
    texto = texto.lower()
    texto = unicodedata.normalize("NFKD", texto).encode("ascii", "ignore").decode("ascii")
    texto = re.sub(r"[^a-z0-9]+", "_", texto)
    return texto.strip("_")

with open("estructura_sets.json", "r", encoding="utf-8") as f:
    sets = json.load(f)

set_spec_mapping = []

for coleccion in sets:
    collec = {}
    collec["coleccion"] = {
        "name_collection": coleccion['coleccion'],
        "setspec_collection": normalizar_setspec(coleccion['coleccion'])
    }
    collec["subcolecciones"] = []
    for subcoleccion in coleccion["subcolecciones"]:
        subcollec = {
            "name_subcollection": subcoleccion,
            "setspec_subcollection": normalizar_setspec(subcoleccion)
        }
        collec["subcolecciones"].append(subcollec)
    set_spec_mapping.append(collec)

with open("set_spec_mapping.json", "w", encoding="utf-8") as f:
    json.dump(set_spec_mapping, f, ensure_ascii=False, indent=4)
