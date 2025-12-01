import mysql.connector

def get_db():
    return mysql.connector.connect(
        host="turntable.proxy.rlwy.net",
        user="root",
        password="AHSscRStkYGVIkvDeuCDKJpLwSKWxMDq",
        port=47522,
        database="railway",
        connection_timeout=30
    )
