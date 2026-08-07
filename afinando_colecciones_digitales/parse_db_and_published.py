import json

# Cargar JSON A y B desde archivos
with open(r"amc_publicadas.json", "r", encoding="utf-8") as f:
    data_a = json.load(f)

with open(r"amc_items.json", "r", encoding="utf-8") as f:
    data_b = json.load(f)

# Convertir B a un diccionario indexado por expediente para acceso rápido
expedientes_b = {b_item["expediente"]: b_item for b_item in data_b}

# Si A es una lista de colecciones
for coleccion_a in data_a:
    name_a = coleccion_a["name"]

    # Buscar el expediente correspondiente en B
    b_entry = expedientes_b.get(name_a)
    if not b_entry:
        continue  # No hay coincidencia de expediente, pasamos

    # Crear un diccionario para buscar rápido los items de B por numero
    items_b_por_numero = {
        item_b["metadata"]["numero"]: item_b for item_b in b_entry["items"]
    }

    nuevos_items = []
    for numero in coleccion_a["items"]:
        # Buscar coincidencia de numero
        item_completo = items_b_por_numero.get(numero)
        if item_completo:
            nuevos_items.append(item_completo)
        else:
            nuevos_items.append(numero)  # conservar si no hay match

    coleccion_a["items"] = nuevos_items

# Guardar resultado
with open("parse_publicado.json", "w", encoding="utf-8") as f:
    json.dump(data_a, f, indent=2, ensure_ascii=False)

print("✅ JSON A modificado con base en JSON B.")
