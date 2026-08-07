Pasos para la migración de una colección
    1. colecciones_en_linea.py
    2. create_db_json.py
    3. crear_sets.py

/items_colecciones_publicados
Directorio que contiene los JSON finales generados para cada colección publicada.
Estos archivos se utilizan para construir la respuesta del verbo ListSets.
El contenido de esta carpeta es consumido directamente por crear_sets.py.

colecciones_en_linea.py
Script encargado de obtener los archivos publicados mediante solicitudes GET
a la plataforma Catarina.
Genera un archivo xxx_publicadas.json, el cual posteriormente se cruza
con los datos provenientes de la base para construir el conjunto final
de registros publicados.

crear_sets.py
Procesa de forma recursiva el JSON que describe todos los items de una colección.
Construye la jerarquía de la base de datos desde los niveles inferiores hacia
los superiores, generando la estructura completa requerida por el repositorio.
Los JSON de entrada deben encontrarse en la carpeta items_colecciones_publicados.

parse_db_and_published.py
Genera un JSON unificado con los elementos que aparecen como publicados para
una colección específica.
Produce el archivo parse_publicado.json.
Requiere como insumos el archivo xxx_publicadas.json generado por
colecciones_en_linea.py y el JSON exportado por create_db_json_xxx.py.

create_db_json_xxx.py
Script especializado para transformar la base de datos XML en un archivo JSON.
Requiere acceso directo a la base XML.
El contenido varía según la colección, ya que las etiquetas en la base
no son homogéneas entre todas.
Genera un archivo del tipo xxx_items.json.

/colecciones
Directorio de trabajo y almacenamiento para los resultados generados por
los diferentes scripts.
Contiene archivos intermedios, contextuales y las versiones específicas del
create_db_json_xxx.py que requiere cada colección, ya que cada una puede
necesitar reglas de parsing distintas.