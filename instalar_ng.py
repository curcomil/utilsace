import os
import urllib.request
import zipfile
import subprocess

# Configuración
destino = r"E:\nssm"
zip_path = os.path.join(destino, "nssm.zip")
url = "https://nssm.cc/release/nssm-2.24.zip"
nginx_exe = r"C:\codex\sw\nginx\nginx.exe"
nginx_dir = r"C:\codex\sw\nginx"
service_name = "Nginx"

# Crear carpeta destino
os.makedirs(destino, exist_ok=True)

# Descargar NSSM
print("📥 Descargando NSSM...")
urllib.request.urlretrieve(url, zip_path)

# Extraer NSSM
print("📦 Extrayendo NSSM...")
with zipfile.ZipFile(zip_path, 'r') as zip_ref:
    zip_ref.extractall(destino)

# Ruta al ejecutable NSSM (64 bits)
nssm_exe = os.path.join(destino, "nssm-2.24", "win64", "nssm.exe")

# Instalar servicio con NSSM
print("⚙️ Instalando servicio Nginx...")
subprocess.run([nssm_exe, "install", service_name, nginx_exe])

# Configurar directorio de trabajo
subprocess.run([nssm_exe, "set", service_name, "AppDirectory", nginx_dir])

# Configurar inicio automático
subprocess.run([nssm_exe, "set", service_name, "Start", "SERVICE_AUTO_START"])


print("✅ Nginx instalado como servicio y configurado para iniciar automáticamente.")
print("Puedes gestionar el servicio con 'nssm.exe' en la carpeta:", destino)
