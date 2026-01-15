from __future__ import annotations

import re
from dataclasses import dataclass
from typing import Dict, Any, Optional

import gspread
from google.oauth2.service_account import Credentials

from .utils import parse_decimal


@dataclass
class SheetRecord:
    lookup_value: str  # Can be customer number or order number
    data: Dict[str, Any]


class SheetsClient:
    def __init__(
        self,
        service_account_json_path: str,
        sheet_id: str,
        worksheet_title: str,
        customer_number_column: str,
        order_number_column: str = "order_number",
    ) -> None:
        scopes = [
            # Write access to spreadsheets is required for update_cell
            "https://www.googleapis.com/auth/spreadsheets",
            # Drive read is sufficient to open by key; keep as is
            "https://www.googleapis.com/auth/drive.readonly",
        ]
        credentials = Credentials.from_service_account_file(
            service_account_json_path, scopes=scopes
        )
        gc = gspread.authorize(credentials)
        self._sheet = gc.open_by_key(sheet_id)
        self._ws = self._sheet.worksheet(worksheet_title)
        self._customer_number_column = customer_number_column
        self._order_number_column = order_number_column

    def _normalize_sheet_data(self, row: Dict[str, Any]) -> Dict[str, Any]:
        """Normalize data from Google Sheets to handle decimal separators correctly."""
        normalized = {}
        for key, value in row.items():
            if isinstance(value, (int, float)):
                # Keep numeric values as-is
                normalized[key] = value
            elif isinstance(value, str):
                # Handle string values that might be numbers with comma decimal separators
                value_str = value.strip()
                
                # Skip if it looks like a date (contains multiple dots or slashes)
                if self._looks_like_date(value_str):
                    normalized[key] = value_str
                    continue
                
                # More precise number detection
                if self._looks_like_number(value_str):
                    parsed_value = parse_decimal(value_str.replace("€", "").replace("$", "").replace("£", "").strip())
                    if parsed_value is not None:
                        normalized[key] = parsed_value
                    else:
                        normalized[key] = value_str
                else:
                    # Not a number, keep as string
                    normalized[key] = value_str
            else:
                # Other types, keep as-is
                normalized[key] = value
        return normalized

    def _looks_like_date(self, value_str: str) -> bool:
        """Check if a string looks like a date.
        
        Uses regex patterns to detect common date formats to avoid
        incorrectly parsing dates as numbers.
        
        Args:
            value_str: String to check
            
        Returns:
            True if string matches common date patterns, False otherwise
        """
        # Check for common date patterns
        date_patterns = [
            r'\d{1,2}[./-]\d{1,2}[./-]\d{2,4}',  # DD/MM/YYYY, DD.MM.YYYY, etc.
            r'\d{4}[./-]\d{1,2}[./-]\d{1,2}',    # YYYY/MM/DD, YYYY.MM.DD, etc.
        ]
        for pattern in date_patterns:
            if re.match(pattern, value_str):
                return True
        return False

    def _looks_like_number(self, value_str: str) -> bool:
        """Check if a string looks like a number.
        
        More precise than isdigit(), handles decimal separators and currency symbols.
        Avoids false positives on dates by checking separator patterns.
        
        Args:
            value_str: String to check
            
        Returns:
            True if string appears to be a numeric value, False otherwise
        """
        if not value_str:
            return False
        
        # Remove common currency symbols and whitespace
        cleaned = value_str.replace("€", "").replace("$", "").replace("£", "").strip()
        
        # Check if it's a valid number format
        # Pattern for numbers with optional decimal separators
        number_pattern = r'^[\d,.\s]+$'
        
        if not re.match(number_pattern, cleaned):
            return False
        
        # Count separators to avoid dates
        comma_count = cleaned.count(',')
        period_count = cleaned.count('.')
        
        # If it has both comma and period, it's likely a number with thousands separator
        if comma_count > 0 and period_count > 0:
            return True
        
        # If it has only one separator, check if it makes sense as a decimal
        if comma_count == 1 and period_count == 0:
            # European format: 123,45
            parts = cleaned.split(',')
            if len(parts) == 2 and len(parts[1]) <= 2:  # Max 2 decimal places
                return True
        
        if period_count == 1 and comma_count == 0:
            # US format: 123.45
            parts = cleaned.split('.')
            if len(parts) == 2 and len(parts[1]) <= 2:  # Max 2 decimal places
                return True
        
        # If no separators, check if it's all digits
        if comma_count == 0 and period_count == 0:
            return cleaned.replace(" ", "").isdigit()
        
        return False

    def get_by_customer_number(self, customer_number: str) -> Optional[SheetRecord]:
        """Look up record by customer number (legacy method)."""
        rows = self._ws.get_all_records()
        for row in rows:
            value = str(row.get(self._customer_number_column, "")).strip()
            if value == str(customer_number).strip():
                normalized_data = self._normalize_sheet_data(row)
                return SheetRecord(lookup_value=value, data=normalized_data)
        return None

    def get_by_order_number(self, order_number: str) -> Optional[SheetRecord]:
        """Look up record by order number."""
        rows = self._ws.get_all_records()
        for row in rows:
            value = str(row.get(self._order_number_column, "")).strip()
            if value == str(order_number).strip():
                normalized_data = self._normalize_sheet_data(row)
                return SheetRecord(lookup_value=value, data=normalized_data)
        return None

    def _find_row_index_by_order_number(self, order_number: str) -> Optional[int]:
        """Return the 1-based row index in the worksheet for the given order number.
        Header is assumed on row 1, so first data row is 2. get_all_records()
        returns data rows in order; we can map index -> row number.
        """
        order_number_str = str(order_number).strip()
        records = self._ws.get_all_records()
        for idx, row in enumerate(records, start=2):  # start=2 to account for header
            if str(row.get(self._order_number_column, "")).strip() == order_number_str:
                return idx
        return None

    def _find_column_index_by_title(self, title: str) -> Optional[int]:
        """Return the 1-based column index for a header title (exact match)."""
        headers = self._ws.row_values(1)
        for col_idx, header in enumerate(headers, start=1):
            if str(header).strip() == str(title).strip():
                return col_idx
        return None

    def set_in_lexoffice_status(self, *, order_number: str, value: str = "Ja", column_title: str = "In LexOffice") -> bool:
        """Set the 'In LexOffice' status for a row identified by order number.

        Returns True if the update was applied, False otherwise.
        """
        row_index = self._find_row_index_by_order_number(order_number)
        if row_index is None:
            return False
        col_index = self._find_column_index_by_title(column_title)
        if col_index is None:
            return False
        self._ws.update_cell(row_index, col_index, value)
        return True