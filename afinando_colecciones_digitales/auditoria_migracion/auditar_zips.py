import os
import zipfile
import pandas as pd
from pathlib import Path
from rich import print

zips_dir = Path("tesis_zips")
excel_file = Path("reporte_tesis.xlsx")


# -----------------------------
# 1. Leer Excel y extraer IDs
# -----------------------------
def leer_excel():
    df = pd.read_excel(excel_file)

    ids = []

    for valor in df["Número de registro"].dropna():
        try:
            # hdl:9999/17779389688229935
            id_clean = str(valor).split("/")[-1]
            ids.append(id_clean)
        except Exception as e:
            print(f"[red]Error procesando {valor}: {e}")

    return ids


# -----------------------------
# 2. Leer ZIPs y extraer IDs
# -----------------------------
def leer_items_zip():
    items = []

    for zip_file in zips_dir.glob("*.zip"):
        if zip_file.stem.startswith("ITEM"):
            try:
                item_id = zip_file.stem.split("-")[-1]
                items.append(item_id)
            except Exception as e:
                print(f"Error procesando {zip_file.name}: {e}")

    return items


# -----------------------------
# 3. Comparación
# -----------------------------
def comparar(excel_ids, zip_ids):
    set_excel = set(excel_ids)
    set_zip = set(zip_ids)

    en_ambos = set_excel & set_zip
    solo_excel = set_excel - set_zip
    solo_zip = set_zip - set_excel

    duplicados_excel = {x for x in excel_ids if excel_ids.count(x) > 1}
    duplicados_zip = {x for x in zip_ids if zip_ids.count(x) > 1}

    return en_ambos, solo_excel, solo_zip, duplicados_excel, duplicados_zip


# -----------------------------
# 4. Exportar reporte
# -----------------------------
def exportar_reporte(en_ambos, solo_excel, solo_zip, dup_excel, dup_zip):
    with open("reporte.txt", "w", encoding="utf-8") as f:
        f.write("=== REPORTE DE COMPARACIÓN ===\n\n")

        f.write(f"EN AMBOS ({len(en_ambos)}):\n")
        f.write("\n".join(sorted(en_ambos)) + "\n\n")

        f.write(f"SOLO EN EXCEL ({len(solo_excel)}):\n")
        f.write("\n".join(sorted(solo_excel)) + "\n\n")

        f.write(f"SOLO EN ZIP ({len(solo_zip)}):\n")
        f.write("\n".join(sorted(solo_zip)) + "\n\n")

        f.write(f"DUPLICADOS EN EXCEL ({len(dup_excel)}):\n")
        f.write("\n".join(sorted(dup_excel)) + "\n\n")

        f.write(f"DUPLICADOS EN ZIP ({len(dup_zip)}):\n")
        f.write("\n".join(sorted(dup_zip)) + "\n\n")

    print("[green]Reporte generado: reporte.txt")


# -----------------------------
# MAIN
# -----------------------------
if __name__ == "__main__":
    excel_ids = leer_excel()
    zip_ids = leer_items_zip()

    en_ambos, solo_excel, solo_zip, dup_excel, dup_zip = comparar(excel_ids, zip_ids)

    print(f"[cyan]Excel: {len(excel_ids)} IDs")
    print(f"[cyan]ZIP: {len(zip_ids)} IDs")

    exportar_reporte(en_ambos, solo_excel, solo_zip, dup_excel, dup_zip)
