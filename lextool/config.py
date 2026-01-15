from __future__ import annotations

import json
import os
from dataclasses import dataclass
from pathlib import Path
from typing import Optional

from dotenv import load_dotenv


@dataclass(frozen=True)
class Settings:
    lexoffice_api_token: str
    lexoffice_base_url: str
    lexoffice_contact_id: str
    lexoffice_category_id: str

    google_sa_json_path: str
    google_sheet_id: str
    google_sheet_tab: str
    google_sheet_customer_number_column: str
    google_sheet_order_number_column: str

    invoices_dir: str
    state_db_path: str
    dry_run: bool
    log_level: str
    price_difference_behavior: str  # one of: 'skip', 'sheets', 'pdf'
    check_sheets_on_skip: bool
    csv_output: bool
    
    # Advanced configuration
    api_delay_seconds: float
    default_tax_rate: int
    default_vendor_name: str


def _str_bool(value: Optional[str], default: bool) -> bool:
    if value is None:
        return default
    return value.strip().lower() in {"1", "true", "yes", "on"}


def load_settings(env_path: Optional[str] = None) -> Settings:
    if env_path:
        load_dotenv(env_path)
    else:
        load_dotenv()

    behavior = os.getenv("PRICE_DIFFERENCE_BEHAVIOR", "sheets").strip().lower()
    if behavior not in {"skip", "sheets", "pdf"}:
        behavior = "sheets"

    return Settings(
        lexoffice_api_token=os.getenv("LEXOFFICE_API_TOKEN", ""),
        lexoffice_base_url=os.getenv("LEXOFFICE_BASE_URL", "https://api.lexoffice.io"),
        lexoffice_contact_id=os.getenv("LEXOFFICE_CONTACT_ID", ""),
        lexoffice_category_id=os.getenv("LEXOFFICE_CATEGORY_ID", "97938aa5-c5a7-4d31-bdac-a19209ba432e"),
        google_sa_json_path=os.getenv("GOOGLE_SA_JSON_PATH", "service_account.json"),
        google_sheet_id=os.getenv("GOOGLE_SHEET_ID", ""),
        google_sheet_tab=os.getenv("GOOGLE_SHEET_TAB", "Customers"),
        google_sheet_customer_number_column=os.getenv(
            "GOOGLE_SHEET_CUSTOMER_NUMBER_COLUMN", "customer_number"
        ),
        google_sheet_order_number_column=os.getenv(
            "GOOGLE_SHEET_ORDER_NUMBER_COLUMN", "order_number"
        ),
        invoices_dir=os.getenv("INVOICES_DIR", "Invoices"),
        state_db_path=os.getenv("STATE_DB_PATH", ".state/state.json"),
        dry_run=_str_bool(os.getenv("DRY_RUN"), True),
        log_level=os.getenv("LOG_LEVEL", "INFO"),
        price_difference_behavior=behavior,
        check_sheets_on_skip=_str_bool(os.getenv("CHECK_SHEETS_ON_SKIP"), False),
        csv_output=_str_bool(os.getenv("CSV_OUTPUT"), False),
        api_delay_seconds=float(os.getenv("API_DELAY_SECONDS", "3")),
        default_tax_rate=int(os.getenv("DEFAULT_TAX_RATE", "19")),
        default_vendor_name=os.getenv("DEFAULT_VENDOR_NAME", "Zalando"),
    )


def ensure_directories(settings: Settings) -> None:
    Path(settings.invoices_dir).mkdir(parents=True, exist_ok=True)
    state_path = Path(settings.state_db_path)
    state_path.parent.mkdir(parents=True, exist_ok=True)
    if not state_path.exists():
        state_path.write_text(json.dumps({"processed_files": []}, ensure_ascii=False))



