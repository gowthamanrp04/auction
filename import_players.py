"""Load players from a CSV into the database (players only; teams and sales are untouched).

CSV columns: player_name, price, category, type, image_url
  price    e.g. 50 L, 1.5 Cr, or a plain number of rupees
  category the role: Batter, Bowler, All-rounder or Wicketkeeper
  type     Capped, Uncapped or Overseas
  image_url (optional)

Usage:  python import_players.py players.csv            # add players
        python import_players.py players.csv --replace  # delete all players first (only when no sales exist)

Database settings come from the environment (MYSQLHOST, MYSQLPORT, MYSQLUSER,
MYSQLPASSWORD, MYSQLDATABASE), the same as the app.
"""
import csv
import sys
from db import get_db


def parse_price(text):
    t = text.strip().upper().replace(' ', '')
    if t.endswith('CR'):
        return int(float(t[:-2]) * 10000000)
    if t.endswith('L'):
        return int(float(t[:-1]) * 100000)
    return int(float(t))


def main():
    if len(sys.argv) < 2:
        sys.exit(__doc__)
    path, replace = sys.argv[1], '--replace' in sys.argv[2:]

    with open(path, encoding='utf-8-sig', newline='') as f:
        rows = list(csv.DictReader(f))
    missing = {'player_name', 'price', 'category', 'type'} - set(rows[0].keys() if rows else [])
    if missing:
        sys.exit(f"CSV is missing columns: {', '.join(sorted(missing))}")

    db = get_db()
    cur = db.cursor()
    for stmt in open('schema.sql', encoding='utf-8').read().split(';'):
        if stmt.strip():
            cur.execute(stmt)

    if replace:
        cur.execute("SELECT COUNT(*) FROM purchases")
        if cur.fetchone()[0]:
            sys.exit("Refusing to --replace: sales already exist.")
        cur.execute("DELETE FROM players")

    for r in rows:
        cur.execute(
            "INSERT INTO players (player_name, category, type, base_price, status, image_url) "
            "VALUES (%s, %s, %s, %s, 'available', %s)",
            (r['player_name'].strip(), r['category'].strip(), r['type'].strip(),
             parse_price(r['price']), (r.get('image_url') or '').strip() or None),
        )
    db.commit()
    cur.execute("SELECT COUNT(*) FROM players")
    print(f"Imported {len(rows)} players. Players in database: {cur.fetchone()[0]}")
    cur.close(); db.close()


if __name__ == '__main__':
    main()
