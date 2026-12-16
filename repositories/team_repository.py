from typing import Dict, Optional, List
from models.team import Team
from .base_repository import BaseRepository


class TeamRepository(BaseRepository):
    """Repository for team data access."""
    
    def get_all(self) -> List[Team]:
        """Get all teams."""
        query = "SELECT id, name, wallet, role FROM teams WHERE role = 'user'"
        rows = self.execute_query(query, fetch_all=True)
        return [Team.from_dict(row) for row in rows]
    
    def get_all_wallets(self) -> Dict[str, int]:
        """Get all team wallets as dictionary."""
        query = "SELECT name, wallet FROM teams WHERE role = 'user'"
        rows = self.execute_query(query, fetch_all=True)
        return {row['name']: row['wallet'] for row in rows}
    
    def get_by_name(self, name: str) -> Optional[Team]:
        """Get team by name, including password hash and role."""
        query = "SELECT id, name, wallet, password_hash, role FROM teams WHERE name = %s"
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
    
    def create_team(self, team: Team) -> int:
        """Create a new team, including password hash and role."""
        query = """
            INSERT INTO teams (name, wallet, password_hash, role)
            VALUES (%s, %s, %s, %s)
        """
        return self.execute_query(
            query,
            (team.name, team.wallet, team.password_hash, team.role)
        )

    def update_password(self, team_name: str, password_hash: str) -> None:
        """Update a team's password hash."""
        query = "UPDATE teams SET password_hash = %s WHERE name = %s"
        self.execute_query(query, (password_hash, team_name))

    def update_role(self, team_name: str, role: str) -> None:
        """Update a team's role."""
        query = "UPDATE teams SET role = %s WHERE name = %s"
        self.execute_query(query, (role, team_name))

    def update_wallet_absolute(self, team_name: str, wallet: int) -> None:
        """Set a team's wallet to an exact amount."""
        self.execute_query("UPDATE teams SET wallet = %s WHERE name = %s", (wallet, team_name))
