import mysql.connector
from config import Config

def get_db():
    db_config = Config.get_db_config()
    return mysql.connector.connect(**db_config)
