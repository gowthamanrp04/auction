from typing import Optional, Tuple, List, Dict
from models.player import Player
from models.purchase import Purchase
from repositories.player_repository import PlayerRepository
from repositories.team_repository import TeamRepository
from repositories.purchase_repository import PurchaseRepository
import random
import threading
import logging
from config import Config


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
        # Serialises state-changing operations so concurrent bids can't double-sell
        self._lock = threading.RLock()
    
    def load_players(self, status: str = "available") -> List[Player]:
        """Load players by status and shuffle them."""
        players = self.player_repo.get_by_status(status)
        random.shuffle(players)
        self.available_players = players
        self.logger.info(f"Loaded and shuffled {len(players)} players with status '{status}'")
        return players
    
    def select_next_player(self) -> Optional[Player]:
        """Select next player for auction by popping from the list."""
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
        
        # Select next player (remove from list to avoid repetition)
        self.current_player = self.available_players.pop()
        self.logger.info(f"Selected player: {self.current_player.player_name}. Remaining in batch: {len(self.available_players)}")
        return self.current_player
    
    def get_current_player(self) -> Optional[Player]:
        """Get current player in auction."""
        return self.current_player
    
    def skip_player(self) -> Optional[Player]:
        """Mark current player as not interested and select next."""
        with self._lock:
            return self._skip_player_locked()

    def _skip_player_locked(self) -> Optional[Player]:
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
        total_players = self.purchase_repo.count_by_team(team_name)
        
        # Player attributes
        p_category = player.category.lower()
        p_type = player.type.lower()
        
        # Maximum limits (always enforced)
        if total_players >= Config.MAX_SQUAD_SIZE:
            return False, f"You have reached the maximum squad limit of {Config.MAX_SQUAD_SIZE} players."
        
        if "overseas" in p_type and counts.get("overseas", 0) >= Config.MAX_OVERSEAS_PLAYERS:
            return False, f"You cannot buy more than {Config.MAX_OVERSEAS_PLAYERS} overseas players."
        
        # Minimum requirements check (Remaining Slots Logic)
        # Calculate if buying this player leaves enough slots to meet all minimums
        remaining_slots = Config.MAX_SQUAD_SIZE - (total_players + 1)
        
        # Define minimum requirements
        requirements = {
            "uncapped": Config.MIN_UNCAPPED_PLAYERS,
            "wicket_keeper": Config.MIN_WICKET_KEEPERS,
            "batsman": Config.MIN_BATSMEN,
            "bowler": Config.MIN_BOWLERS,
            "allrounder": Config.MIN_ALLROUNDERS
        }
        
        # Determine which requirements the current player fulfills
        player_fulfills = []
        if "uncapped" in p_type:
            player_fulfills.append("uncapped")
        if "wicket" in p_category:
            player_fulfills.append("wicket_keeper")
            
        # Role logic: All-Rounder is exclusive
        if "all" in p_category and "rounder" in p_category:
            player_fulfills.append("allrounder")
        else:
            if "batter" in p_category:
                player_fulfills.append("batsman")
            if "bowler" in p_category:
                player_fulfills.append("bowler")
        
        # Calculate deficits for each requirement AFTER buying this player
        deficits = {}
        total_deficit = 0
        
        for req_cat, min_count in requirements.items():
            current_count = counts.get(req_cat, 0)
            
            # If this player fulfills this requirement, add 1 to the count
            if req_cat in player_fulfills:
                current_count += 1
            
            # Calculate remaining deficit
            deficit = max(0, min_count - current_count)
            if deficit > 0:
                deficits[req_cat] = deficit
                total_deficit += deficit
        
        # Check if remaining slots can cover all deficits
        if total_deficit > remaining_slots:
            # Build detailed error message
            deficit_details = []
            for cat, deficit_count in deficits.items():
                category_name = cat.replace("_", " ").title()
                deficit_details.append(f"{deficit_count} {category_name}")
            
            deficit_str = ", ".join(deficit_details)
            
            return False, (
                f"Cannot buy this player. After this purchase, you'll have {remaining_slots} slots left "
                f"but still need {total_deficit} specific players: {deficit_str}. "
                f"You must buy players that fulfill these requirements first."
            )
        
        return True, None

    def get_remaining_requirements(self, team_name: str) -> Dict[str, int]:
        """Get remaining requirements for a team."""
        counts = self.purchase_repo.get_category_counts(team_name)
        
        # Minimum requirements
        requirements = {
            "uncapped": Config.MIN_UNCAPPED_PLAYERS,
            "wicket_keeper": Config.MIN_WICKET_KEEPERS,
            "batsman": Config.MIN_BATSMEN,
            "bowler": Config.MIN_BOWLERS,
            "allrounder": Config.MIN_ALLROUNDERS
        }
        
        remaining = {}
        for category, min_count in requirements.items():
            current_count = counts.get(category, 0)
            if current_count < min_count:
                remaining[category] = min_count - current_count
                
        return remaining
    
    def purchase_player(self, player_id: int, team_name: str, bid_amount: int) -> Tuple[bool, Optional[str]]:
        """Execute player purchase."""
        with self._lock:
            return self._purchase_player_locked(player_id, team_name, bid_amount)

    def _purchase_player_locked(self, player_id: int, team_name: str, bid_amount: int) -> Tuple[bool, Optional[str]]:
        # Get player
        player = self.player_repo.get_by_id(player_id)
        if not player:
            return False, "Player not found"

        # A concurrent request may already have sold this player / moved on
        if player.status == "sold" or not self.current_player or self.current_player.id != player_id:
            return False, "Player is no longer up for auction"
        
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
        
        # Select next player (this checks if reload is needed)
        self.select_next_player()
        
        return True, None
