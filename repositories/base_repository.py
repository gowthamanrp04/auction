from abc import ABC, abstractmethod
from typing import List, Optional, Any
from contextlib import contextmanager
import mysql.connector


class BaseRepository(ABC):
    """Base repository with common database operations."""
    
    def __init__(self, db_config: dict):
        """Initialize repository with database configuration."""
        self.db_config = db_config
    
    @contextmanager
    def get_connection(self):
        """Context manager for database connections."""
        conn = mysql.connector.connect(**self.db_config)
        try:
            yield conn
        finally:
            conn.close()
    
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
