from abc import ABC, abstractmethod
from typing import List, Optional, Any
from contextlib import contextmanager
import mysql.connector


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
                # Create a connection pool with a size of 5
                # We need to filter out arguments that pooling.MySQLConnectionPool might not accept if any,
                # but standard dict from config should be fine for connect kwargs.
                pool_config = self.db_config.copy()
                pool_config['pool_name'] = 'auction_pool'
                pool_config['pool_size'] = 5
                
                BaseRepository._pool = mysql.connector.pooling.MySQLConnectionPool(**pool_config)
            except mysql.connector.Error as err:
                 # Fallback or re-raise. For now, we'll log/print and let it fail if DB is down.
                 print(f"Error creating connection pool: {err}")
                 raise

    @contextmanager
    def get_connection(self):
        """Context manager for database connections from pool."""
        try:
            conn = BaseRepository._pool.get_connection()
            yield conn
        finally:
            if 'conn' in locals() and conn.is_connected():
                conn.close() # Returns to pool
    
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
