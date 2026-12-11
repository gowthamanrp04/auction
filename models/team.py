from dataclasses import dataclass
from typing import Optional


@dataclass
class Team:
    """Team model representing an IPL franchise."""
    
    id: int
    name: str
    wallet: int  # Amount in rupees
    password_hash: Optional[str] = None
    role: str = 'user' # 'user' or 'admin'
    
    def to_dict(self, include_password_hash: bool = False) -> dict:
        """Convert team to dictionary for JSON serialization."""
        data = {
            'id': self.id,
            'name': self.name,
            'wallet': self.wallet,
            'role': self.role
        }
        if include_password_hash:
            data['password_hash'] = self.password_hash
        return data
    
    @staticmethod
    def from_dict(data: dict) -> 'Team':
        """Create Team instance from dictionary."""
        return Team(
            id=data['id'],
            name=data['name'],
            wallet=data['wallet'],
            password_hash=data.get('password_hash'),
            role=data.get('role', 'user')
        )
    
    def can_afford(self, amount: int) -> bool:
        """Check if team can afford the given amount."""
        return self.wallet >= amount
    
    def deduct(self, amount: int) -> None:
        """Deduct amount from wallet."""
        if not self.can_afford(amount):
            raise ValueError(f"Insufficient funds. Wallet: {self.wallet}, Required: {amount}")
        self.wallet -= amount
