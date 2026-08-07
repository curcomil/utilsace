"""
Estoy creando este script para verificar el listado de todos los registros
que hizo Diego
"""

import pandas as pd
from pathlib import Path
import sys
import zipfile
import xml.etree.ElementTree as ET

ruta = Path(r"C:\Users\26193\Desktop\Mets\amc")

NS = {
    "mets": "http://www.loc.gov/METS/",
    "dim": "http://www.dspace.org/xmlns/dspace/dim",
    "mods": "http://www.loc.gov/mods/v3",
    "xlink": "http://www.w3.org/1999/xlink",
}


def main():
    colecciones = []
    for zip_path in ruta.glob("*.zip"):
        if zip_path.name.startswith("COLLECTION@"):
            print(f"Procesando {zip_path.name}...")
            with zipfile.ZipFile(zip_path, "r") as zf:
                names = zf.namelist()
                mets_name = next(
                    (n for n in names if n.lower().endswith("mets.xml")), None
                )
                if mets_name is None:
                    print(f"  [!] No se encontró un archivo METS en {zip_path.name}")
                    continue
                with zf.open(mets_name) as f:
                    root = ET.parse(f).getroot()
                    title = None
                    for field in root.findall(
                        ".//dim:dim[@dspaceType='COLLECTION']/dim:field", NS
                    ):
                        if field.get("element") == "title":
                            title = field.text
                            break
                    colecciones.append((zip_path.name, title))
                    print(f"  Título de la colección: {title}")
