from typing import List, Dict
from models.purchase import Purchase
from .base_repository import BaseRepository


class PurchaseRepository(BaseRepository):
    """Repository for purchase data access."""
    
    def create(self, purchase: Purchase) -> int:
        """Create a new purchase record."""
        query = """
            INSERT INTO purchases (player_id, team_name, amount)
            VALUES (%s, %s, %s)
        """
        return self.execute_query(
            query,
            (purchase.player_id, purchase.team_name, purchase.amount)
        )
    
    def get_by_team(self, team_name: str) -> List[dict]:
        """Get all purchases for a team with player details."""
        query = """
            SELECT 
                p.player_name,
                pr.amount AS purchase_amount,
                p.category,
                p.type,
                pr.purchased_at
            FROM purchases pr
            JOIN players p ON p.id = pr.player_id
            WHERE pr.team_name = %s
            ORDER BY pr.purchased_at DESC
        """
        return self.execute_query(query, (team_name,), fetch_all=True)
    
    def get_all(self) -> List[dict]:
        """Get all purchases with player details."""
        query = """
            SELECT 
                pr.team_name,
                p.player_name,
                pr.amount,
                p.category,
                p.type,
                pr.purchased_at
            FROM purchases pr
            JOIN players p ON p.id = pr.player_id
            ORDER BY pr.purchased_at DESC
        """
        return self.execute_query(query, fetch_all=True)
    
    def get_category_counts(self, team_name: str) -> Dict[str, int]:
        """Get count of players purchased by category for a team."""
        query = """
            SELECT p.category, COUNT(*) AS count
            FROM purchases pr
            JOIN players p ON pr.player_id = p.id
            WHERE pr.team_name = %s
            GROUP BY p.category
        """
        rows = self.execute_query(query, (team_name,), fetch_all=True)
        
        # Initialize all categories to 0
        counts = {
            "overseas": 0,
            "uncapped": 0,
            "wicket_keeper": 0,
            "batsman": 0,
            "bowler": 0,
            "allrounder": 0
        }
        
        # Update with actual counts
        for row in rows:
            category = row['category'].lower().replace('-', '_').replace(' ', '_')
            counts[category] = row['count']
        
        return counts
    
    def count_by_team(self, team_name: str) -> int:
        """Count total purchases for a team."""
        query = "SELECT COUNT(*) as count FROM purchases WHERE team_name = %s"
        result = self.execute_query(query, (team_name,), fetch_one=True)
        return result['count'] if result else 0
