import pymysql
from pymysql.cursors import DictCursor
from config import Config

def get_db_connection():
    """
    Retorna una conexión directa a MySQL sin ORM.
    DictCursor permite acceder a las columnas por su nombre (ej: fila['nombre']).
    """
    return pymysql.connect(
        host=Config.MYSQL_HOST,
        user=Config.MYSQL_USER,
        password=Config.MYSQL_PASSWORD,
        database=Config.MYSQL_DB,
        port=Config.MYSQL_PORT,
        charset="utf8mb4",
        connect_timeout=5,
        cursorclass=DictCursor,
        autocommit=True
    )
