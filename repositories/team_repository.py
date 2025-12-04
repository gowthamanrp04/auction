from typing import Dict, Optional, List
from models.team import Team
from .base_repository import BaseRepository


class TeamRepository(BaseRepository):
    """Repository for team data access."""
    
    def get_all(self) -> List[Team]:
        """Get all teams."""
        query = "SELECT id, name, wallet FROM teams"
        rows = self.execute_query(query, fetch_all=True)
        return [Team.from_dict(row) for row in rows]
    
    def get_all_wallets(self) -> Dict[str, int]:
        """Get all team wallets as dictionary."""
        query = "SELECT name, wallet FROM teams"
        rows = self.execute_query(query, fetch_all=True)
        return {row['name']: row['wallet'] for row in rows}
    
    def get_by_name(self, name: str) -> Optional[Team]:
        """Get team by name."""
        query = "SELECT id, name, wallet FROM teams WHERE name = %s"
        row = self.execute_query(query, (name,), fetch_one=True)
        if row:
            return Team.from_dict(row)
        return None
    
    def update_wallet(self, name: str, amount: int) -> None:
        """Deduct amount from team wallet."""
        query = "UPDATE teams SET wallet = wallet - %s WHERE name = %s"
        self.execute_query(query, (amount, name))
    
    def get_wallet_balance(self, name: str) -> int:
        """Get wallet balance for a team."""
        query = "SELECT wallet FROM teams WHERE name = %s"
        result = self.execute_query(query, (name,), fetch_one=True)
        return result['wallet'] if result else 0
