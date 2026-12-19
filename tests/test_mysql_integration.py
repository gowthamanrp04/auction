"""Runs against a real MySQL, and only when one is offered:

    TEST_MYSQL_PORT=33307 TEST_MYSQL_PASSWORD=test python -m unittest discover -s tests -t .

(for example:  docker run -d -e MYSQL_ROOT_PASSWORD=test -p 33307:3306 mysql:8)
It creates and uses its own database, auction_it. The pool is set to ONE connection on purpose: that is the
harshest case for sharing, so it shows both connection reuse and waiting for a free connection.
"""
import os
import random
import threading
import time
import unittest

import mysql.connector
from mysql.connector.errors import PoolError

from config import Config
from repositories.base_repository import BaseRepository
from repositories import PurchaseRepository, PlayerRepository, TeamRepository

PORT = os.getenv('TEST_MYSQL_PORT')
CFG = dict(host=os.getenv('TEST_MYSQL_HOST', '127.0.0.1'), port=int(PORT or 0), user=os.getenv('TEST_MYSQL_USER', 'root'),
           password=os.getenv('TEST_MYSQL_PASSWORD', ''), database='auction_it')
SCHEMA = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), 'schema.sql')


def raw():
    return mysql.connector.connect(**CFG, autocommit=True)


def run_sql(sql, params=None):
    """Run one statement on its own connection, outside the pool."""
    db = raw()
    try:
        cur = db.cursor()
        cur.execute(sql, params or ())
        cur.close()
    finally:
        db.close()


@unittest.skipUnless(PORT, 'set TEST_MYSQL_PORT to run the MySQL tests')
class MySQLTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        root = mysql.connector.connect(**{**CFG, 'database': None}, autocommit=True)
        root.cursor().execute('DROP DATABASE IF EXISTS auction_it')
        root.cursor().execute('CREATE DATABASE auction_it')
        root.close()
        cls._saved = (Config.DB_POOL_SIZE, Config.DB_POOL_WAIT, BaseRepository._pool)
        Config.DB_POOL_SIZE, Config.DB_POOL_WAIT, BaseRepository._pool = 1, 5.0, None
        cls.purchases, cls.players, cls.teams = PurchaseRepository(CFG), PlayerRepository(CFG), TeamRepository(CFG)
        for stmt in open(SCHEMA, encoding='utf-8').read().split(';'):
            if stmt.strip():
                cls.teams.execute_query(stmt)
        rnd = random.Random(5)
        db = raw()
        cur = db.cursor()
        names = [f'T{i}' for i in range(5)]
        for n in names:
            cur.execute("INSERT INTO teams (name, wallet, password_hash, role) VALUES (%s, 100, 'x', 'user')", (n,))
        for i in range(1, 61):
            cur.execute("INSERT INTO players (player_name, category, type, base_price, status) VALUES (%s,%s,%s,%s,'sold')",
                        (f'P{i}', rnd.choice(['Batter', 'Bowler', 'All-rounder', 'Wicketkeeper', 'Wicketkeeper Batter']),
                         rnd.choice(['CAPPED', 'UNCAPPED', 'OVERSEAS']), 2000000))
            cur.execute('INSERT INTO purchases (player_id, team_name, amount) VALUES (%s,%s,%s)',
                        (i, rnd.choice(names[:4]), 3000000))   # T4 deliberately buys nobody
        db.close()

    @classmethod
    def tearDownClass(cls):
        Config.DB_POOL_SIZE, Config.DB_POOL_WAIT, BaseRepository._pool = cls._saved

    def test_one_query_for_every_team_matches_the_per_team_queries(self):
        everyone = self.purchases.get_all_team_counts()
        for team in ['T0', 'T1', 'T2', 'T3', 'T4']:
            got = everyone.get(team, {'total': 0, 'counts': self.purchases.count_rows([])})
            self.assertEqual(got['counts'], self.purchases.get_category_counts(team), team)
            self.assertEqual(got['total'], self.purchases.count_by_team(team), team)
        self.assertNotIn('T4', everyone)

    def test_a_reused_connection_never_serves_an_old_snapshot(self):
        """Without the session reset, a connection must not keep a read snapshot between uses."""
        before = self.purchases.count_by_team('T4')
        try:
            run_sql("INSERT INTO purchases (player_id, team_name, amount) VALUES (1, 'T4', 1)")   # behind the pool's back
            self.assertEqual(self.purchases.count_by_team('T4'), before + 1)   # same single pooled connection
            self.assertEqual(self.purchases.count_by_team('T4'), before + 1)
        finally:
            run_sql("DELETE FROM purchases WHERE team_name = 'T4'")

    def test_many_threads_share_one_connection_without_errors(self):
        errors, done = [], []

        def work():
            try:
                for _ in range(5):
                    self.teams.get_all_wallets()
                done.append(1)
            except Exception as e:   # noqa: BLE001
                errors.append(repr(e))
        threads = [threading.Thread(target=work) for _ in range(20)]
        [t.start() for t in threads]
        [t.join() for t in threads]
        self.assertEqual(errors, [])
        self.assertEqual(len(done), 20)

    def test_it_gives_up_after_the_wait_instead_of_hanging(self):
        old = Config.DB_POOL_WAIT
        Config.DB_POOL_WAIT = 0.2
        try:
            with self.purchases.get_connection():          # holds the only connection
                started = time.monotonic()
                with self.assertRaises(PoolError):
                    with self.purchases.get_connection():
                        pass
                self.assertLess(time.monotonic() - started, 2)
        finally:
            Config.DB_POOL_WAIT = old

    def test_a_failed_query_hands_its_connection_back(self):
        with self.assertRaises(mysql.connector.Error):
            self.purchases.execute_query('SELECT * FROM no_such_table', fetch_all=True)
        self.assertGreaterEqual(len(self.teams.get_all_wallets()), 1)


if __name__ == '__main__':
    unittest.main()
