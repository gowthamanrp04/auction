import mysql.connector

def get_db():
    return mysql.connector.connect(
        host="turntable.proxy.rlwy.net",
        user="root",
        password="AHSscRStkYGVIkvDeuCDKJpLwSKWxMDq",
        database="railway"
    )
