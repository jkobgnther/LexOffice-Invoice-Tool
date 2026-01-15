from __future__ import annotations

from dataclasses import dataclass
from pathlib import Path
from typing import Optional, Dict, Any

import re
from pdfminer.high_level import extract_text

from .utils import parse_decimal


@dataclass
class ParsedInvoice:
    file_path: Path
    invoice_number: Optional[str]
    customer_number: Optional[str]
    order_number: Optional[str]
    invoice_date: Optional[str]
    total_gross: Optional[float]
    currency: Optional[str]
    item_name: Optional[str]  # Extracted from PDF if possible
    raw_text: str


# Multiple patterns for each field to handle different invoice formats
INVOICE_NO_PATTERNS = [
    re.compile(r"(?:Invoice\s*No\.|Rechnungsnummer\.?|Invoice Number|Bill\s*No\.)\s*[:#]?\s*([A-Z0-9\-/]+)", re.IGNORECASE),
    re.compile(r"(?:No\.|Nr\.|Number)\s*[:#]?\s*([A-Z0-9\-/]+)", re.IGNORECASE),
    re.compile(r"([A-Z]{2,4}[-/]\d{4,8})", re.IGNORECASE),  # Common invoice number formats like INV-2024-001
    re.compile(r"(\d{4,8}[-/][A-Z0-9]+)", re.IGNORECASE),  # Another common format
]

CUSTOMER_NO_PATTERNS = [
    re.compile(r"(?:Customer\s*No\.|Kundennummer|Customer Number|Client\s*No\.)\s*[:#]?\s*([A-Z0-9\-/]+)", re.IGNORECASE),
    re.compile(r"(?:Customer\s*ID|Kunden\s*ID|Client\s*ID)\s*[:#]?\s*([A-Z0-9\-/]+)", re.IGNORECASE),
    re.compile(r"(?:Account|Konto)\s*[:#]?\s*([A-Z0-9\-/]+)", re.IGNORECASE),
]

ORDER_NO_PATTERNS = [
    re.compile(r"(?:Order\s*No\.|Bestellnummer|Order Number|Order\s*ID)\s*[:#]?\s*([A-Z0-9\-/]+)", re.IGNORECASE),
    re.compile(r"(?:Order|Bestellung)\s*[:#]?\s*([A-Z0-9\-/]+)", re.IGNORECASE),
]

DATE_PATTERNS = [
    re.compile(r"(?:Invoice\s*from)\s*([0-9]{1,2}-[A-Za-z]{3}-[0-9]{4})", re.IGNORECASE),  # "Invoice from 22-May-2025"
    re.compile(r"(?:Invoice\s*Date|Rechnungsdatum|Date|Datum|Invoice\s*from)\s*[:#]?\s*([0-9]{1,2}[./-][0-9]{1,2}[./-][0-9]{2,4})", re.IGNORECASE),
    re.compile(r"([0-9]{1,2}-[A-Za-z]{3}-[0-9]{4})", re.IGNORECASE),  # Any DD-MMM-YYYY format
    re.compile(r"([0-9]{1,2}[./-][0-9]{1,2}[./-][0-9]{2,4})", re.IGNORECASE),  # Any date format
    re.compile(r"([0-9]{4}[./-][0-9]{1,2}[./-][0-9]{1,2})", re.IGNORECASE),  # YYYY-MM-DD format
]

TOTAL_PATTERNS = [
    re.compile(r"(?:Total\s*EUR)\s*([0-9]+[.,][0-9]{2})", re.IGNORECASE),  # "Total EUR 136.76"
    re.compile(r"(?:Total\s*EUR)\s*(?:\d+\s*%)?\s*([0-9]+[.,][0-9]{2})", re.IGNORECASE),  # "Total EUR" with percentage in between
    re.compile(r"(?:Total|Gesamt|Sum|Betrag|Amount\s*Due|Brutto)\s*[:#]?\s*([0-9]+[.,][0-9]{2})\s*([A-Z]{3})?", re.IGNORECASE),
    re.compile(r"([0-9]+[.,][0-9]{2})\s*(?:EUR|€|USD|\$|GBP)", re.IGNORECASE),
    re.compile(r"(?:Net|Brutto|Gross)\s*[:#]?\s*([0-9]+[.,][0-9]{2})", re.IGNORECASE),
]

ITEM_NAME_PATTERNS = [
    re.compile(r"Product\s*[:#]?\s*(.+?)(?:\n|$)", re.IGNORECASE),  # "Product: Item Name"
    re.compile(r"([A-Z0-9\s\-]+(?:Trainers?|Shoes?|Clothing|Accessories?))", re.IGNORECASE),  # Product codes with descriptions
    re.compile(r"([A-Z]{2,6}\s*[A-Z0-9\s\-]+)", re.IGNORECASE),  # Product codes like "U9060 UNISEX - Trainers - black - 42.5"
]




def _normalize_date(date_str: Optional[str]) -> Optional[str]:
    """Convert date from various formats to YYYY-MM-DD format.
    
    Supports formats:
    - DD-MMM-YYYY (e.g., "22-May-2025")
    - DD/MM/YYYY, DD-MM-YYYY, DD.MM.YYYY
    - YYYY-MM-DD (already normalized)
    
    Args:
        date_str: Date string in various formats
        
    Returns:
        Date string in YYYY-MM-DD format, or original string if parsing fails
    """
    if not date_str:
        return None
    
    try:
        # Handle "22-May-2025" format
        if "-" in date_str and len(date_str.split("-")) == 3:
            parts = date_str.split("-")
            if len(parts[1]) == 3:  # Month abbreviation
                day, month_abbr, year = parts
                
                # Month abbreviation mapping
                month_map = {
                    'jan': '01', 'feb': '02', 'mar': '03', 'apr': '04',
                    'may': '05', 'jun': '06', 'jul': '07', 'aug': '08',
                    'sep': '09', 'oct': '10', 'nov': '11', 'dec': '12'
                }
                
                month_num = month_map.get(month_abbr.lower())
                if month_num:
                    return f"{year}-{month_num}-{day.zfill(2)}"
        
        # Handle other formats (DD/MM/YYYY, DD-MM-YYYY, etc.)
        import re
        date_match = re.match(r'(\d{1,2})[./-](\d{1,2})[./-](\d{2,4})', date_str)
        if date_match:
            day, month, year = date_match.groups()
            if len(year) == 2:
                year = f"20{year}"  # Assume 20xx for 2-digit years
            return f"{year}-{month.zfill(2)}-{day.zfill(2)}"
            
    except Exception:
        pass
    
    return date_str  # Return original if can't parse


def _find_first_match(patterns: list, text: str) -> Optional[str]:
    """Find the first match from a list of regex patterns.
    
    Args:
        patterns: List of compiled regex patterns to try
        text: Text to search in
        
    Returns:
        First captured group from the first matching pattern, or None if no match
    """
    for pattern in patterns:
        match = pattern.search(text)
        if match:
            return match.group(1).strip()
    return None

def _find_amount_match(patterns: list, text: str) -> tuple[Optional[float], Optional[str]]:
    """Extract monetary amount from invoice text.
    
    Always scans from end and takes the last number found, as the total
    is typically at the bottom of invoices. Currency is fixed as EUR.

    Supports formats:
    - European: 127,46 or 1.234,56
    - US: 127.46 or 1,234.56
    - With optional leading minus sign
    
    Args:
        patterns: List of regex patterns (unused, kept for compatibility)
        text: Invoice text to search
        
    Returns:
        Tuple of (amount as float, currency code) or (None, None) if not found
    """
    # Regex captures numbers with optional thousands separators and exactly two decimals
    amount_regex = r'(-?(?:\d{1,3}(?:[.,]\d{3})+|\d+)[.,]\d{2})'
    last_match_str: Optional[str] = None
    for m in re.finditer(amount_regex, text):
        last_match_str = m.group(1)

    if last_match_str is None:
        return None, None

    amount = parse_decimal(last_match_str)
    if amount is None:
        return None, None

    # Currency is fixed as EUR per requirement
    return amount, "EUR"

def parse_invoice_pdf(pdf_path: Path) -> ParsedInvoice:
    text = extract_text(str(pdf_path)) or ""

    # Try multiple patterns for each field
    invoice_no = _find_first_match(INVOICE_NO_PATTERNS, text)
    customer_no = _find_first_match(CUSTOMER_NO_PATTERNS, text)
    order_no = _find_first_match(ORDER_NO_PATTERNS, text)
    raw_date = _find_first_match(DATE_PATTERNS, text)
    invoice_date = _normalize_date(raw_date)  # Normalize to YYYY-MM-DD format
    total_gross, currency = _find_amount_match(TOTAL_PATTERNS, text)
    item_name = _find_first_match(ITEM_NAME_PATTERNS, text)

    return ParsedInvoice(
        file_path=pdf_path,
        invoice_number=invoice_no,
        customer_number=customer_no,
        order_number=order_no,
        invoice_date=invoice_date,
        total_gross=total_gross,
        currency=currency,
        item_name=item_name,
        raw_text=text,
    )



