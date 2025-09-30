import sys
import fitz  # PyMuPDF
import unicodedata
import os

# Validar argumento
if len(sys.argv) < 2:
    print("Uso: python script.py archivo.pdf")
    sys.exit(1)

pdf_path = sys.argv[1]
print(f"Procesando: {pdf_path}")

try:
    doc = fitz.open(pdf_path)
    toc = doc.get_toc()

    def sin_acentos(texto):
        return ''.join(
            c for c in unicodedata.normalize('NFD', texto)
            if unicodedata.category(c) != 'Mn'
        )

    capitulos = []
    sub_contador = 0

    for nivel, titulo, pagina in toc:
        titulo = sin_acentos(titulo)

        if titulo.lower().startswith("capitulo"):
            partes = titulo.split()
            num_cap = partes[1].rstrip(":")
            capitulo = {
                "nombre": titulo,
                "numero": num_cap,
                "subcapitulos": []
            }
            capitulos.append(capitulo)
            sub_contador = 0  # reiniciar contador al iniciar un nuevo capítulo

        else:
            partes = titulo.split()
            if len(partes) > 0:
                num_posible = partes[0]
                num_cap_base = num_posible.split(".")[0].rstrip(":")
                sub_contador += 1
                titulo_limpio = " ".join(partes[1:])

                nuevo_sub = f"{num_cap_base}.{sub_contador} {titulo_limpio}"

                for cap in capitulos:
                    if cap["numero"] == num_cap_base:
                        cap["subcapitulos"].append(nuevo_sub)
                        break

    # Crear el archivo doc.txt en la ruta actual
    output_path = os.path.join(os.getcwd(), "toc.txt")
    with open(output_path, "w", encoding="utf-8") as f:
        for cap in capitulos:
            f.write(f"{cap['nombre']}\n")
            for sub in cap["subcapitulos"]:
                f.write(f"{sub}\n")

    print(f"✅ Índice generado correctamente en: {output_path}")

except Exception as e:
    print(f"❌ Error al procesar el PDF: {e}")



