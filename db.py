import mysql.connector

def get_db():
    return mysql.connector.connect(
        host="localhost",
        user="root",
        password="ONLINE@pass1990",
        database="ipl_auction"
    )
