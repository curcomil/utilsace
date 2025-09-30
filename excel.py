import os
import pandas as pd
from collections import defaultdict
from datetime import datetime

# =====================================
# CONFIGURACIÓN
# =====================================

archivo_local = 'imagenes_digitalizadas_filtradas.txt'
archivo_web = 'imagenes_referenciadas_en_html.txt'
archivo_excel = 'imagenes_no_publicadas.xlsx'

def normalizar_nombre(path):
    base = os.path.basename(path)
    nombre, _ = os.path.splitext(base)
    return nombre.lower()

def obtener_fecha_modificacion(path):
    try:
        timestamp = os.path.getmtime(path)
        return datetime.fromtimestamp(timestamp)
    except:
        return None

# =====================================
# CARGAR RUTAS LOCALES
# =====================================

with open(archivo_local, 'r', encoding='utf-8') as f:
    rutas_locales = []
    for line in f:
        line = line.strip()
        if not line or line.startswith("Total") or line.startswith("---") or line.startswith("Otros") or line.startswith("Prefijo"):
            continue
        if os.path.isabs(line):
            rutas_locales.append(line)

rutas_por_nombre = {normalizar_nombre(r): r for r in rutas_locales}

# =====================================
# CARGAR NOMBRES WEB
# =====================================

with open(archivo_web, 'r', encoding='utf-8') as f:
    lineas_web = [line.strip() for line in f if line.strip()]

nombres_web = set(normalizar_nombre(linea) for linea in lineas_web)

# =====================================
# AGRUPACIÓN DE IMÁGENES NO PUBLICADAS
# =====================================

carpetas = defaultdict(list)

for nombre, ruta in rutas_por_nombre.items():
    if nombre not in nombres_web:
        carpeta = os.path.dirname(ruta)
        carpetas[carpeta].append(ruta)

# =====================================
# GENERAR DATAFRAMES
# =====================================

resumen_data = []
detalles_data = []

for carpeta, imagenes in carpetas.items():
    resumen_data.append({
        "Nombre de carpeta": os.path.basename(carpeta),
        "Ruta completa": carpeta,
        "Imágenes no publicadas": len(imagenes),
        "Última modificación": obtener_fecha_modificacion(carpeta)
    })

    for ruta in imagenes:
        detalles_data.append({
            "Carpeta": carpeta,
            "Imagen": ruta
        })

df_resumen = pd.DataFrame(resumen_data).sort_values(by="Última modificación", ascending=False)
df_detalle = pd.DataFrame(detalles_data)

# =====================================
# EXPORTAR A EXCEL
# =====================================

with pd.ExcelWriter(archivo_excel, engine='openpyxl') as writer:
    df_resumen.to_excel(writer, sheet_name="Resumen de Carpetas", index=False)
    df_detalle.to_excel(writer, sheet_name="Listado Detallado", index=False)

print(f'✅ Archivo Excel generado: {archivo_excel}')
