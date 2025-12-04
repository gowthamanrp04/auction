from typing import Dict, Optional, List
from models.team import Team
from repositories.team_repository import TeamRepository
from repositories.purchase_repository import PurchaseRepository
import logging


class TeamService:
    """Service for team-related business logic."""
    
    def __init__(self, team_repository: TeamRepository, purchase_repository: PurchaseRepository):
        """Initialize with team and purchase repositories."""
        self.team_repo = team_repository
        self.purchase_repo = purchase_repository
        self.logger = logging.getLogger(__name__)
    
    def get_all_wallets(self) -> Dict[str, int]:
        """Get all team wallets."""
        return self.team_repo.get_all_wallets()
    
    def get_team(self, team_name: str) -> Optional[Team]:
        """Get team by name."""
        return self.team_repo.get_by_name(team_name)
    
    def get_wallet_balance(self, team_name: str) -> int:
        """Get wallet balance for a team."""
        return self.team_repo.get_wallet_balance(team_name)
    
    def deduct_wallet(self, team_name: str, amount: int) -> None:
        """Deduct amount from team wallet."""
        self.team_repo.update_wallet(team_name, amount)
        self.logger.info(f"Deducted {amount} from {team_name} wallet")
    
    def get_squad_composition(self, team_name: str) -> Dict[str, int]:
        """Get squad composition by category for a team."""
        return self.purchase_repo.get_category_counts(team_name)
    
    def get_total_players(self, team_name: str) -> int:
        """Get total number of players purchased by a team."""
        return self.purchase_repo.count_by_team(team_name)

    def get_team_purchases(self, team_name: str) -> List[dict]:
        """Get all purchases for a team."""
        return self.purchase_repo.get_by_team(team_name)
