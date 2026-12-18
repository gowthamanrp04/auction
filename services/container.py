import os
from config import Config
from werkzeug.security import generate_password_hash
from repositories import PlayerRepository, TeamRepository, PurchaseRepository, PredictionRepository
from services import AuctionService, PlayerService, TeamService
from services.suggestion_service import SuggestionService
from utils import Database

class ServiceContainer:
    """Dependency Injection Container for Services."""
    
    _instance = None
    
    def __init__(self):
        self.auction_service = None
        self.player_service = None
        self.team_service = None
        self.purchase_repo = None
        self.suggestion_service = None
    
    @classmethod
    def get_instance(cls):
        if cls._instance is None:
            cls._instance = ServiceContainer()
        return cls._instance
    
    def initialize(self):
        """Initialize all services with dependencies."""
        db_config = Config.get_db_config()
        
        # Repositories
        player_repo = PlayerRepository(db_config)
        team_repo = TeamRepository(db_config)
        purchase_repo = PurchaseRepository(db_config)
        prediction_repo = PredictionRepository(db_config)

        # Create the tables on a fresh database (no-op when they already exist)
        self._ensure_schema(team_repo)
        
        # Services
        self.player_service = PlayerService(player_repo)
        self.team_service = TeamService(team_repo, purchase_repo)
        self.auction_service = AuctionService(player_repo, team_repo, purchase_repo)
        self.purchase_repo = purchase_repo
        self.suggestion_service = SuggestionService(self.auction_service, purchase_repo, player_repo, team_repo, prediction_repo)
        self.team_service.ensure_default_admin(generate_password_hash('admin'))

    @staticmethod
    def _ensure_schema(repo):
        schema_path = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), 'schema.sql')
        with open(schema_path, encoding='utf-8') as f:
            statements = [s.strip() for s in f.read().split(';') if s.strip()]
        for statement in statements:
            repo.execute_query(statement)

# Global instance
container = ServiceContainer.get_instance()
