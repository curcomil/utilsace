import os
from collections import defaultdict

# ================================
# CONFIGURACIÓN
# ================================

# Ruta base donde buscar
ruta_base = r'C:\colecciones_digitales'

# Prefijos que identifican posibles digitalizaciones
prefijos_esperados = ['amc', 'awjm', 'ahpsem']

# Extensiones válidas de imagen
extensiones_imagen = ['.jpg', '.jpeg', '.png', '.tif', '.tiff', '.bmp', '.webp']

# Extensiones que indican carpetas a ignorar
extensiones_excluir = ['.jar', '.war', '.class', '.bat', '.sh', '.exe']

# ================================
# EXTRACCIÓN DE ARCHIVOS
# ================================

# Diccionario para agrupar imágenes por prefijo
imagenes_encontradas = defaultdict(list)

# Prefijos no esperados detectados
prefijos_otros = set()

# Total de imágenes detectadas
total_imagenes = 0

# Recorrer todas las carpetas
for carpeta_raiz, _, archivos in os.walk(ruta_base):
    # Ignorar carpetas con archivos de arranque
    if any(archivo.lower().endswith(tuple(extensiones_excluir)) for archivo in archivos):
        continue

    for archivo in archivos:
        nombre, extension = os.path.splitext(archivo)
        extension = extension.lower()
        nombre = nombre.lower()

        if extension in extensiones_imagen:
            total_imagenes += 1
            ruta_completa = os.path.join(carpeta_raiz, archivo)
            prefijo_detectado = nombre.split('_')[0]

            if prefijo_detectado in prefijos_esperados:
                imagenes_encontradas[prefijo_detectado].append(ruta_completa)
            else:
                imagenes_encontradas[prefijo_detectado].append(ruta_completa)
                prefijos_otros.add(prefijo_detectado)

# ================================
# GUARDADO EN ARCHIVO .TXT
# ================================

ruta_salida = 'imagenes_digitalizadas_filtradas.txt'
with open(ruta_salida, 'w', encoding='utf-8') as f:
    f.write(f'Total de imágenes encontradas: {total_imagenes}\n')
    f.write(f'Total de prefijos únicos: {len(imagenes_encontradas)}\n\n')

    for prefijo, rutas in sorted(imagenes_encontradas.items()):
        es_esperado = "✅" if prefijo in prefijos_esperados else "❌"
        f.write(f'--- Prefijo: {prefijo} {es_esperado} ({len(rutas)} archivos) ---\n')
        for ruta in rutas:
            f.write(f'{ruta}\n')
        f.write('\n')

    f.write('\nOtros prefijos no esperados detectados:\n')
    for otro in sorted(prefijos_otros):
        f.write(f'- {otro}\n')

print(f'✅ Archivo generado: {ruta_salida}')

