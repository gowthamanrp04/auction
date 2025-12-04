from dataclasses import dataclass


@dataclass
class Team:
    """Team model representing an IPL franchise."""
    
    id: int
    name: str
    wallet: int  # Amount in rupees
    
    def to_dict(self) -> dict:
        """Convert team to dictionary for JSON serialization."""
        return {
            'id': self.id,
            'name': self.name,
            'wallet': self.wallet
        }
    
    @staticmethod
    def from_dict(data: dict) -> 'Team':
        """Create Team instance from dictionary."""
        return Team(
            id=data['id'],
            name=data['name'],
            wallet=data['wallet']
        )
    
    def can_afford(self, amount: int) -> bool:
        """Check if team can afford the given amount."""
        return self.wallet >= amount
    
    def deduct(self, amount: int) -> None:
        """Deduct amount from wallet."""
        if not self.can_afford(amount):
            raise ValueError(f"Insufficient funds. Wallet: {self.wallet}, Required: {amount}")
        self.wallet -= amount
