from typing import List, Dict
from models.purchase import Purchase
from models.player import is_overseas, is_uncapped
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
                p.category AS category,
                p.type AS type,
                pr.purchased_at
            FROM purchases pr
            JOIN players p ON p.id = pr.player_id
            WHERE pr.team_name = %s
            ORDER BY pr.purchased_at DESC
        """
        return self.execute_query(query, (team_name,), fetch_all=True)
    
    def get_analytics_rows(self, team_name: str) -> List[dict]:
        """A team's purchases in the order they happened, with base prices (for the analytics page)."""
        query = """
            SELECT
                p.player_name,
                p.category AS category,
                p.type AS type,
                p.base_price AS base_price,
                pr.amount AS amount,
                pr.purchased_at
            FROM purchases pr
            JOIN players p ON p.id = pr.player_id
            WHERE pr.team_name = %s
            ORDER BY pr.purchased_at ASC, pr.id ASC
        """
        return self.execute_query(query, (team_name,), fetch_all=True)

    def get_training_rows(self) -> List[dict]:
        """Every sale in the auction, oldest first, with what the price model learns from."""
        query = """
            SELECT
                p.category AS category,
                p.type AS type,
                p.base_price AS base_price,
                pr.amount AS amount
            FROM purchases pr
            JOIN players p ON p.id = pr.player_id
            ORDER BY pr.purchased_at ASC, pr.id ASC
        """
        return self.execute_query(query, fetch_all=True)

    def get_team_totals(self) -> List[dict]:
        """Per-team totals for every team (including teams with no buys yet)."""
        query = """
            SELECT
                t.name AS team_name,
                COALESCE(SUM(pr.amount), 0) AS spent,
                COUNT(pr.id) AS players,
                COALESCE(AVG(pr.amount / NULLIF(p.base_price, 0)), 0) AS premium
            FROM teams t
            LEFT JOIN purchases pr ON pr.team_name = t.name
            LEFT JOIN players p ON p.id = pr.player_id
            WHERE t.role = 'user'
            GROUP BY t.name
        """
        return self.execute_query(query, fetch_all=True)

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
    
    @staticmethod
    def count_rows(purchases: List[dict]) -> Dict[str, int]:
        """Count a list of purchases (each with category and type) by role, overseas and uncapped."""
        counts = {
            "overseas": 0,
            "uncapped": 0,
            "wicket_keeper": 0,
            "batsman": 0,
            "bowler": 0,
            "allrounder": 0
        }
        for p in purchases:
            # Each player counts in exactly one role. Wicketkeeper comes first so a
            # "Wicketkeeper Batter" is a wicketkeeper only, never also a batter.
            cat = (p.get('category') or '').lower()
            if 'wicket' in cat:
                counts['wicket_keeper'] += 1
            elif 'all' in cat and 'rounder' in cat:
                counts['allrounder'] += 1
            elif 'batter' in cat or 'batsman' in cat:
                counts['batsman'] += 1
            elif 'bowler' in cat:
                counts['bowler'] += 1

            # Type mapping (Status)
            if is_overseas(p.get('type')):
                counts['overseas'] += 1
            if is_uncapped(p.get('type')):
                counts['uncapped'] += 1
        return counts

    def get_category_counts(self, team_name: str) -> Dict[str, int]:
        """Get count of players purchased by category for a team."""
        return self.count_rows(self.get_by_team(team_name))

    def get_all_team_counts(self) -> Dict[str, dict]:
        """Every team's squad size and role/type counts, from one query.

        Returns {team_name: {'total': n, 'counts': {...}}}. Teams with no purchases are absent.
        """
        query = """
            SELECT pr.team_name AS team_name, p.category AS category, p.type AS type
            FROM purchases pr
            JOIN players p ON p.id = pr.player_id
        """
        by_team: Dict[str, List[dict]] = {}
        for row in self.execute_query(query, fetch_all=True):
            by_team.setdefault(row['team_name'], []).append(row)
        return {team: {'total': len(rows), 'counts': self.count_rows(rows)} for team, rows in by_team.items()}
    
    def count_by_team(self, team_name: str) -> int:
        """Count total purchases for a team."""
        query = "SELECT COUNT(*) as count FROM purchases WHERE team_name = %s"
        result = self.execute_query(query, (team_name,), fetch_one=True)
        return result['count'] if result else 0
