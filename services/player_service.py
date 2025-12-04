from typing import List, Optional
from models.player import Player
from repositories.player_repository import PlayerRepository
import logging


class PlayerService:
    """Service for player-related business logic."""
    
    def __init__(self, player_repository: PlayerRepository):
        """Initialize with player repository."""
        self.player_repo = player_repository
        self.logger = logging.getLogger(__name__)
    
    def get_available_players(self) -> List[Player]:
        """Get all available players."""
        players = self.player_repo.get_by_status("available")
        self.logger.info(f"Loaded {len(players)} available players")
        return players
    
    def get_unsold_players(self) -> List[Player]:
        """Get all unsold players."""
        players = self.player_repo.get_by_status("unsold")
        self.logger.info(f"Loaded {len(players)} unsold players")
        return players
    
    def get_player_by_id(self, player_id: int) -> Optional[Player]:
        """Get player by ID."""
        return self.player_repo.get_by_id(player_id)
    
    def mark_as_sold(self, player_id: int) -> None:
        """Mark player as sold."""
        # Verify player exists
        player = self.player_repo.get_by_id(player_id)
        if not player:
            raise ValueError(f"Player ID {player_id} does not exist")
        
        self.player_repo.update_status(player_id, "sold")
        self.logger.info(f"Player {player_id} marked as sold")
    
    def mark_as_unsold(self, player_id: int) -> None:
        """Mark player as unsold."""
        self.player_repo.update_status(player_id, "unsold")
        self.logger.info(f"Player {player_id} marked as unsold")
    
    def get_all_players(self) -> List[Player]:
        """Get all players regardless of status."""
        return self.player_repo.get_all()
