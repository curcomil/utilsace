import pandas as pd
import argparse
import sys

def detectar_huecos(lista):
    """Recibe una lista de números (como strings o ints) y devuelve los que faltan en la secuencia."""
    try:
        numeros = sorted(set(int(x) for x in lista if x.isdigit()))
    except ValueError:
        # Si hay valores no numéricos, se ignoran en la secuencia
        numeros = sorted(set(int(x) for x in lista if x.strip().isdigit()))
    faltantes = []
    if numeros:
        for i in range(numeros[0], numeros[-1]):
            if i not in numeros:
                faltantes.append(i)
    return faltantes

def main():
    parser = argparse.ArgumentParser(
        description=(
            "Compara dos archivos Excel: detecta faltantes, duplicados y huecos en la secuencia numérica."
        )
    )
    parser.add_argument("archivo_a", help="Ruta del archivo A (columna 'z30-doc-number')")
    parser.add_argument("archivo_b", help="Ruta del archivo B (columna 'Número de registro')")
    parser.add_argument("-o", "--output", default="resultado_comparacion", help="Prefijo de archivos de salida")

    args = parser.parse_args()

    try:
        df_a = pd.read_excel(args.archivo_a, dtype=str)
        df_b = pd.read_excel(args.archivo_b, dtype=str)
    except Exception as e:
        print(f"❌ Error al leer los archivos: {e}")
        sys.exit(1)

    # Validar columnas
    if "z30-doc-number" not in df_a.columns:
        print("❌ El archivo A no contiene la columna 'z30-doc-number'.")
        sys.exit(1)
    if "Número de registro" not in df_b.columns:
        print("❌ El archivo B no contiene la columna 'Número de registro'.")
        sys.exit(1)

    # Normalizar y limpiar
    df_a["z30-doc-number"] = df_a["z30-doc-number"].astype(str).str.strip()
    df_b["Número de registro"] = df_b["Número de registro"].astype(str).str.strip()

    # Eliminar vacíos
    df_a = df_a[df_a["z30-doc-number"].notna() & (df_a["z30-doc-number"] != "")]
    df_b = df_b[df_b["Número de registro"].notna() & (df_b["Número de registro"] != "")]

    # Totales
    total_a = len(df_a)
    total_b = len(df_b)

    # Duplicados
    duplicados_a = df_a[df_a.duplicated(subset=["z30-doc-number"], keep=False)]
    duplicados_b = df_b[df_b.duplicated(subset=["Número de registro"], keep=False)]

    # Comparación A ↔ B
    set_a = set(df_a["z30-doc-number"])
    set_b = set(df_b["Número de registro"])

    faltantes_en_b = sorted(list(set_a - set_b))
    extras_en_b = sorted(list(set_b - set_a))

    # Validar secuencia numérica
    faltantes_seq_a = detectar_huecos(list(df_a["z30-doc-number"]))
    faltantes_seq_b = detectar_huecos(list(df_b["Número de registro"]))

    # Comparar huecos entre A y B
    faltantes_comunes = sorted(list(set(faltantes_seq_a) & set(faltantes_seq_b)))
    faltantes_diferentes = sorted(list(set(faltantes_seq_a) ^ set(faltantes_seq_b)))

    # Guardar resultados
    base = args.output

    with open(f"{base}_faltantes_en_b.txt", "w", encoding="utf-8") as f:
        f.writelines(f"{x}\n" for x in faltantes_en_b) if faltantes_en_b else f.write("No se encontraron faltantes en B.\n")

    with open(f"{base}_extras_en_b.txt", "w", encoding="utf-8") as f:
        f.writelines(f"{x}\n" for x in extras_en_b) if extras_en_b else f.write("No se encontraron registros adicionales en B.\n")

    if not duplicados_a.empty:
        duplicados_a.to_excel(f"{base}_duplicados_en_a.xlsx", index=False)
    if not duplicados_b.empty:
        duplicados_b.to_excel(f"{base}_duplicados_en_b.xlsx", index=False)

    # Guardar huecos de secuencia
    with open(f"{base}_huecos_secuencia_a.txt", "w", encoding="utf-8") as f:
        if faltantes_seq_a:
            for val in faltantes_seq_a:
                f.write(str(val) + "\n")
        else:
            f.write("Secuencia completa en A.\n")

    with open(f"{base}_huecos_secuencia_b.txt", "w", encoding="utf-8") as f:
        if faltantes_seq_b:
            for val in faltantes_seq_b:
                f.write(str(val) + "\n")
        else:
            f.write("Secuencia completa en B.\n")

    with open(f"{base}_comparacion_huecos.txt", "w", encoding="utf-8") as f:
        f.write("Huecos comunes en A y B:\n")
        if faltantes_comunes:
            for val in faltantes_comunes:
                f.write(str(val) + "\n")
        else:
            f.write("Ninguno.\n")

        f.write("\nHuecos diferentes entre A y B:\n")
        if faltantes_diferentes:
            for val in faltantes_diferentes:
                f.write(str(val) + "\n")
        else:
            f.write("Ninguno.\n")

    # Resumen en consola
    print("\n📊 RESUMEN DE COMPARACIÓN")
    print(f"🔹 Total registros en A: {total_a}")
    print(f"🔹 Total registros en B: {total_b}\n")

    print(f"⚠️ Registros de A que no están en B: {len(faltantes_en_b)}")
    print(f"⚠️ Registros de B que no están en A: {len(extras_en_b)}")
    print(f"⚠️ Registros duplicados en A: {len(duplicados_a)}")
    print(f"⚠️ Registros duplicados en B: {len(duplicados_b)}")
    print(f"⚠️ Huecos en secuencia de A: {len(faltantes_seq_a)}")
    print(f"⚠️ Huecos en secuencia de B: {len(faltantes_seq_b)}")
    print(f"🔍 Huecos comunes: {len(faltantes_comunes)}")
    print(f"🔍 Huecos diferentes: {len(faltantes_diferentes)}\n")

    print("📁 Archivos generados:")
    print(f"   - {base}_faltantes_en_b.txt")
    print(f"   - {base}_extras_en_b.txt")
    print(f"   - {base}_huecos_secuencia_a.txt")
    print(f"   - {base}_huecos_secuencia_b.txt")
    print(f"   - {base}_comparacion_huecos.txt")
    if not duplicados_a.empty:
        print(f"   - {base}_duplicados_en_a.xlsx")
    if not duplicados_b.empty:
        print(f"   - {base}_duplicados_en_b.xlsx")

if __name__ == "__main__":
    main()
