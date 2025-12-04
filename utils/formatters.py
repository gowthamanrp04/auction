def format_price(price: int) -> str:
    """Format price in rupees to human-readable string."""
    if price >= 10000000:  # 1 Crore
        return f"₹{(price / 10000000):.2f} Cr".replace('.00', '')
    elif price >= 100000:  # 1 Lakh
        return f"₹{(price / 100000):.2f} L".replace('.00', '')
    else:
        return f"₹{price}"


def parse_price(price_str: str) -> int:
    """Parse price string (e.g., '50 L', '1.5 CR') to integer rupees."""
    price_str = price_str.strip().upper()
    
    if price_str.endswith("L"):
        return int(float(price_str[:-1]) * 100000)
    elif price_str.endswith("CR"):
        return int(float(price_str[:-2]) * 10000000)
    else:
        return int(price_str)
