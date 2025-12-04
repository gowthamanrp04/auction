from typing import Optional, Tuple, List
from models.player import Player
from models.purchase import Purchase
from repositories.player_repository import PlayerRepository
from repositories.team_repository import TeamRepository
from repositories.purchase_repository import PurchaseRepository
import random
import logging


class AuctionService:
    """Service for auction-related business logic."""
    
    def __init__(
        self,
        player_repository: PlayerRepository,
        team_repository: TeamRepository,
        purchase_repository: PurchaseRepository
    ):
        """Initialize with repositories."""
        self.player_repo = player_repository
        self.team_repo = team_repository
        self.purchase_repo = purchase_repository
        self.logger = logging.getLogger(__name__)
        
        # Current auction state
        self.current_player: Optional[Player] = None
        self.available_players: List[Player] = []
    
    def load_players(self, status: str = "available") -> List[Player]:
        """Load players by status."""
        players = self.player_repo.get_by_status(status)
        self.available_players = players
        return players
    
    def select_next_player(self) -> Optional[Player]:
        """Select next random player for auction."""
        # Load available players if empty
        if not self.available_players:
            self.load_players("available")
        
        # Try unsold if no available
        if not self.available_players:
            self.load_players("unsold")
        
        # No players left
        if not self.available_players:
            self.current_player = None
            return None
        
        # Select random player
        self.current_player = random.choice(self.available_players)
        self.logger.info(f"Selected player: {self.current_player.player_name}")
        return self.current_player
    
    def get_current_player(self) -> Optional[Player]:
        """Get current player in auction."""
        return self.current_player
    
    def skip_player(self) -> Optional[Player]:
        """Mark current player as not interested and select next."""
        if self.current_player:
            self.player_repo.update_status(self.current_player.id, "unsold")
            self.logger.info(f"Player {self.current_player.player_name} marked as unsold")
        
        return self.select_next_player()
    
    def validate_purchase(self, player: Player, team_name: str, bid_amount: int) -> Tuple[bool, Optional[str]]:
        """Validate if purchase is allowed based on IPL rules."""
        # Check wallet balance
        wallet = self.team_repo.get_wallet_balance(team_name)
        if wallet < bid_amount:
            return False, "Insufficient funds"
        
        # Check bid amount vs base price
        if bid_amount < player.base_price:
            return False, f"Bid must be at least ₹{player.base_price}"
        
        # Get squad composition
        counts = self.purchase_repo.get_category_counts(team_name)
        total_players = sum(counts.values())
        category = player.category.lower()
        
        # Maximum limits (always enforced)
        if total_players >= 25:
            return False, "You have reached the maximum squad limit of 25 players."
        
        if category == "overseas" and counts.get("overseas", 0) >= 8:
            return False, "You cannot buy more than 8 overseas players."
        
        # Early auction (free buy mode) - no minimum requirements
        if total_players < 16:
            return True, None
        
        # Mid auction (16-19 players) - still free buy
        if 16 <= total_players < 20:
            return True, None
        
        # Final auction (strict mode) - enforce minimum requirements
        if total_players >= 20:
            if counts.get("uncapped", 0) < 2 and category != "uncapped":
                return False, "You must buy at least 2 uncapped players."
            
            if counts.get("wicket_keeper", 0) < 2 and category != "wicket_keeper":
                return False, "You must buy at least 2 wicket keepers."
            
            if counts.get("batsman", 0) < 3 and category != "batsman":
                return False, "You must buy at least 3 batsmen."
            
            if counts.get("bowler", 0) < 3 and category != "bowler":
                return False, "You must buy at least 3 bowlers."
            
            if counts.get("allrounder", 0) < 2 and category != "allrounder":
                return False, "You must buy at least 2 all-rounders."
        
        return True, None
    
    def purchase_player(self, player_id: int, team_name: str, bid_amount: int) -> Tuple[bool, Optional[str]]:
        """Execute player purchase."""
        # Get player
        player = self.player_repo.get_by_id(player_id)
        if not player:
            return False, "Player not found"
        
        # Validate purchase
        is_valid, error_message = self.validate_purchase(player, team_name, bid_amount)
        if not is_valid:
            return False, error_message
        
        # Create purchase record
        purchase = Purchase(
            id=None,
            player_id=player_id,
            team_name=team_name,
            amount=bid_amount
        )
        self.purchase_repo.create(purchase)
        
        # Mark player as sold
        self.player_repo.update_status(player_id, "sold")
        
        # Deduct from wallet
        self.team_repo.update_wallet(team_name, bid_amount)
        
        self.logger.info(f"Player {player.player_name} sold to {team_name} for {bid_amount}")
        
        # Reset current player
        self.current_player = None
        
        # Reload available players
        self.load_players("available")
        if not self.available_players:
            self.load_players("unsold")
            
        # Select next player immediately
        self.select_next_player()
        
        return True, None
