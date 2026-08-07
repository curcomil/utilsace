import sys
import zipfile
import xml.etree.ElementTree as ET
from pathlib import Path
from rich import print
from rich.console import Console

console = Console()

ZIPS_DIR = Path("amc_mets")
REPORTE_PATH = Path("reporte_mets_colecciones.txt")

NS = {
    "mets": "http://www.loc.gov/METS/",
    "dim":  "http://www.dspace.org/xmlns/dspace/dim",
    "mods": "http://www.loc.gov/mods/v3",
    "xlink": "http://www.w3.org/1999/xlink",
}


# ------------------------------------------------------------------
# Helpers XML
# ------------------------------------------------------------------

def parse_xml_from_zip(zip_path: Path) -> ET.Element | None:
    try:
        with zipfile.ZipFile(zip_path, "r") as zf:
            names = zf.namelist()
            mets_name = next((n for n in names if n.lower().endswith("mets.xml")), None)
            if mets_name is None:
                return None
            with zf.open(mets_name) as f:
                return ET.parse(f).getroot()
    except Exception as e:
        console.print(f"[red]Error abriendo {zip_path.name}: {e}")
        return None


def handle_from_href(href: str) -> str:
    """'9999/17709342575962891' → '17709342575962891'"""
    return href.split("9999/")[-1]


def handle_from_item_filename(stem: str) -> str:
    """'ITEM@9999-17709342575962891' → '17709342575962891'"""
    return stem.split("9999-")[-1]


# ------------------------------------------------------------------
# Parseo COLLECTION
# ------------------------------------------------------------------

def parse_collection(zip_path: Path) -> dict | None:
    root = parse_xml_from_zip(zip_path)
    if root is None:
        return None

    # Título de la colección
    title = None
    for field in root.findall(".//dim:dim[@dspaceType='COLLECTION']/dim:field", NS):
        if field.get("mdschema") == "dc" and field.get("element") == "title":
            title = (field.text or "").strip()
            break

    # Items referenciados (primer structMap LOGICAL con DSpace ITEM divs)
    item_handles = []
    for mptr in root.findall(".//mets:div[@TYPE='DSpace ITEM']/mets:mptr[@LOCTYPE='HANDLE']", NS):
        href = mptr.get("{http://www.w3.org/1999/xlink}href", "")
        if href:
            item_handles.append(handle_from_href(href))

    return {
        "zip": zip_path.name,
        "title": title or f"[sin título] {zip_path.stem}",
        "item_handles": item_handles,
    }


# ------------------------------------------------------------------
# Parseo ITEM
# ------------------------------------------------------------------

def parse_item(zip_path: Path) -> dict | None:
    root = parse_xml_from_zip(zip_path)
    if root is None:
        return None

    handle = handle_from_item_filename(zip_path.stem)

    # Título del ítem (en el bloque DIM dspaceType=ITEM)
    title = None
    for field in root.findall(".//dim:dim[@dspaceType='ITEM']/dim:field", NS):
        if field.get("mdschema") == "dc" and field.get("element") == "title":
            title = (field.text or "").strip()
            break

    # Colección declarada por el ítem (mods:titleInfo type="alternative")
    declared_collection = None
    for ti in root.findall(".//mods:titleInfo[@type='alternative']", NS):
        t = ti.find("mods:title", NS)
        if t is not None and t.text:
            declared_collection = t.text.strip()
            break

    return {
        "zip": zip_path.name,
        "handle": handle,
        "title": title or f"[sin título] {handle}",
        "declared_collection": declared_collection,
    }


# ------------------------------------------------------------------
# Auditoría principal
# ------------------------------------------------------------------

def auditar(zips_dir: Path):
    collections: list[dict] = []
    items: dict[str, dict] = {}  # handle → item data
    inconsistencias: list[str] = []

    console.print(f"\n[cyan]Escaneando {zips_dir} ...")

    all_zips = sorted(zips_dir.glob("*.zip"))
    col_zips  = [z for z in all_zips if z.name.startswith("COLLECTION")]
    item_zips = [z for z in all_zips if z.name.startswith("ITEM")]

    console.print(f"  COLLECTIONs encontradas : [bold]{len(col_zips)}[/bold]")
    console.print(f"  ITEMs encontrados       : [bold]{len(item_zips)}[/bold]")

    # -- Parsear ITEMs primero (necesarios para la validación cruzada) --
    console.print("\n[cyan]Procesando ITEMs ...")
    for z in item_zips:
        data = parse_item(z)
        if data:
            items[data["handle"]] = data
        else:
            inconsistencias.append(f"[ITEM] No se pudo leer mets.xml en: {z.name}")

    # -- Parsear COLLECTIONs --
    console.print("[cyan]Procesando COLLECTIONs ...")
    for z in col_zips:
        data = parse_collection(z)
        if data:
            collections.append(data)
        else:
            inconsistencias.append(f"[COLLECTION] No se pudo leer mets.xml en: {z.name}")

    # -- Validación cruzada --
    console.print("[cyan]Validando referencias cruzadas ...")

    # Mapa handle → título de colección (para validar lo que declara el ítem)
    handle_to_col_title: dict[str, str] = {}
    item_handles_referenced: set[str] = set()

    for col in collections:
        for h in col["item_handles"]:
            handle_to_col_title[h] = col["title"]
            item_handles_referenced.add(h)

            if h not in items:
                inconsistencias.append(
                    f"[REFERENCIA ROTA] COLLECTION '{col['title']}' referencia ITEM '{h}' "
                    f"pero no existe el archivo ITEM@9999-{h}.zip"
                )

    # ITEMs no referenciados por ninguna colección
    for h, item in items.items():
        if h not in item_handles_referenced:
            inconsistencias.append(
                f"[ÍTEM HUÉRFANO] ITEM '{item['title']}' (handle {h}) "
                f"no está referenciado por ninguna COLLECTION"
            )

    # Verificar que el ítem declare la colección correcta
    for h, item in items.items():
        expected_col = handle_to_col_title.get(h)
        if expected_col is None:
            continue  # ya reportado como huérfano
        declared = item["declared_collection"]
        if declared is None:
            inconsistencias.append(
                f"[COLECCIÓN NO DECLARADA] ITEM '{item['title']}' (handle {h}) "
                f"no tiene <mods:titleInfo type='alternative'> en su mets.xml"
            )
        elif declared != expected_col:
            inconsistencias.append(
                f"[COLECCIÓN INCORRECTA] ITEM '{item['title']}' (handle {h}) "
                f"declara colección '{declared}' pero pertenece a '{expected_col}'"
            )

    return collections, items, inconsistencias


# ------------------------------------------------------------------
# Generación de reporte
# ------------------------------------------------------------------

def generar_reporte(
    collections: list[dict],
    items: dict[str, dict],
    inconsistencias: list[str],
    output: Path,
):
    total_items_referenciados = sum(len(c["item_handles"]) for c in collections)

    with open(output, "w", encoding="utf-8") as f:

        def w(line=""):
            f.write(line + "\n")

        w("=" * 70)
        w("REPORTE DE AUDITORÍA METS — COLECCIONES E ÍTEMS")
        w("=" * 70)
        w()

        # ---- Resumen global ----
        w("RESUMEN GLOBAL")
        w("-" * 40)
        w(f"  Total de COLLECTIONs   : {len(collections)}")
        w(f"  Total de ITEMs (zips)  : {len(items)}")
        w(f"  Total de ítems         : {total_items_referenciados}")
        w(f"    referenciados en COLLECTIONs")
        w()

        # ---- Ítems por colección ----
        w("ÍTEMS POR COLECCIÓN")
        w("-" * 40)
        for col in sorted(collections, key=lambda c: c["title"]):
            w(f"  [{len(col['item_handles']):>4}]  {col['title']}")
        w()

        # ---- Inconsistencias ----
        w("INCONSISTENCIAS DETECTADAS")
        w("-" * 40)
        if inconsistencias:
            for inc in inconsistencias:
                w(f"  • {inc}")
        else:
            w("  (ninguna)")
        w()

        # ---- Detalle por colección ----
        w("=" * 70)
        w("DETALLE DE ÍTEMS POR COLECCIÓN")
        w("=" * 70)

        for col in sorted(collections, key=lambda c: c["title"]):
            w()
            w(f"COLLECTION: {col['title']}")
            w(f"  Archivo : {col['zip']}")
            w(f"  Ítems   : {len(col['item_handles'])}")
            w("  " + "-" * 50)
            for h in col["item_handles"]:
                item = items.get(h)
                if item:
                    w(f"    • {item['title']}")
                else:
                    w(f"    • [FALTANTE] handle {h}")
            w()

    console.print(f"\n[green]Reporte generado: {output}")


# ------------------------------------------------------------------
# MAIN
# ------------------------------------------------------------------

if __name__ == "__main__":
    zips_dir = Path(sys.argv[1]) if len(sys.argv) > 1 else ZIPS_DIR

    if not zips_dir.exists():
        console.print(f"[red]Directorio no encontrado: {zips_dir}")
        sys.exit(1)

    collections, items, inconsistencias = auditar(zips_dir)
    generar_reporte(collections, items, inconsistencias, REPORTE_PATH)

    if inconsistencias:
        console.print(f"[yellow]Inconsistencias detectadas: {len(inconsistencias)}")
    else:
        console.print("[green]Sin inconsistencias.")
