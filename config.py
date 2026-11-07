import os
from dotenv import load_dotenv

load_dotenv()

class Config:
    SECRET_KEY = os.environ.get('SECRET_KEY', 'ammunation_dev_super_secret_key_2026')
    
    # Configuración de conexión directa a MySQL (sin ORM)
    MYSQL_HOST = os.environ.get('MYSQL_HOST', 'localhost')
    MYSQL_USER = os.environ.get('MYSQL_USER', 'ammunation_user')
    MYSQL_PASSWORD = os.environ.get('MYSQL_PASSWORD', 'Ammunation2026!')
    MYSQL_DB = os.environ.get('MYSQL_DB', 'ammunation_db')
    MYSQL_PORT = int(os.environ.get('MYSQL_PORT', 3306))
