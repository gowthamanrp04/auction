import csv
from db import get_db
from werkzeug.security import generate_password_hash

# ---------------- HELPER ----------------

def parse_price(price):
    price = price.strip().upper()
    if price.endswith("L"):
        return int(float(price[:-1]) * 100000)
    if price.endswith("CR"):
        return int(float(price[:-2]) * 10000000)
    return int(price)


# ---------------- FULL RESET + IMPORT ----------------

def reset_and_import_data():
    db = get_db()
    cursor = db.cursor()

    print("\n⚠ Clearing MySQL tables...")

    cursor.execute("DELETE FROM purchases")
    cursor.execute("DELETE FROM players")
    cursor.execute("DELETE FROM teams")

    db.commit()
    print("✔ All tables cleared!")

    print("\n Importing TEAMS from users.csv ...")
    with open("users.csv", "r", encoding="utf-8") as f:
        reader = csv.DictReader(f)
        for row in reader:
            cursor.execute("""
                INSERT INTO teams (name, wallet)
                VALUES (%s, %s)
            """, (row['user_name'], int(row['wallet'])))

    print("✔ Teams imported!")


    print("\n📥 Importing PLAYERS from players.csv ...")
    with open("players.csv", "r", encoding="utf-8") as f:
        reader = csv.DictReader(f)
        for row in reader:
            price = parse_price(row["price"])
            image_url = row.get("image_url", "https://via.placeholder.com/320x320?text=Player")
            cursor.execute("""
                INSERT INTO players (player_name, category, type, base_price, status, image_url)
                VALUES (%s, %s, %s, %s, 'available', %s)
            """, (row["player_name"], row["category"], row["type"], price, image_url))

    print("✔ Players imported!")

    db.commit()
    cursor.close()
    db.close()
    print("\n Database fully reset and reloaded!\n")
