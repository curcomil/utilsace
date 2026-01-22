import os
from PIL import Image, ImageEnhance

# === CONFIGURACIÓN ===
CARPETA_IMAGENES = "/imagenes_originales"   # Ruta a la carpeta con las imágenes
SALIDA_PDF = "resultado.pdf"               # Nombre del PDF final
BRILLO_FACTOR = 1.2                        # 1.0 = sin cambio, >1 = más brillo
CONTRASTE_FACTOR = 1.3                     # 1.0 = sin cambio, >1 = más contraste
# =====================

def mejorar_imagen(imagen_path):
    """Aplica brillo y contraste a una imagen y la devuelve en modo RGB"""
    img = Image.open(imagen_path).convert("RGB")

    # Ajustar brillo
    enhancer_brightness = ImageEnhance.Brightness(img)
    img = enhancer_brightness.enhance(BRILLO_FACTOR)

    # Ajustar contraste
    enhancer_contrast = ImageEnhance.Contrast(img)
    img = enhancer_contrast.enhance(CONTRASTE_FACTOR)

    return img

def generar_pdf_desde_carpeta(carpeta, salida_pdf):
    """Procesa todas las imágenes JPEG en la carpeta y genera un PDF"""
    imagenes_procesadas = []

    for archivo in sorted(os.listdir(carpeta)):
        if archivo.lower().endswith((".jpg", ".jpeg")):
            ruta = os.path.join(carpeta, archivo)
            print(f"Procesando: {archivo} ...")
            img = mejorar_imagen(ruta)
            imagenes_procesadas.append(img)

    if not imagenes_procesadas:
        print("No se encontraron imágenes .jpg o .jpeg en la carpeta.")
        return

    # Guardar como PDF
    primera, *resto = imagenes_procesadas
    primera.save(salida_pdf, save_all=True, append_images=resto)
    print(f"\n✅ PDF generado exitosamente: {salida_pdf}")

if __name__ == "__main__":
    generar_pdf_desde_carpeta(CARPETA_IMAGENES, SALIDA_PDF)
