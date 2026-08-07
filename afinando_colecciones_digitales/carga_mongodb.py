from pymongo.mongo_client import MongoClient
from pymongo.server_api import ServerApi
from pathlib import Path
import json

uri = "mongodb+srv://curcomil:acab1312@data.ewee0ue.mongodb.net/?appName=Data"

# Create a new client and connect to the server
client = MongoClient(uri, server_api=ServerApi("1"))
db = client["OAI"]
collection = db["items"]

# Send a ping to confirm a successful connection
try:
    client.admin.command("ping")
    print("Pinged your deployment. You successfully connected to MongoDB!")

    archivos = list(Path(r"./colecciones/telegramas/items").glob("*.json"))
    print(f"📂 Se encontraron {len(archivos)} archivos para subir.")

    for archivo in archivos:
        try:
            # 1. Leer el archivo JSON
            with archivo.open(encoding="utf-8") as f:
                datos = json.load(f)

            # 2. Subir a MongoDB
            # Usamos 'internal_id' como llave única para no repetir documentos
            resultado = collection.update_one(
                {"internal_id": datos.get("internal_id")}, {"$set": datos}, upsert=True
            )

            # 3. Feedback visual
            if resultado.matched_count > 0:
                print(f"🔄 Actualizado: {archivo.name}")
            else:
                print(f"✨ Insertado: {archivo.name}")

        except Exception as e_file:
            print(f"❌ Error procesando {archivo.name}: {e_file}")

    print("\n🚀 Proceso de carga finalizado.")

except Exception as e:
    print(e)
