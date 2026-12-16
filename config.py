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
    
    # Server
    HOST = '0.0.0.0'  # Always bind to 0.0.0.0 in production
    PORT = int(os.getenv('PORT', '5000'))
    
    # Auction Rules
    MAX_SQUAD_SIZE = 25
    MAX_OVERSEAS_PLAYERS = 8
    MIN_UNCAPPED_PLAYERS = 6
    MIN_WICKET_KEEPERS = 2
    MIN_BATSMEN = 4
    MIN_BOWLERS = 8
    MIN_ALLROUNDERS = 4
    STRICT_MODE_THRESHOLD = 20  # Squad size when strict rules apply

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
