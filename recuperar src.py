import os
import re

# ====================================
# CONFIGURACIÓN
# ====================================
ruta_base = r'C:\colecciones_digitales'
extensiones_html = ['.html', '.htm', '.jsp']
archivo_salida = 'imagenes_referenciadas_en_html.txt'

# Expresiones regulares para encontrar rutas a imágenes
expresiones_img = [
    r'<img[^>]+src=["\']([^"\']+)["\']',
    r'background=["\']([^"\']+)["\']',
    r'url\(["\']?([^"\')]+)["\']?\)'
]

# ====================================
# FUNCIONES
# ====================================
def extraer_rutas_imagenes(contenido):
    rutas = set()
    for expresion in expresiones_img:
        coincidencias = re.findall(expresion, contenido, flags=re.IGNORECASE)
        for ruta in coincidencias:
            ruta_limpia = ruta.replace('\\', '/').split('?')[0]
            rutas.add(ruta_limpia)
    return rutas

# ====================================
# RECORRER DIRECTORIOS Y EXTRAER
# ====================================
imagenes_encontradas = set()

for carpeta_raiz, _, archivos in os.walk(ruta_base):
    for archivo in archivos:
        _, extension = os.path.splitext(archivo.lower())
        if extension in extensiones_html:
            ruta_completa = os.path.join(carpeta_raiz, archivo)
            try:
                with open(ruta_completa, 'r', encoding='utf-8', errors='ignore') as f:
                    contenido = f.read()
                    rutas = extraer_rutas_imagenes(contenido)
                    imagenes_encontradas.update(rutas)
            except Exception as e:
                print(f'⚠️ No se pudo leer {ruta_completa}: {e}')

# ====================================
# GUARDAR RESULTADOS
# ====================================
with open(archivo_salida, 'w', encoding='utf-8') as f:
    for ruta in sorted(imagenes_encontradas):
        f.write(ruta + '\n')

print(f'✅ {len(imagenes_encontradas)} rutas de imagen encontradas y guardadas en {archivo_salida}')
