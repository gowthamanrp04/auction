import re
from dataclasses import dataclass
from typing import Optional


def type_key(value) -> str:
    """A player's type with case, spaces and punctuation ignored: 'UN CAPPED', 'Un-Capped' and 'uncapped' all match."""
    return re.sub(r'[^a-z]', '', (value or '').lower())


def is_overseas(value) -> bool:
    return 'overseas' in type_key(value)


def is_uncapped(value) -> bool:
    return 'uncapped' in type_key(value)


@dataclass
class Player:
    """Player model representing a cricket player in the auction."""
    
    id: int
    player_name: str
    category: str  # Role: Batter, Bowler, All-rounder, Wicketkeeper
    type: str  # Status: Overseas, Uncapped, Capped
    base_price: int
    status: str  # available, sold, unsold
    image_url: Optional[str] = None
    
    def to_dict(self) -> dict:
        """Convert player to dictionary for JSON serialization."""
        return {
            'id': self.id,
            'player_name': self.player_name,
            'category': self.category,
            'type': self.type,
            'price': self.base_price,
            'status': self.status,
            'image_url': self.image_url or 'https://via.placeholder.com/200?text=Player'
        }
    
    @staticmethod
    def from_dict(data: dict) -> 'Player':
        """Create Player instance from dictionary."""
        return Player(
            id=data['id'],
            player_name=data['player_name'],
            category=data['category'],
            type=data['type'],
            base_price=data.get('price', data.get('base_price', 0)),
            status=data.get('status', 'available'),
            image_url=data.get('image_url')
        )
