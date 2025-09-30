import requests

base_url = "https://catarina.udlap.mx/tales/"
palabras = [
    "login.php", "admin.php", "index.php", "integracion.php",
    "test.html", "usuarios.csv", "panel.php", "acceso.html"
]

for palabra in palabras:
    url = base_url + palabra
    try:
        r = requests.get(url, verify=False)
        if r.status_code == 200:
            print(f"✅ {url} existe.")
        elif r.status_code == 403:
            print(f"🔒 {url} existe pero está prohibido (403).")
        elif r.status_code == 500:
            print(f"💥 {url} explota (500).")
        else:
            print(f"❌ {url} no existe ({r.status_code})")
    except:
        print(f"⚠️ Error al intentar acceder a {url}")
