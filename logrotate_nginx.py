import os
import shutil
import datetime
import subprocess

# Ruta de logs
LOG_DIR = r"C:\codex\sw\nginx\logs"

ACCESS_LOG = os.path.join(LOG_DIR, "access.log")
ERROR_LOG = os.path.join(LOG_DIR, "error.log")

# Días a conservar
RETENTION_DAYS = 30


def rotate_file(original_path, prefix):
    """Rota un archivo específico de log (access o error)."""
    if not os.path.exists(original_path):
        print(f"No existe {original_path}, se omite rotación.")
        return

    today = datetime.datetime.now().strftime("%Y-%m-%d")
    rotated_name = os.path.join(LOG_DIR, f"{prefix}_{today}.log")

    print(f"→ Rotando {original_path} → {rotated_name}")
    shutil.move(original_path, rotated_name)


def reload_nginx():
    """Reload nginx with explicit paths so it doesn't use current working directory."""
    try:
        nginx_path = r"C:\codex\sw\nginx\nginx.exe"

        print("→ Recargando Nginx...")

        subprocess.run(
            [
                nginx_path,
                "-p",
                r"C:\codex\sw\nginx",
                "-c",
                r"conf/nginx.conf",
                "-s",
                "reload",
            ],
            check=True,
        )

        print("✓ Nginx recargado con éxito")

    except Exception as e:
        print(f"✗ Error al recargar Nginx: {e}")


def delete_old_logs():
    """Elimina logs rotados de más de 30 días."""
    now = datetime.datetime.now()
    print("→ Eliminando logs antiguos...")

    for filename in os.listdir(LOG_DIR):
        if (
            filename.startswith("access_") or filename.startswith("error_")
        ) and filename.endswith(".log"):
            filepath = os.path.join(LOG_DIR, filename)
            file_time = datetime.datetime.fromtimestamp(os.path.getmtime(filepath))
            age_days = (now - file_time).days

            if age_days > RETENTION_DAYS:
                print(f"   - Borrando {filename} ({age_days} días)")
                os.remove(filepath)


def main():
    print("=== Nginx Log Rotation ===")

    rotate_file(ACCESS_LOG, "access")
    rotate_file(ERROR_LOG, "error")

    reload_nginx()
    delete_old_logs()

    print("✓ Proceso completado.")


if __name__ == "__main__":
    main()
