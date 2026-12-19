from typing import Optional, Tuple, List, Dict
from models.player import Player, is_overseas, is_uncapped
from models.purchase import Purchase
from repositories.player_repository import PlayerRepository
from repositories.team_repository import TeamRepository
from repositories.purchase_repository import PurchaseRepository
from types import SimpleNamespace
import random
import threading
import logging
from config import Config
from services.cache import state_cache


class AuctionService:
    """Service for auction-related business logic."""
    
    def __init__(
        self,
        player_repository: PlayerRepository,
        team_repository: TeamRepository,
        purchase_repository: PurchaseRepository,
        cache=None
    ):
        """Initialize with repositories."""
        self.player_repo = player_repository
        self.team_repo = team_repository
        self.purchase_repo = purchase_repository
        self.cache = cache if cache is not None else state_cache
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
            self.cache.invalidate()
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
        p_overseas, p_uncapped = is_overseas(player.type), is_uncapped(player.type)
        
        # Maximum limits (always enforced)
        if total_players >= Config.MAX_SQUAD_SIZE:
            return False, f"You have reached the maximum squad limit of {Config.MAX_SQUAD_SIZE} players."

        if p_overseas and counts.get("overseas", 0) >= Config.MAX_OVERSEAS_PLAYERS:
            return False, f"You cannot buy more than {Config.MAX_OVERSEAS_PLAYERS} overseas players."

        role = self.player_role(player)
        if role:
            limits = self.role_limits()[role]
            if counts.get(role, 0) >= limits["max"]:
                return False, f"You already have the maximum of {limits['max']} {limits['label']}."

        # Minimum requirements (remaining slots logic): after this purchase, the empty
        # slots must still be enough to fill every minimum the team is short on.
        remaining_slots = Config.MAX_SQUAD_SIZE - (total_players + 1)

        after = dict(counts)
        if role:
            after[role] = after.get(role, 0) + 1
        if p_uncapped:
            after["uncapped"] = after.get("uncapped", 0) + 1

        role_deficits = {
            r: lim["min"] - after.get(r, 0)
            for r, lim in self.role_limits().items()
            if after.get(r, 0) < lim["min"]
        }
        uncapped_deficit = max(0, Config.MIN_UNCAPPED_PLAYERS - after.get("uncapped", 0))

        # Roles are exclusive so their deficits add up; uncapped overlaps with a role,
        # so it only needs its own slots to be available.
        needed_slots = max(sum(role_deficits.values()), uncapped_deficit)
        if needed_slots > remaining_slots:
            details = [f"{n} {self.role_limits()[r]['label']}" for r, n in role_deficits.items()]
            if uncapped_deficit:
                details.append(f"{uncapped_deficit} uncapped")
            return False, (
                f"Cannot buy this player. After this purchase, you'll have {remaining_slots} slots left "
                f"but still need: {', '.join(details)}. "
                f"You must buy players that fulfill these requirements first."
            )

        return True, None

    @staticmethod
    def role_limits() -> Dict[str, Dict]:
        """Min/max per role, keyed the same way as purchase_repo.get_category_counts."""
        return {
            "wicket_keeper": {"label": "wicketkeepers", "min": Config.MIN_WICKET_KEEPERS, "max": Config.MAX_WICKET_KEEPERS},
            "batsman": {"label": "batters", "min": Config.MIN_BATSMEN, "max": Config.MAX_BATSMEN},
            "allrounder": {"label": "all-rounders", "min": Config.MIN_ALLROUNDERS, "max": Config.MAX_ALLROUNDERS},
            "bowler": {"label": "bowlers", "min": Config.MIN_BOWLERS, "max": Config.MAX_BOWLERS},
        }

    @staticmethod
    def player_role(player: Player) -> Optional[str]:
        """The single role a player fills, matching purchase_repo.get_category_counts."""
        cat = (player.category or "").lower()
        if "wicket" in cat:
            return "wicket_keeper"
        if "all" in cat and "rounder" in cat:
            return "allrounder"
        if "batter" in cat or "batsman" in cat:
            return "batsman"
        if "bowler" in cat:
            return "bowler"
        return None

    def get_remaining_requirements(self, team_name: str) -> Dict[str, int]:
        """Minimums a team still has to meet."""
        counts = self.purchase_repo.get_category_counts(team_name)
        remaining = {}
        for role, lim in self.role_limits().items():
            if counts.get(role, 0) < lim["min"]:
                remaining[role] = lim["min"] - counts.get(role, 0)
        if counts.get("uncapped", 0) < Config.MIN_UNCAPPED_PLAYERS:
            remaining["uncapped"] = Config.MIN_UNCAPPED_PLAYERS - counts.get("uncapped", 0)
        return remaining

    def get_squad_balance(self, team_name: str, counts: Optional[Dict[str, int]] = None) -> Dict[str, Dict]:
        """Count, min and max for each role plus overseas/uncapped, for the team page.

        Pass counts when the caller already has them, to skip the query."""
        if counts is None:
            counts = self.purchase_repo.get_category_counts(team_name)
        out = {r: {"label": l["label"], "count": counts.get(r, 0), "min": l["min"], "max": l["max"]}
               for r, l in self.role_limits().items()}
        out["uncapped"] = {"label": "uncapped", "count": counts.get("uncapped", 0), "min": Config.MIN_UNCAPPED_PLAYERS, "max": None}
        out["overseas"] = {"label": "overseas", "count": counts.get("overseas", 0), "min": 0, "max": Config.MAX_OVERSEAS_PLAYERS}
        return out

    def get_team_analytics(self, team_name: str) -> Dict:
        """Purchases with base prices, wallet, squad rules and anonymous league comparison."""
        rows = self.purchase_repo.get_analytics_rows(team_name)
        wallet = int(self.team_repo.get_wallet_balance(team_name))
        purchases = []
        for i, r in enumerate(rows, start=1):
            purchases.append({
                'order': i,
                'player_name': r['player_name'],
                'category': r['category'],
                'role': self.player_role(SimpleNamespace(category=r.get('category') or '')),
                'type': r['type'],
                'overseas': is_overseas(r.get('type')),
                'uncapped': is_uncapped(r.get('type')),
                'base_price': int(r['base_price'] or 0),
                'amount': int(r['amount']),
                'purchased_at': r['purchased_at'].isoformat() if r.get('purchased_at') else None,
            })
        spent = sum(p['amount'] for p in purchases)

        rules = {k: {'label': v['label'], 'min': v['min'], 'max': v['max']} for k, v in self.role_limits().items()}
        rules['uncapped'] = {'label': 'uncapped', 'min': Config.MIN_UNCAPPED_PLAYERS, 'max': None}
        rules['overseas'] = {'label': 'overseas', 'min': 0, 'max': Config.MAX_OVERSEAS_PLAYERS}

        return {
            'team': team_name,
            'wallet': wallet,
            'spent': spent,
            # The starting purse is not stored, so it is what is left plus what was spent.
            'start_purse': wallet + spent,
            'max_squad': Config.MAX_SQUAD_SIZE,
            'rules': rules,
            'purchases': purchases,
            'league': self._league_comparison(team_name),
        }

    def _league_comparison(self, team_name: str) -> Optional[Dict]:
        """Your rank and the average of the other teams. Other teams' names and figures are never returned."""
        totals = [
            {'team': t['team_name'], 'spent': int(t['spent']), 'players': int(t['players']),
             'premium': float(t['premium'] or 0)}
            for t in self.purchase_repo.get_team_totals()
        ]
        for t in totals:
            t['avg_price'] = t['spent'] / t['players'] if t['players'] else 0
        me = next((t for t in totals if t['team'] == team_name), None)
        others = [t for t in totals if t['team'] != team_name]
        if not me or not others:
            return None
        out = {'teams': len(totals), 'metrics': {}}
        for key in ('spent', 'players', 'avg_price', 'premium'):
            # Averages of per-player figures only make sense for teams that have bought someone
            pool = others if key in ('spent', 'players') else [t for t in others if t['players']]
            if not pool:
                continue
            out['metrics'][key] = {
                'you': me[key],
                'league_avg': sum(t[key] for t in pool) / len(pool),
                'rank': 1 + sum(1 for t in pool if t[key] > me[key]),
            }
        return out if len(out['metrics']) == 4 else None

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
        
        try:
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
        finally:
            # Wallets, counts and the price model have all moved on. Dropped even if a write failed
            # part-way, so nothing stale is shown.
            self.cache.invalidate()

        self.logger.info(f"Player {player.player_name} sold to {team_name} for {bid_amount}")
        
        # Reset current player
        self.current_player = None
        
        # Select next player (this checks if reload is needed)
        self.select_next_player()
        
        return True, None
