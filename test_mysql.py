import mysql.connector
from mysql.connector import Error

try:
    connection = mysql.connector.connect(
        host='catarina.udlap.mx',
        port=9096,
        user='mydbclient',
        password='bibdig',
        database='u_dl_a'
    )
    if connection.is_connected():
        print("✅ Conexión exitosa a MySQL en catarina.udlap.mx")
except Error as e:
    print(f"❌ Error al conectar: {e}")
finally:
    if 'connection' in locals() and connection.is_connected():
        connection.close()
