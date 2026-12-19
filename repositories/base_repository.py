from abc import ABC, abstractmethod
from typing import List, Optional, Any
from contextlib import contextmanager
import time
import mysql.connector
import mysql.connector.pooling
from mysql.connector.errors import PoolError
from config import Config


class BaseRepository(ABC):
    """Base repository with common database operations."""
    
    _pool = None

    def __init__(self, db_config: dict):
        """Initialize repository with database configuration."""
        self.db_config = db_config
        self._initialize_pool()
    
    def _initialize_pool(self):
        """Initialize the connection pool if it doesn't exist."""
        if not BaseRepository._pool:
            try:
                pool_config = self.db_config.copy()
                pool_config['pool_name'] = 'auction_pool'
                pool_config['pool_size'] = max(1, min(Config.DB_POOL_SIZE, 32))  # the connector allows at most 32
                # Skip the session reset on every return to the pool: it costs a network round trip per query.
                # Autocommit keeps that safe, since no connection is ever handed on with a transaction (and
                # therefore an old read snapshot) still open.
                pool_config['pool_reset_session'] = False
                pool_config['autocommit'] = True
                
                BaseRepository._pool = mysql.connector.pooling.MySQLConnectionPool(**pool_config)
            except mysql.connector.Error as err:
                 # Fallback or re-raise. For now, we'll log/print and let it fail if DB is down.
                 print(f"Error creating connection pool: {err}")
                 raise

    @staticmethod
    def _checkout():
        """Borrow a connection. When all are busy, wait briefly for one instead of failing the request."""
        deadline = time.monotonic() + Config.DB_POOL_WAIT
        while True:
            try:
                return BaseRepository._pool.get_connection()
            except PoolError:
                if time.monotonic() >= deadline:
                    raise
                time.sleep(0.02)

    @contextmanager
    def get_connection(self):
        """Context manager for database connections from pool."""
        conn = self._checkout()
        try:
            yield conn
        finally:
            conn.close()  # returns it to the pool (no network call)
    
    @contextmanager
    def get_cursor(self, dictionary=True):
        """Context manager for database cursor."""
        with self.get_connection() as conn:
            cursor = conn.cursor(dictionary=dictionary)
            try:
                yield cursor, conn
            finally:
                cursor.close()
    
    def execute_query(self, query: str, params: tuple = None, fetch_one=False, fetch_all=False):
        """Execute a query and optionally fetch results."""
        with self.get_cursor() as (cursor, conn):
            cursor.execute(query, params or ())
            
            if fetch_one:
                return cursor.fetchone()
            elif fetch_all:
                return cursor.fetchall()
            else:
                conn.commit()
                return cursor.lastrowid
    
    def execute_many(self, query: str, params_list: List[tuple]):
        """Execute a query with multiple parameter sets."""
        with self.get_cursor() as (cursor, conn):
            cursor.executemany(query, params_list)
            conn.commit()
            return cursor.rowcount
