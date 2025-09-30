import psutil

# Recorremos todas las conexiones en estado LISTEN (escuchando)
for conn in psutil.net_connections(kind="inet"):
    if conn.status == psutil.CONN_LISTEN:
        pid = conn.pid
        if pid is not None:
            try:
                proc = psutil.Process(pid)
                print(f"Proceso : {proc.name()}")
                print(f"PID     : {pid}")
                print(f"Puerto  : {conn.laddr.port}")
                print(f"Ruta    : {proc.exe()}")
                print("-" * 40)
            except (psutil.AccessDenied, psutil.NoSuchProcess):
                pass
