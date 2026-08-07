import requests
from bs4 import BeautifulSoup
import time
import json
import urllib3
from urllib.parse import urlparse, parse_qs
from rich import print

# Evitar warning por verify=False
urllib3.disable_warnings(urllib3.exceptions.InsecureRequestWarning)

enlaces4check = []
colecciones_en_linea = []

def index_request():
    url = "https://catarina.udlap.mx/xmLibris/projects/covarrubias/browse/collections.jsp"
    headers = {"User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64)"}
    respuesta = requests.get(url, headers=headers, verify=False)
    soup = BeautifulSoup(respuesta.text, "html.parser")

    container_collections = soup.find(id="Intro")
    enlaces = container_collections.find_all('a')
    url_base = "https://catarina.udlap.mx/xmLibris/projects/covarrubias/browse/"

    for a in enlaces:
        parseURL = url_base + a['href']
        enlaces4check.append(parseURL)

# Llamar a la función para llenar enlaces4check
index_request()

# Recorrer cada enlace para extraer colecciones
for url in enlaces4check:
    res = requests.get(url, verify=False)
    soup = BeautifulSoup(res.text, "html.parser")
    
    # Nombre de la colección
    container = soup.find(id="Intro")
    collection_name_tag = container.find('h3')
    if collection_name_tag:
        collection_name = collection_name_tag.text.strip()
    else:
        collection_name = "Sin nombre"
    
    # Elementos de la colección
    items_row = soup.find_all('div', id='itemsRow')

    items = []

    url_root = "https://catarina.udlap.mx/xmLibris/projects/covarrubias/browse/"

    for row in items_row:  # aquí recorres cada div con id='itemsRow'
        p = row.find('p', class_='col3')  # dentro del div busca el título
        a = p.find('a') if p else None
        enlace = urlparse(url_root + a['href']) if a else None
        parametros = parse_qs(enlace.query) if enlace else {}
        nombre_archivo = parametros.get('key', [''])[0]  # Obtener el valor del parámetro 'key'
        if nombre_archivo:
            items.append(nombre_archivo)

    
    # Guardar en lista de colecciones
    colecciones_en_linea.append({
        "name": collection_name,
        "items": items
    })
    
    # Pausa para no saturar el servidor
    time.sleep(0.05)

# Convertir a JSON y mostrar
    with open("amc_publicadas.json", "w", encoding="utf-8") as x:
        json.dump(colecciones_en_linea, x, indent=4, ensure_ascii=False)

print("Done")