"""Shared utility functions for LexTool."""
from __future__ import annotations

from typing import Optional


def format_price(value: Optional[float]) -> str:
    """Format price value for display in Discord messages.
    
    Args:
        value: Price value to format, or None
        
    Returns:
        Formatted price string with 2 decimal places, or "-" if None
        
    Examples:
        >>> format_price(136.76)
        '136.76'
        >>> format_price(None)
        '-'
        >>> format_price(100)
        '100.00'
    """
    if value is None:
        return "-"
    try:
        return f"{value:.2f}"
    except Exception:
        return str(value)


def parse_decimal(value: str) -> Optional[float]:
    """Parse decimal from string handling both EU and US formats.
    
    Supports formats:
    - European: 1.234,56 or 127,46
    - US: 1,234.56 or 127.46
    - Simple: 127.46 or 127,46
    
    Args:
        value: String representation of a decimal number
        
    Returns:
        Parsed float value, or None if parsing fails
        
    Examples:
        >>> parse_decimal("127,46")
        127.46
        >>> parse_decimal("1.234,56")
        1234.56
        >>> parse_decimal("1,234.56")
        1234.56
        >>> parse_decimal("127.46")
        127.46
    """
    if not value:
        return None
    try:
        # Handle different decimal separators
        if "," in value and "." in value:
            # Both present - assume period is thousands separator (European format)
            normalized = value.replace(".", "").replace(",", ".")
        elif "," in value:
            # Only comma - treat as decimal separator (European format)
            normalized = value.replace(",", ".")
        else:
            # Only period or neither - treat as decimal separator (US format)
            normalized = value
        return float(normalized)
    except Exception:
        return None
