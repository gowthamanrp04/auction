from config import Config
from repositories import PlayerRepository, TeamRepository, PurchaseRepository
from services import AuctionService, PlayerService, TeamService
from utils import Database

class ServiceContainer:
    """Dependency Injection Container for Services."""
    
    _instance = None
    
    def __init__(self):
        self.auction_service = None
        self.player_service = None
        self.team_service = None
    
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
        
        # Services
        self.player_service = PlayerService(player_repo)
        self.team_service = TeamService(team_repo, purchase_repo)
        self.auction_service = AuctionService(player_repo, team_repo, purchase_repo)

# Global instance
container = ServiceContainer.get_instance()
