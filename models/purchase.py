from dataclasses import dataclass
from datetime import datetime
from typing import Optional


@dataclass
class Purchase:
    """Purchase model representing a player purchase transaction."""
    
    id: Optional[int]
    player_id: int
    team_name: str
    amount: int
    purchased_at: Optional[datetime] = None
    
    def to_dict(self) -> dict:
        """Convert purchase to dictionary for JSON serialization."""
        return {
            'id': self.id,
            'player_id': self.player_id,
            'team_name': self.team_name,
            'amount': self.amount,
            'purchased_at': self.purchased_at.isoformat() if self.purchased_at else None
        }
    
    @staticmethod
    def from_dict(data: dict) -> 'Purchase':
        """Create Purchase instance from dictionary."""
        purchased_at = data.get('purchased_at')
        if isinstance(purchased_at, str):
            purchased_at = datetime.fromisoformat(purchased_at)
        
        return Purchase(
            id=data.get('id'),
            player_id=data['player_id'],
            team_name=data['team_name'],
            amount=data['amount'],
            purchased_at=purchased_at
        )
