from typing import List, Optional
from models.player import Player
from .base_repository import BaseRepository


class PlayerRepository(BaseRepository):
    """Repository for player data access."""
    
    def get_by_status(self, status: str) -> List[Player]:
        """Get all players with given status."""
        query = """
            SELECT id, player_name, category, type, base_price, status, image_url
            FROM players
            WHERE status = %s
        """
        rows = self.execute_query(query, (status,), fetch_all=True)
        return [Player.from_dict({**row, 'price': row['base_price']}) for row in rows]
    
    def get_id_categories(self, status: str) -> List[dict]:
        """Just id and category of players with this status (no photos or names), for counting who is left."""
        query = "SELECT id, category FROM players WHERE status = %s"
        return self.execute_query(query, (status,), fetch_all=True)

    def get_by_id(self, player_id: int) -> Optional[Player]:
        """Get player by ID."""
        query = """
            SELECT id, player_name, category, type, base_price, status, image_url
            FROM players
            WHERE id = %s
        """
        row = self.execute_query(query, (player_id,), fetch_one=True)
        if row:
            return Player.from_dict({**row, 'price': row['base_price']})
        return None
    
    def update_status(self, player_id: int, status: str) -> None:
        """Update player status."""
        query = "UPDATE players SET status = %s WHERE id = %s"
        self.execute_query(query, (status, player_id))
    
    def get_all(self) -> List[Player]:
        """Get all players."""
        query = """
            SELECT id, player_name, category, type, base_price, status, image_url
            FROM players
        """
        rows = self.execute_query(query, fetch_all=True)
        return [Player.from_dict({**row, 'price': row['base_price']}) for row in rows]
    
    def count_by_status(self, status: str) -> int:
        """Count players with given status."""
        query = "SELECT COUNT(*) as count FROM players WHERE status = %s"
        result = self.execute_query(query, (status,), fetch_one=True)
        return result['count'] if result else 0
