#!/usr/bin/env python3
# -*- coding: utf-8 -*-

r"""
Mantiene una carpeta por debajo de un tope de tamaño.
Estrategia:
  1) Borra archivos de tamaño 0.
  2) Elimina archivos desde el más antiguo hasta cumplir el tope.

Uso:
  python ximg_keepunder_200gb.py --dir "D:\\colecciones_digitales\\sw\\tomcat\\webapps\\ximg\\search_results" --cap-gb 200 --log "D:\\scripts\\logs\\Depurador_busqueda.log"
"""

import argparse
import os
import time
from datetime import datetime
from typing import Iterator, Tuple, List, Optional

# ---------- Utilidades de progreso ----------
class Spinner:
    def __init__(self, label: str, enabled: bool = True):
        self.label = label
        self.enabled = enabled
        self._chars = "|/-\\"
        self._i = 0
        self._count = 0
        self._last = 0.0

    def update(self, n: int = 1):
        if not self.enabled:
            return
        self._count += n
        now = time.time()
        if now - self._last >= 0.1:  # ~10 FPS
            ch = self._chars[self._i % len(self._chars)]
            msg = f"\r{self.label} {ch}  ({self._count:,} archivos)"
            print(msg, end="", flush=True)
            self._i += 1
            self._last = now

    def done(self):
        if not self.enabled:
            return
        msg = f"\r{self.label} [OK] ({self._count:,} archivos)"
        print(msg + " " * max(0, 80 - len(msg)))

def print_bar(label: str, done: int, total: int, enabled: bool = True):
    if not enabled:
        return
    total = max(total, 1)
    width = 40
    filled = int(done * width / total)
    bar = "#" * filled + "." * (width - filled)
    print(f"\r{label} [{bar}] {done}/{total}", end="", flush=True)

def human_size(nbytes: int) -> str:
    step = 1024.0
    units = ["B", "KB", "MB", "GB", "TB", "PB"]
    size = float(nbytes)
    for u in units:
        if size < step:
            return f"{size:,.2f} {u}"
        size /= step
    return f"{size:,.2f} EB"

def iter_files(root: str, spinner: Optional[Spinner] = None) -> Iterator[Tuple[str, int, float]]:
    """Rinde (path, size, mtime) recursivamente. Ignora enlaces simbólicos."""
    stack = [root]
    while stack:
        cur = stack.pop()
        try:
            with os.scandir(cur) as it:
                for entry in it:
                    try:
                        if entry.is_dir(follow_symlinks=False):
                            stack.append(entry.path)
                        elif entry.is_file(follow_symlinks=False):
                            stat = entry.stat(follow_symlinks=False)
                            if spinner:
                                spinner.update(1)
                            yield (entry.path, stat.st_size, stat.st_mtime)
                    except (PermissionError, FileNotFoundError, OSError):
                        continue
        except (PermissionError, FileNotFoundError, OSError):
            continue

def ensure_parent_dir(path: str) -> None:
    parent = os.path.dirname(path)
    if parent and not os.path.isdir(parent):
        os.makedirs(parent, exist_ok=True)

def main():
    parser = argparse.ArgumentParser(
        description="Depurador ximg: mantiene una carpeta por debajo de un tope (GB)."
    )
    parser.add_argument(
        "--dir", "-d",
        default=r"D:\colecciones_digitales\sw\tomcat\webapps\ximg\search_results",
        help="Carpeta a depurar (se recorre recursivamente)."
    )
    parser.add_argument(
        "--cap-gb", type=float, default=200.0,
        help="Tope en GB (default: 200)."
    )
    parser.add_argument(
        "--log",
        default=r"D:\scripts\logs\Depurador_busqueda.log",
        help="Ruta del archivo de log (append)."
    )
    parser.add_argument(
        "--dry-run", action="store_true",
        help="Sólo reporta lo que haría; no borra nada."
    )
    parser.add_argument(
        "--no-progress", action="store_true",
        help="Desactiva la barra de progreso/spinner."
    )
    args = parser.parse_args()

    show_progress = not args.no_progress
    target_dir = args.dir
    cap_bytes = int(args.cap_gb * (1024**3))
    log_path = args.log
    dry_run = args.dry_run

    start_ts = time.time()
    start_str = datetime.now().strftime("%Y-%m-%d %H:%M:%S")

    if not os.path.isdir(target_dir):
        raise SystemExit(f"No existe la ruta: {target_dir}")

    ensure_parent_dir(log_path)

    # ---------- Inventario inicial ----------
    scan_spinner = Spinner("Escaneando", enabled=show_progress)
    size_before = 0
    empties: List[str] = []
    nonempty: List[Tuple[float, str, int]] = []  # (mtime, path, size)

    for path, size, mtime in iter_files(target_dir, spinner=scan_spinner):
        size_before += size
        if size == 0:
            empties.append(path)
        else:
            nonempty.append((mtime, path, size))
    scan_spinner.done()

    deleted = 0
    freed_bytes = 0  # igual que en PS: no contamos liberados por vacíos

    # ---------- 1) Borrar archivos vacíos ----------
    if empties:
        for i, p in enumerate(empties, 1):
            if dry_run:
                deleted += 1
            else:
                try:
                    os.remove(p)
                    deleted += 1
                except (PermissionError, FileNotFoundError, OSError):
                    pass
            print_bar("Eliminando vacíos", i, len(empties), enabled=show_progress)
        if show_progress:
            print()

    # ---------- 2) Recalcular y aplicar tope ----------
    rescan_spinner = Spinner("Recalculando tamaño", enabled=show_progress)
    current_files: List[Tuple[float, str, int]] = []
    current_size = 0
    for path, size, mtime in iter_files(target_dir, spinner=rescan_spinner):
        if size > 0:
            current_files.append((mtime, path, size))
        current_size += size
    rescan_spinner.done()

    current_files.sort(key=lambda t: t[0])  # antiguos primero
    total_candidates = len(current_files)
    deleted_here = 0

    for idx, (mtime, path, size) in enumerate(current_files, 1):
        if current_size <= cap_bytes:
            break
        if dry_run:
            deleted += 1
            deleted_here += 1
            freed_bytes += size
            current_size -= size
        else:
            try:
                os.remove(path)
                deleted += 1
                deleted_here += 1
                freed_bytes += size
                current_size -= size
            except (PermissionError, FileNotFoundError, OSError):
                pass
        print_bar("Aplicando tope", idx, total_candidates, enabled=show_progress)

    if show_progress and total_candidates:
        print()

    # ---------- Reporte ----------
    duration = int(time.time() - start_ts)
    report = (
        f"[{start_str}] ximg cleanup\n"
        f"Dir: {target_dir}\n"
        f"Tope: {args.cap_gb:.0f} GB\n"
        f"Antes : {human_size(size_before)}\n"
        f"Después: {human_size(current_size)}\n"
        f"Liberado: {human_size(freed_bytes)}\n"
        f"Borrados: {deleted} archivos"
        + (f" (de ellos {deleted_here} por tope)" if deleted_here else "")
        + "\n"
        f"Duración: {duration} s\n"
    )

    try:
        with open(log_path, "a", encoding="utf-8") as f:
            f.write(report)
    except Exception as e:
        print(f"[WARN] No se pudo escribir el log: {e}")

    print(report, end="")

if __name__ == "__main__":
    try:
        main()
    except KeyboardInterrupt:
        print("\nCancelado por el usuario.")
        raise
