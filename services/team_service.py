from typing import Dict, Optional, List
from models.team import Team
from repositories.team_repository import TeamRepository
from repositories.purchase_repository import PurchaseRepository
import logging
from services.cache import state_cache


class TeamService:
    """Service for team-related business logic."""
    
    def __init__(self, team_repository: TeamRepository, purchase_repository: PurchaseRepository, cache=None):
        """Initialize with team and purchase repositories."""
        self.team_repo = team_repository
        self.purchase_repo = purchase_repository
        self.cache = cache if cache is not None else state_cache
        self.logger = logging.getLogger(__name__)

    def create_team(self, name: str, password_hash: str, role: str, wallet: int = 1000000000) -> int:
        """Create a new team with a hashed password, role and starting wallet."""
        initial_wallet = wallet
        team = Team(id=None, name=name, wallet=initial_wallet, password_hash=password_hash, role=role)
        team_id = self.team_repo.create_team(team)
        self.cache.invalidate()
        self.logger.info(f"Created new team: {name} with role {role}")
        return team_id
    
    def get_team_with_password(self, team_name: str) -> Optional[Team]:
        """Get team by name, including password hash, for authentication."""
        return self.team_repo.get_by_name(team_name)
    
    def get_all_wallets(self) -> Dict[str, int]:
        """Get all team wallets (shared between callers until a sale or edit changes them)."""
        return dict(self.cache.get('wallets', self.team_repo.get_all_wallets))
    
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

    def update_team_password(self, team_name: str, new_password_hash: str) -> None:
        """Update a team's password hash."""
        self.team_repo.update_password(team_name, new_password_hash)
        self.logger.info(f"Updated password for team: {team_name}")

    def update_team_role(self, team_name: str, new_role: str) -> None:
        """Update a team's role (e.g., 'user' or 'admin')."""
        self.team_repo.update_role(team_name, new_role)
        self.cache.invalidate()
        self.logger.info(f"Updated role for team: {team_name} to {new_role}")

    def list_teams(self) -> List[dict]:
        """List all non-admin teams (without password hashes)."""
        return [t.to_dict() for t in self.team_repo.get_all()]

    def set_wallet(self, team_name: str, wallet: int) -> None:
        """Set a team's wallet to an exact amount."""
        self.team_repo.update_wallet_absolute(team_name, wallet)
        self.cache.invalidate()
        self.logger.info(f"Set wallet for {team_name} to {wallet}")

    def ensure_default_admin(self, password_hash: str) -> None:
        """Create the default 'admin' account (password 'admin') if no admin exists."""
        if self.team_repo.get_by_name('admin'):
            return
        self.team_repo.create_team(Team(id=None, name='admin', wallet=0, password_hash=password_hash, role='admin'))
        self.logger.info("Created default admin account")
