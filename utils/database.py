import mysql.connector
from mysql.connector import pooling
from config import Config
import logging

logger = logging.getLogger(__name__)

class Database:
    """Database connection pool manager."""
    
    _instance = None
    _pool = None

    def __new__(cls):
        if cls._instance is None:
            cls._instance = super(Database, cls).__new__(cls)
        return cls._instance

    def initialize(self):
        """Initialize the connection pool."""
        if self._pool is None:
            db_config = Config.get_db_config()
            try:
                self._pool = mysql.connector.pooling.MySQLConnectionPool(
                    pool_name="ipl_auction_pool",
                    pool_size=5,
                    pool_reset_session=True,
                    **db_config
                )
                logger.info("Database connection pool initialized")
            except mysql.connector.Error as err:
                logger.error(f"Error initializing database pool: {err}")
                raise

    def get_connection(self):
        """Get a connection from the pool."""
        if self._pool is None:
            self.initialize()
        
        try:
            return self._pool.get_connection()
        except mysql.connector.Error as err:
            logger.error(f"Error getting connection from pool: {err}")
            raise

    def close(self):
        """Close the pool (if supported/needed)."""
        pass
