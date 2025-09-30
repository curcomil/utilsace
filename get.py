import requests
from bs4 import BeautifulSoup
from urllib.parse import urljoin

# Página base
url_base = "https://catarina.udlap.mx/"

# Lista para guardar rutas encontradas
archivos_encontrados = set()

def buscar_enlaces(url):
    try:
        response = requests.get(url, timeout=10, verify=False)
        if response.status_code != 200:
            print(f"❌ No se pudo acceder a {url}")
            return
        soup = BeautifulSoup(response.text, "html.parser")

        # Buscar enlaces a imágenes y PDFs
        for tag in soup.find_all(["img", "a"]):
            src = tag.get("src") or tag.get("href")
            if src:
                src = urljoin(url, src)
                if any(src.lower().endswith(ext) for ext in ['.jpg', '.jpeg', '.png', '.pdf', '.doc', '.ppt']):
                    archivos_encontrados.add(src)
    except Exception as e:
        print(f"Error con {url}: {e}")

# URLs que querés recorrer (del sitemap o manual)
urls_a_recorrer = [
    url_base,
    urljoin(url_base, "xmLibris/"),
    urljoin(url_base, "u_dl_a/acervos/"),
    urljoin(url_base, "u_dl_a/")
    
    # Podés agregar más desde el sitemap
]

# Recorrerlas
for u in urls_a_recorrer:
    buscar_enlaces(u)

# Guardar resultados
with open("archivos_web.txt", "w", encoding="utf-8") as f:
    for ruta in sorted(archivos_encontrados):
        f.write(ruta + "\n")

print(f"✅ {len(archivos_encontrados)} archivos referenciados encontrados.")

