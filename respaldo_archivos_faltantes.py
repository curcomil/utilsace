import os
import sys

# ----------------------------------------------------------------------
# 🔧 CONFIGURACIÓN (EDITA AQUÍ LAS RUTAS DE LAS CARPETAS A Y B)
# ----------------------------------------------------------------------
RUTA_A = r"D:\colecciones_digitales\tesis\web\documentos"  # ← Cambia esta ruta a tu carpeta A
RUTA_B = r"E:\Respaldo\Dcolecciones_digitalestesiswebdocumentos"  # ← Cambia esta ruta a tu carpeta B
# ----------------------------------------------------------------------

ARCHIVO_SALIDA = "faltantes.txt"

def listar_carpetas_con_hijos(ruta):
    """
    Devuelve un diccionario con la forma:
    {
      "Padre1": ["Hijo1", "Hijo2"],
      "Padre2": ["HijoA"]
    }
    """
    resultado = {}
    try:
        for padre in os.scandir(ruta):
            if padre.is_dir():
                hijos = [hijo.name for hijo in os.scandir(padre.path) if hijo.is_dir()]
                resultado[padre.name] = hijos
    except FileNotFoundError:
        print(f"❌ No existe la ruta: {ruta}")
    return resultado

def comparar_faltantes(dic_a, dic_b):
    """
    Devuelve lista con rutas Padre/Hijo que están en B pero no en A.
    """
    faltantes = []
    for padre_b, hijos_b in dic_b.items():
        hijos_a = dic_a.get(padre_b, [])
        for hijo in hijos_b:
            if hijo not in hijos_a:
                faltantes.append(f"{padre_b}/{hijo}")
    return faltantes

def guardar_en_txt(rutas, archivo):
    """
    Guarda las rutas en un archivo txt.
    """
    with open(archivo, "w", encoding="utf-8") as f:
        if rutas:
            f.write("Rutas presentes en B pero no en A:\n")
            f.write("---------------------------------\n")
            for ruta in rutas:
                f.write(ruta + "\n")
        else:
            f.write("No hay rutas faltantes. A contiene todas las de B.\n")

def main():
    # Verificar si se pasaron rutas por argumentos
    if len(sys.argv) >= 3:
        ruta_a = sys.argv[1]
        ruta_b = sys.argv[2]
        print(f"📂 Usando rutas desde argumentos:\n A: {ruta_a}\n B: {ruta_b}")
    else:
        ruta_a = RUTA_A
        ruta_b = RUTA_B
        print(f"📂 Usando rutas definidas en el código:\n A: {ruta_a}\n B: {ruta_b}")

    carpetas_a = listar_carpetas_con_hijos(ruta_a)
    carpetas_b = listar_carpetas_con_hijos(ruta_b)

    faltantes = comparar_faltantes(carpetas_a, carpetas_b)

    # Mostrar en consola
    print("\n📂 Rutas faltantes (en B pero no en A):")
    if faltantes:
        for ruta in faltantes:
            print(f" - {ruta}")
    else:
        print("No se encontraron rutas faltantes.")

    # Guardar en archivo
    guardar_en_txt(faltantes, ARCHIVO_SALIDA)
    print(f"\n📝 Archivo generado: {os.path.abspath(ARCHIVO_SALIDA)}")

if __name__ == "__main__":
    main()