import os
import secrets
from dotenv import load_dotenv

# Load environment variables
load_dotenv()


class Config:
    """Application configuration."""
    
    # Flask
    SECRET_KEY = os.getenv('SECRET_KEY') or secrets.token_hex(32)
    DEBUG = os.getenv('DEBUG', 'False').lower() == 'true'
    
    # Database
    # Railway provides MYSQL* variables by default
    DB_HOST = os.getenv('MYSQLHOST', os.getenv('DB_HOST', 'localhost'))
    DB_USER = os.getenv('MYSQLUSER', os.getenv('DB_USER', 'root'))
    DB_PASSWORD = os.getenv('MYSQLPASSWORD', os.getenv('DB_PASSWORD', ''))
    DB_NAME = os.getenv('MYSQLDATABASE') or os.getenv('DB_NAME')  # no default: must be set in the environment
    DB_PORT = int(os.getenv('MYSQLPORT', os.getenv('DB_PORT', '3306')))
    # Connections kept open to the database. Every request borrows one for the length of a query.
    DB_POOL_SIZE = int(os.getenv('DB_POOL_SIZE', '15'))
    # How long a query waits for a free connection before giving up (seconds)
    DB_POOL_WAIT = float(os.getenv('DB_POOL_WAIT', '5'))
    # How long shared read-only state (wallets, price model, team counts) may be reused (seconds)
    STATE_CACHE_TTL = float(os.getenv('STATE_CACHE_TTL', '20'))
    
    # Server
    HOST = '0.0.0.0'  # Always bind to 0.0.0.0 in production
    PORT = int(os.getenv('PORT', '5000'))
    
    # Auction Rules
    MAX_SQUAD_SIZE = 25
    MAX_OVERSEAS_PLAYERS = 8
    MIN_UNCAPPED_PLAYERS = 6

    # Role limits (a player counts in exactly one role; wicketkeepers are separate from batters)
    MIN_WICKET_KEEPERS = 2
    MAX_WICKET_KEEPERS = 3
    MIN_BATSMEN = 3
    MAX_BATSMEN = 5
    MIN_ALLROUNDERS = 5
    MAX_ALLROUNDERS = 7
    MIN_BOWLERS = 6
    MAX_BOWLERS = 10

    # Frontend
    FRONTEND_BUILD_DIR = os.path.join(os.path.dirname(os.path.abspath(__file__)), 'frontend', 'build')
    
    @classmethod
    def get_db_config(cls) -> dict:
        """Get database configuration as dictionary."""
        if not cls.DB_NAME:
            raise RuntimeError("Database name is not set. Define MYSQLDATABASE (or DB_NAME) in the environment or .env file.")
        return {
            'host': cls.DB_HOST,
            'user': cls.DB_USER,
            'password': cls.DB_PASSWORD,
            'database': cls.DB_NAME,
            'port': cls.DB_PORT
        }
