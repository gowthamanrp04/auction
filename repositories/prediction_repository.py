from typing import Dict, List
from .base_repository import BaseRepository


class PredictionRepository(BaseRepository):
    """What the price model predicted just before each sale, kept so its accuracy can be checked honestly."""

    def save(self, player_id: int, model_sales: int, est: Dict) -> None:
        """Store (or replace) the latest prediction for a player."""
        query = """
            INSERT INTO predictions (player_id, model_sales, median, low, high, mu, sd)
            VALUES (%s, %s, %s, %s, %s, %s, %s)
            ON DUPLICATE KEY UPDATE
                model_sales = VALUES(model_sales), median = VALUES(median), low = VALUES(low),
                high = VALUES(high), mu = VALUES(mu), sd = VALUES(sd), predicted_at = CURRENT_TIMESTAMP
        """
        self.execute_query(query, (
            player_id, model_sales, int(est['median']), int(est['low']), int(est['high']), est['mu'], est['sd'],
        ))

    def get_scored(self, limit: int = 40) -> List[dict]:
        """Predictions whose player has since been sold, newest first, with the real price."""
        query = """
            SELECT pd.median AS median, pd.low AS low, pd.high AS high, pd.model_sales AS model_sales,
                   pr.amount AS amount
            FROM predictions pd
            JOIN purchases pr ON pr.player_id = pd.player_id
            ORDER BY pr.purchased_at DESC, pr.id DESC
            LIMIT %s
        """
        return self.execute_query(query, (limit,), fetch_all=True)
