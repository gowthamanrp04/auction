from typing import Tuple, Optional

def validate_bid_amount(bid_amount: str, current_price: int, wallet_balance: int) -> Tuple[bool, Optional[str]]:
    """
    Validate the bid amount.
    
    Args:
        bid_amount: The bid amount as a string (from form input).
        current_price: The current base price or last bid of the player.
        wallet_balance: The current wallet balance of the team.
        
    Returns:
        Tuple[bool, Optional[str]]: (is_valid, error_message)
    """
    try:
        amount = int(bid_amount)
    except ValueError:
        return False, "Bid amount must be a valid number."

    if amount <= 0:
        return False, "Bid amount must be positive."

    if amount < current_price:
        return False, f"Bid must be at least ₹{current_price}."

    if amount > wallet_balance:
        return False, "Insufficient funds in wallet."

    return True, None
