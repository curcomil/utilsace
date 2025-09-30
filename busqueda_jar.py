import os
from datetime import datetime

# 📁 Ruta base para buscar los .jar (ajustala a tu estructura)
RUTA_BASE = r"C:\colecciones_digitales"

# 🧾 Lista para guardar la información de los archivos encontrados
jars = []

# 🔍 Recorrer todas las carpetas y buscar archivos .jar
for raiz, _, archivos in os.walk(RUTA_BASE):
    for archivo in archivos:
        if archivo.lower().endswith(".jar"):
            ruta_completa = os.path.join(raiz, archivo)
            timestamp = os.path.getmtime(ruta_completa)
            fecha = datetime.fromtimestamp(timestamp).strftime("%Y-%m-%d %H:%M:%S")

            jars.append({
                "archivo": archivo,
                "ruta": ruta_completa,
                "fecha": fecha,
                "timestamp": timestamp
            })

# 🚨 Si no encontró nada
if not jars:
    print("❌ No se encontraron archivos .jar.")
    exit()

# 📅 Ordenar por fecha (más recientes primero)
jars_ordenados = sorted(jars, key=lambda x: x["timestamp"], reverse=True)

# 🏆 Obtener el más reciente
ultimo_jar = jars_ordenados[0]

# 💾 Guardar el listado en un archivo de texto
with open("jars_encontrados.txt", "w", encoding="utf-8") as f:
    f.write("LISTADO DE ARCHIVOS .JAR ORDENADOS POR FECHA (más reciente primero)\n\n")
    for j in jars_ordenados:
        f.write(f"{j['fecha']} | {j['archivo']} | {j['ruta']}\n")

# ✅ Mostrar en consola
print(f"✅ Se encontraron {len(jars)} archivos .jar.")
print(f"📌 El más reciente es:\n{ultimo_jar['fecha']} | {ultimo_jar['archivo']} | {ultimo_jar['ruta']}")
print("📝 Resultado guardado en 'jars_encontrados.txt'")
