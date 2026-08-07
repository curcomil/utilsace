"""
retry_mets.py — Reintenta archivos faltantes de un METS AIP ya generado.

Reutiliza los archivos que ya están en el tar.gz y solo re-descarga
(o re-lee desde disco) los que fallaron en la corrida original.

Uso:
    python retry_mets.py --set <setspec> [--repo acervo|tesis] [--api-dir <ruta>]

Argumentos:
    --set      setspec de la colección (igual que en /mets/run?set=...)
    --repo     repositorio MongoDB: acervo (default) o tesis
    --api-dir  ruta al directorio raíz de la API
               (si se omite, se busca automáticamente subiendo desde este script)

Requisitos:
    - El tar.gz y el _issues.json generados por /mets/run deben existir
    - Las variables de entorno de la API deben estar disponibles (lee el .env)
"""

import argparse
import hashlib
import io
import json
import os
import sys
import tarfile
import zipfile
from pathlib import Path


_REPO_COLLECTIONS = {
    "acervo": ("items", "estructura"),
    "tesis": ("items_tesis", "estructura_tesis"),
}


def _find_api_dir(hint: str | None) -> Path:
    if hint:
        p = Path(hint)
        if not p.exists():
            raise RuntimeError(f"--api-dir no existe: {p}")
        return p
    for candidate in [
        Path(__file__).parent,
        Path(__file__).parent.parent,
        Path(__file__).parent.parent.parent,
    ]:
        if (candidate / "utils" / "mets_packager.py").exists():
            return candidate
    raise RuntimeError(
        "No se encontró el directorio de la API.\n"
        "Usa --api-dir para especificarlo explícitamente."
    )


def _noop_issue(*_):
    pass


def _retry_file(issue: dict) -> tuple[str, bytes | None, str, int]:
    """Descarga o lee un archivo faltante. Devuelve (file_name, data, md5, size)."""
    url = issue.get("url", "")
    file_name = issue["file_name"]

    if not url or url in ("(vacía)",):
        print(f"      ⏭ sin URL/ruta: {file_name}")
        return file_name, None, "", 0

    if url.startswith("http"):
        from utils.mets_downloader import download_file
        try:
            data, md5, size = download_file(url)
            return file_name, data, md5, size
        except Exception as e:
            print(f"      ✗ {file_name}: {e}")
            return file_name, None, "", 0
    else:
        try:
            data = Path(url).read_bytes()
            md5 = hashlib.md5(data).hexdigest()
            return file_name, data, md5, len(data)
        except Exception as e:
            print(f"      ✗ {file_name}: {e}")
            return file_name, None, "", 0


def main():
    parser = argparse.ArgumentParser(
        description="Reintenta archivos faltantes de un METS AIP ya generado"
    )
    parser.add_argument("--set", required=True, dest="set_spec", help="setspec de la colección")
    parser.add_argument("--repo", default="acervo", choices=list(_REPO_COLLECTIONS))
    parser.add_argument("--api-dir", default=None, dest="api_dir", help="Ruta al root de la API")
    args = parser.parse_args()

    # ── Setup de imports desde la API ─────────────────────────────────────────
    api_dir = _find_api_dir(args.api_dir)
    sys.path.insert(0, str(api_dir))

    from dotenv import load_dotenv
    load_dotenv(api_dir / ".env")

    from db.connection_OAI import MongoDBConnection_OAI
    from utils.mets_ids import assign_handle_ids
    from utils.mets_packager import pack_item_zip
    from utils.mets_report import write_issues_json

    items_col, estructura_col = _REPO_COLLECTIONS[args.repo]

    # ── Localizar archivos de salida ───────────────────────────────────────────
    output_dir = Path(os.getenv("METS_OUTPUT_DIR", "output"))
    clean_set_spec = args.set_spec.replace(":", "_")
    out_dir = output_dir / clean_set_spec
    tar_path = out_dir / f"{clean_set_spec}.tar.gz"
    json_path = out_dir / f"{clean_set_spec}_issues.json"

    if not tar_path.exists():
        print(f"❌ tar.gz no encontrado: {tar_path}")
        sys.exit(1)
    if not json_path.exists():
        print(f"❌ _issues.json no encontrado: {json_path}")
        print("   Asegúrate de que la corrida original fue con la versión actual de la API.")
        sys.exit(1)

    with open(json_path, encoding="utf-8") as f:
        issues_data = json.load(f)

    file_issues: list[dict] = issues_data.get("file_issues", [])
    item_issues: list[dict] = issues_data.get("item_issues", [])

    if not file_issues:
        print("✅ No hay archivos faltantes en el informe. Nada que reintentar.")
        sys.exit(0)

    by_zip: dict[str, list[dict]] = {}
    for issue in file_issues:
        by_zip.setdefault(issue["zip"], []).append(issue)

    print(f"\n{'='*60}")
    print(f"  Retry METS AIP : {args.set_spec}")
    print(f"  Items afectados: {len(by_zip)}")
    print(f"  Archivos falt. : {len(file_issues)}")
    print(f"  API dir        : {api_dir}")
    print(f"{'='*60}\n")

    # ── Cargar tar.gz completo en memoria ─────────────────────────────────────
    print("  📦 Cargando tar.gz en memoria...", end=" ", flush=True)
    with tarfile.open(tar_path, "r:gz") as tar:
        tar_contents: dict[str, bytes] = {}
        for member in tar.getmembers():
            fobj = tar.extractfile(member)
            if fobj:
                tar_contents[member.name] = fobj.read()
    print(f"✓ ({len(tar_contents)} zips)")

    repo_estructura = MongoDBConnection_OAI(estructura_col)
    repo_items = MongoDBConnection_OAI(items_col)

    resueltos: list[dict] = []
    pendientes: list[dict] = []

    for zip_name, missing_list in by_zip.items():
        internal_id = missing_list[0]["internal_id"]
        titulo = missing_list[0]["titulo"]

        print(f"\n  📄 {titulo[:55]}")
        print(f"     id={internal_id} | {len(missing_list)} archivo(s) faltante(s)")

        # Re-fetch del record MongoDB
        record = repo_items.collection.find_one({"internal_id": internal_id}, {"_id": 0})
        if not record:
            print(f"     ⚠ Record no encontrado en MongoDB — se omite")
            pendientes.extend(missing_list)
            continue

        # Obtener col_id para este item
        col_name = record.get("coleccion", "")
        col_structure = repo_estructura.collection.find_one(
            {"coleccion.name_collection": col_name}, {"_id": 0}
        )
        if col_structure:
            _, sub_ids = assign_handle_ids(col_structure)
            col_id = sub_ids.get(record.get("subcoleccion", ""), record.get("subcoleccion", ""))
        else:
            col_id = record.get("subcoleccion", "sin_subcoleccion")
            print(f"     ⚠ Estructura no encontrada para '{col_name}', usando col_id='{col_id}'")

        # Extraer archivos ya existentes del zip actual
        file_data: dict[str, tuple] = {}
        existing_zip_bytes = tar_contents.get(zip_name)
        if existing_zip_bytes:
            with zipfile.ZipFile(io.BytesIO(existing_zip_bytes)) as zf:
                for name in zf.namelist():
                    if name != "mets.xml":
                        data = zf.read(name)
                        md5 = hashlib.md5(data).hexdigest()
                        file_data[name] = (data, md5, len(data))
            print(f"     ✓ {len(file_data)} archivo(s) existente(s) recuperados del zip")
        else:
            print(f"     ⚠ ZIP no encontrado en el tar — se construirá desde cero")

        # Reintentar solo los archivos faltantes
        for issue in missing_list:
            fn, data, md5, size = _retry_file(issue)
            file_data[fn] = (data, md5, size)
            if data is not None:
                print(f"      ✓ {fn}")
                resueltos.append(issue)
            else:
                pendientes.append(issue)

        # Reconstruir item zip con todos los archivos (existentes + nuevos)
        new_zip = pack_item_zip(record, internal_id, col_id, file_data)
        tar_contents[zip_name] = new_zip

    # ── Backup + reempaquetar tar.gz ──────────────────────────────────────────
    backup_path = Path(str(tar_path) + ".bak")
    tar_path.rename(backup_path)
    print(f"\n  💾 Backup: {backup_path.name}")
    print(f"  📦 Reempaquetando tar.gz...", end=" ", flush=True)

    with tarfile.open(tar_path, "w:gz") as tar:
        for name, data in tar_contents.items():
            info = tarfile.TarInfo(name=name)
            info.size = len(data)
            tar.addfile(info, io.BytesIO(data))

    tar_mb = tar_path.stat().st_size / (1024 * 1024)
    print(f"✓ ({tar_mb:.1f} MB)")

    # ── Actualizar issues JSON ─────────────────────────────────────────────────
    remaining = [
        {**iss, "level": "FILE"} for iss in pendientes
    ] + [
        {**iss, "level": "ITEM"} for iss in item_issues
    ]
    write_issues_json(str(json_path), args.set_spec, remaining)

    print(f"\n{'='*60}")
    print(f"  ✅ Archivos resueltos : {len(resueltos)}")
    if pendientes:
        print(f"  ⚠  Aún faltantes     : {len(pendientes)}")
    else:
        print(f"  ✅ Todos los archivos recuperados")
    print(f"  📄 tar.gz  : {tar_path}")
    print(f"  📋 issues  : {json_path}")
    print(f"{'='*60}\n")


if __name__ == "__main__":
    main()
