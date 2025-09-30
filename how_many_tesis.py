from pathlib import Path

def contar_index_en_alumnos(ruta_root):
    root = Path(ruta_root)
    # esto solo matchea archivos en: root/<carrera>/<alumno>/index.html
    archivos_index = list(root.glob("*/*/index.html"))
    return len(archivos_index), archivos_index

if __name__ == "__main__":
    ruta = r"D:\colecciones_digitales\tesis\web\documentos"
    total, lista = contar_index_en_alumnos(ruta)
    print(f"Total de index.html en carpetas de alumno: {total}")
    # Si quieres ver la ruta de cada uno, descomenta la siguiente línea:
    # print("\n".join(str(p) for p in lista))
