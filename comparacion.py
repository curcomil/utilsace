import os
from collections import defaultdict
from datetime import datetime

# =====================================
# CONFIGURACIÓN
# =====================================

archivo_local = 'imagenes_digitalizadas_filtradas.txt'
archivo_web = 'imagenes_referenciadas_en_html.txt'
archivo_salida = 'imagenes_no_publicadas_agrupadas.txt'

def normalizar_nombre(path):
    """Extrae el nombre base sin extensión"""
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

print("🔍 Cargando rutas locales...")
with open(archivo_local, 'r', encoding='utf-8') as f:
    rutas_locales = []
    for line in f:
        line = line.strip()
        if not line or line.startswith("Total") or line.startswith("---") or line.startswith("Otros") or line.startswith("Prefijo"):
            continue
        if os.path.isabs(line):  # Solo rutas válidas
            rutas_locales.append(line)

# Diccionario: nombre base → ruta completa
rutas_por_nombre = {}
for ruta in rutas_locales:
    nombre = normalizar_nombre(ruta)
    rutas_por_nombre[nombre] = ruta

# =====================================
# CARGAR NOMBRES WEB
# =====================================

print("🔍 Cargando imágenes referenciadas en HTML...")
with open(archivo_web, 'r', encoding='utf-8') as f:
    lineas_web = [line.strip() for line in f if line.strip()]

nombres_web = set(normalizar_nombre(linea) for linea in lineas_web)

# =====================================
# COMPARACIÓN Y AGRUPACIÓN POR CARPETA
# =====================================

carpetas = defaultdict(list)

for nombre, ruta in rutas_por_nombre.items():
    if nombre not in nombres_web:
        carpeta = os.path.dirname(ruta)
        carpetas[carpeta].append(ruta)

# Obtener fechas de modificación por carpeta
resumen_carpetas = []
for carpeta, imagenes in carpetas.items():
    fecha = obtener_fecha_modificacion(carpeta)
    resumen_carpetas.append({
        "ruta": carpeta,
        "nombre": os.path.basename(carpeta),
        "cantidad": len(imagenes),
        "fecha": fecha
    })

# Ordenar por fecha (más reciente primero)
resumen_carpetas.sort(key=lambda x: x['fecha'] if x['fecha'] else datetime(1970,1,1), reverse=True)

# =====================================
# GUARDAR RESULTADO AGRUPADO
# =====================================

with open(archivo_salida, 'w', encoding='utf-8') as f:
    # RESUMEN DE CARPETAS
    f.write('📂 RESUMEN DE CARPETAS CON IMÁGENES NO PUBLICADAS (ordenado por fecha):\n')
    f.write('=======================================================================\n')
    for item in resumen_carpetas:
        fecha_str = item['fecha'].strftime('%Y-%m-%d %H:%M:%S') if item['fecha'] else 'Sin fecha'
        f.write(f'- {item["nombre"]} → {item["ruta"]} ({item["cantidad"]} imágenes) | Última modificación: {fecha_str}\n')
    f.write('\n\n')

    # DETALLE DE IMÁGENES AGRUPADAS
    total = 0
    for carpeta, imagenes in sorted(carpetas.items()):
        f.write(f'\n📁 Carpeta: {carpeta}\n')
        f.write(f'   Imágenes no publicadas: {len(imagenes)}\n')
        f.write('-' * 60 + '\n')
        for ruta in sorted(imagenes):
            f.write(ruta + '\n')
        total += len(imagenes)

print(f'✅ {total} imágenes locales no están publicadas en la web.')
print(f'📂 Resultado agrupado guardado en: {archivo_salida}')

