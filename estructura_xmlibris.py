import os

# Carpeta raíz (ajústala si estás en otro lugar)
ROOT_DIR = r"C:\biblio\colecciones_digitales\sw\exist2"
OUTPUT_FILE = "estructura_tales.txt"

# Extensiones relevantes
EXTS = (".jsp", ".java", ".class", ".xml", ".properties", ".xsd")

def es_archivo_relevante(nombre):
    return nombre.endswith(EXTS)

def obtener_primeras_lineas(path, n=15):
    """Lee las primeras N líneas de un archivo de texto seguro."""
    try:
        with open(path, "r", encoding="utf-8", errors="ignore") as f:
            lineas = f.readlines()[:n]
            return "".join(lineas).strip()
    except Exception as e:
        return f"[Error al leer archivo: {e}]"

with open(OUTPUT_FILE, "w", encoding="utf-8") as out:
    for root, dirs, files in os.walk(ROOT_DIR):
        for file in files:
            if es_archivo_relevante(file):
                ruta_completa = os.path.join(root, file)
                out.write(f"\n{'='*80}\n")
                out.write(f"Archivo: {ruta_completa}\n")
                out.write(f"{'-'*80}\n")
                contenido = obtener_primeras_lineas(ruta_completa)
                out.write(contenido + "\n")

print(f"✅ Archivo de estructura generado: {OUTPUT_FILE}")
