import sys
from PyPDF2 import PdfReader, PdfWriter
from pathlib import Path


def rotar_pdf(ruta_pdf, grados=90):
    ruta = Path(ruta_pdf)

    if not ruta.exists():
        print(f"❌ El archivo no existe: {ruta}")
        sys.exit(1)

    reader = PdfReader(ruta)
    writer = PdfWriter()

    for page in reader.pages:
        page.rotate(grados)
        writer.add_page(page)

    salida = ruta.with_name(f"{ruta.stem}_rotado{ruta.suffix}")

    with open(salida, "wb") as f:
        writer.write(f)

    print(f"✅ PDF rotado correctamente: {salida}")


if __name__ == "__main__":
    if len(sys.argv) < 2:
        print("Uso: python rotar_pdf.py archivo.pdf [grados]")
        sys.exit(1)

    archivo = sys.argv[1]
    grados = int(sys.argv[2]) if len(sys.argv) > 2 else 180

    rotar_pdf(archivo, grados)
