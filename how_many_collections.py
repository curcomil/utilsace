'''Este script lo cree para poder recorrer el JSON de alguna colección para
 ver si tengo algo mal o repetido
'''

import json
import unicodedata
from difflib import SequenceMatcher

# --- Función para normalizar texto ---
def normalizar(texto):
    if not texto:
        return ""
    texto = texto.lower().strip()
    texto = unicodedata.normalize("NFKD", texto)
    texto = "".join(c for c in texto if not unicodedata.combining(c))
    return texto

# --- Cargar el JSON ---
with open("parse_publicado.json", "r", encoding="utf-8") as archivo:
    data = json.load(archivo)

# --- Filtro 1: colecciones con menos de 10 items ---
pequenas = [i for i in data if len(i.get("items", [])) < 10]

# --- Comparación de similitud ---
posibles_duplicados = []
for i in range(len(pequenas)):
    exp1 = pequenas[i]["expediente"]
    norm1 = normalizar(exp1)
    for j in range(len(data)):  # compara contra todos los demás
        if pequenas[i] == data[j]:
            continue
        exp2 = data[j]["expediente"]
        norm2 = normalizar(exp2)
        similitud = SequenceMatcher(None, norm1, norm2).ratio()
        if similitud > 0.85:
            # determinar cuál expediente tiene menos items
            menor = pequenas[i] if len(pequenas[i].get("items", [])) <= len(data[j].get("items", [])) else data[j]
            nombres_archivos = [item.get("nombre_archivo") for item in menor.get("items", [])]
            posibles_duplicados.append({
                "expediente_1": exp1,
                "expediente_2": exp2,
                "similitud": round(similitud, 3),
                "expediente_menor": menor["expediente"],
                "archivos": nombres_archivos
            })

# --- Mostrar resultados ---
if posibles_duplicados:
    print("\nPosibles duplicados detectados:\n")
    for dup in posibles_duplicados:
        print(f"{dup['expediente_1']}  ↔  {dup['expediente_2']}  (similitud: {dup['similitud']})")
        print(f"  → Expediente con menos ítems: {dup['expediente_menor']}")
        print(f"  → Archivos: {dup['archivos']}\n")
else:
    print("No se detectaron coincidencias sospechosas.")

