from __future__ import annotations

import json
from pathlib import Path
import csv
from datetime import datetime
from typing import Iterable, List, Dict, Any, Optional

from loguru import logger
import time

from .config import Settings
from .parser_pdf import parse_invoice_pdf, ParsedInvoice
from .client_sheets import SheetsClient, SheetRecord
from .client_lexoffice import LexofficeClient
from .discord_webhooks import send_invoice_success, send_invoice_exists, send_sheet_update_warning

import os


def _iter_pdf_files(invoices_dir: str) -> Iterable[Path]:
    """Iterate over all PDF files in the invoices directory.
    
    Args:
        invoices_dir: Path to directory containing invoice PDFs
        
    Yields:
        Path objects for each PDF file found, in sorted order
    """
    base = Path(invoices_dir)
    if not base.exists():
        return []
    for p in sorted(base.glob("**/*.pdf")):
        if p.is_file():
            yield p


def _load_state(state_path: Path) -> Dict[str, Any]:
    """Load processing state from JSON file.
    
    Args:
        state_path: Path to state file
        
    Returns:
        Dictionary containing processing state, or default state if file doesn't exist
    """
    try:
        return json.loads(state_path.read_text(encoding="utf-8"))
    except Exception:
        return {"processed_files": []}


def _save_state(state_path: Path, state: Dict[str, Any]) -> None:
    """Save processing state to JSON file.
    
    Args:
        state_path: Path to state file
        state: State dictionary to save
    """
    state_path.write_text(json.dumps(state, ensure_ascii=False, indent=2))


def _send_sheet_warning(
    order_number: Optional[str],
    invoice_number: Optional[str],
    reason: str,
) -> None:
    """Send Discord warning about sheet update failure.
    
    Args:
        order_number: Order number
        invoice_number: Invoice number
        reason: Reason for failure
    """
    try:
        send_sheet_update_warning(
            order_number=order_number,
            invoice_number=invoice_number,
            reason=reason,
        )
    except Exception as e:
        logger.warning(f"Failed to send Sheets warning webhook: {e}")


def _update_sheets_status(
    sheets: SheetsClient,
    order_number: Optional[str],
    invoice_number: Optional[str],
    context: str,
) -> None:
    """Update 'In LexOffice' status in Google Sheets with error handling.
    
    Args:
        sheets: Google Sheets client instance
        order_number: Order number to update
        invoice_number: Invoice number for error reporting
        context: Context string for logging (e.g., "existing voucher")
    """
    if not order_number:
        return
    
    try:
        updated = sheets.set_in_lexoffice_status(order_number=order_number, value="Ja")
        if updated:
            logger.info(f"Updated 'In LexOffice' status to Ja ({context})")
        else:
            logger.warning(f"Could not update 'In LexOffice' status ({context})")
            _send_sheet_warning(order_number, invoice_number, f"Row/column not found ({context})")
    except Exception as e:
        logger.warning(f"Failed to update 'In LexOffice' status ({context}): {e}")
        _send_sheet_warning(order_number, invoice_number, str(e))


def _compare_prices_and_extract_data(
    parsed_invoice: ParsedInvoice, 
    sheet_record: Optional[SheetRecord]
) -> Dict[str, Any]:
    """Compare prices between PDF and Google Sheets and extract item data."""
    comparison_data = {
        "pdf_total": parsed_invoice.total_gross,
        "pdf_currency": parsed_invoice.currency,
        "sheet_total": None,
        "sheet_currency": "EUR",  # Always EUR
        "sheet_item_name": None,
        "price_match": False,
        "price_difference": None,
    }
    
    if sheet_record and sheet_record.data:
        sheet_data = sheet_record.data
        
        # Extract item name from sheets - specific field name "ITEM"
        if "ITEM" in sheet_data and sheet_data["ITEM"]:
            comparison_data["sheet_item_name"] = str(sheet_data["ITEM"]).strip()

        # Decide which price column to use
        price_column = "Preis €"
        item_name_lower = (comparison_data["sheet_item_name"] or "").lower()
        if "giftcard" in item_name_lower and "Giftcard Preis" in sheet_data:
            price_column = "Giftcard Preis"

        # Extract price from the selected column
        if price_column in sheet_data and sheet_data[price_column] is not None:
            raw_val = sheet_data[price_column]
            try:
                if isinstance(raw_val, str):
                    token = raw_val.replace("€", "").replace("\u20ac", "").strip()
                    token = token.split(" ")[0].replace(",", ".")
                    comparison_data["sheet_total"] = float(token)
                else:
                    comparison_data["sheet_total"] = float(raw_val)
            except Exception:
                pass
        
        # Compare prices
        if comparison_data["pdf_total"] and comparison_data["sheet_total"]:
            pdf_total = comparison_data["pdf_total"]
            sheet_total = comparison_data["sheet_total"]
            comparison_data["price_match"] = abs(pdf_total - sheet_total) < 0.01  # Allow 1 cent difference
            comparison_data["price_difference"] = pdf_total - sheet_total
    
    return comparison_data


def process_all_invoices(settings: Settings) -> None:
    state_path = Path(settings.state_db_path)
    state = _load_state(state_path)
    processed: List[str] = list(state.get("processed_files", []))

    sheets = SheetsClient(
        service_account_json_path=settings.google_sa_json_path,
        sheet_id=settings.google_sheet_id,
        worksheet_title=settings.google_sheet_tab,
        customer_number_column=settings.google_sheet_customer_number_column,
        order_number_column=settings.google_sheet_order_number_column,
    )
    lex = LexofficeClient(api_token=settings.lexoffice_api_token, base_url=settings.lexoffice_base_url)

    csv_file = None
    csv_writer = None
    if getattr(settings, "csv_output", False):
        ts = datetime.now().strftime("%Y%m%d_%H%M%S")
        if not os.path.exists("CSVOutput"):
            os.makedirs("CSVOutput")
        csv_path = Path(f"CSVOutput/{ts}_export.csv")
        csv_file = csv_path.open(mode="w", encoding="utf-8", newline="")
        csv_writer = csv.writer(csv_file)
        csv_writer.writerow(["Betrag", "Verwendungszweck", "Buchungsdatum", "Empf�ngername / Absendername"])

    for pdf_path in _iter_pdf_files(settings.invoices_dir):
        if str(pdf_path) in processed:
            logger.info(f"Skipping already processed: {pdf_path}")
            continue

        logger.info(f"Parsing invoice: {pdf_path}")
        parsed = parse_invoice_pdf(pdf_path)

        sheet_record = None
        if parsed.order_number:
            sheet_record = sheets.get_by_order_number(parsed.order_number)
            logger.info(f"Found sheet record by order number: {parsed.order_number}")
        elif parsed.customer_number:
            sheet_record = sheets.get_by_customer_number(parsed.customer_number)
            logger.info(f"Found sheet record by customer number: {parsed.customer_number}")

        if not sheet_record:
            logger.warning("No order number or customer number found in PDF; skipping sheet enrichment")
            try:
                os.remove(str(pdf_path))
            except Exception:
                logger.warning("Failed to delete Invoice")
            continue

        # Compare prices and extract item data
        comparison_data = _compare_prices_and_extract_data(parsed, sheet_record)

        # Log price comparison results
        if comparison_data["pdf_total"] and comparison_data["sheet_total"]:
            if comparison_data["price_match"]:
                logger.info(f"✅ Price match: PDF {comparison_data['pdf_total']} = Sheet {comparison_data['sheet_total']}")
            else:
                logger.warning(f"⚠️ Price mismatch: PDF {comparison_data['pdf_total']} ≠ Sheet {comparison_data['sheet_total']} (diff: {comparison_data['price_difference']})")

        # Log item name from sheets
        if comparison_data["sheet_item_name"]:
            logger.info(f"📦 Item from sheets: {comparison_data['sheet_item_name']}")

        # Create comprehensive metadata for voucher
        metadata = {
            "invoiceNumber": parsed.invoice_number,
            "invoiceDate": parsed.invoice_date,
            "pdfFileName": pdf_path.name,
            "pdfData": {
                "total": parsed.total_gross,
                "currency": parsed.currency,
                "customerNumber": parsed.customer_number,
                "orderNumber": parsed.order_number,
            },
            "sheetData": sheet_record.data if sheet_record else None,
            "comparison": comparison_data,
        }

        logger.info("Creating salesinvoice voucher in Lexoffice")

        # Check for existing voucher by invoice number to prevent duplicates
        try:
            existing = lex.find_existing_voucher_by_number(
                voucher_number=parsed.invoice_number,
                voucher_types=["purchaseinvoice", "invoice"],
                voucher_status="any",
                voucher_date_from="2023-03-01",
            )
        except Exception as e:
            existing = None
            logger.warning(f"Voucher list lookup failed: {e}")

        if existing:
            logger.info(f"Found existing voucher for invoice {parsed.invoice_number}; skipping creation")
            processed.append(str(pdf_path))
            state["processed_files"] = processed
            _save_state(state_path, state)
            if settings.check_sheets_on_skip:
                _update_sheets_status(sheets, parsed.order_number, parsed.invoice_number, "existing voucher")
            logger.info("Completed invoice processing")
            try:
                price_parsed = parsed.total_gross
                price_sheet = comparison_data.get("sheet_total")
                send_invoice_exists(
                    order_number=parsed.order_number,
                    invoice_number=parsed.invoice_number,
                    price_parsed=price_parsed,
                    price_sheet=price_sheet,
                    currency=parsed.currency or comparison_data.get("sheet_currency") or "EUR",
                )
            except Exception as e:
                logger.warning(f"Failed to send Discord webhook: {e}")
            continue

        # Resolve monetary values based on configured behavior when there is a price difference
        sheet_total = comparison_data.get("sheet_total")
        pdf_total = parsed.total_gross
        price_match = comparison_data.get("price_match")

        behavior = settings.price_difference_behavior
        if price_match or (sheet_total is None and pdf_total is not None):
            # If matched, or no sheet price exists, use parsed PDF total
            amount_gross = pdf_total or 0.0
        else:
            if behavior == "skip":
                logger.warning("Skipping voucher creation due to price difference (behavior=skip)")
                processed.append(str(pdf_path))
                state["processed_files"] = processed
                _save_state(state_path, state)
                if settings.check_sheets_on_skip:
                    _update_sheets_status(sheets, parsed.order_number, parsed.invoice_number, "price diff skip")
                logger.info("Completed invoice processing (skipped due to price difference - no webhook sent)")
                continue
            elif behavior == "sheets":
                amount_gross = sheet_total or pdf_total or 0.0
            elif behavior == "pdf":
                amount_gross = pdf_total or sheet_total or 0.0
            else:
                amount_gross = sheet_total or pdf_total or 0.0
        # Use configured tax rate
        tax_rate_percent = settings.default_tax_rate
        net = amount_gross / (1 + tax_rate_percent / 100)
        tax_amount = round(amount_gross - net, 2)

        contact_id = settings.lexoffice_contact_id
        item_name = comparison_data.get("sheet_item_name") or "Item"

        voucher_items = [{
            "amount": round(amount_gross, 2),
            "taxAmount": tax_amount,
            "taxRatePercent": tax_rate_percent,
            "categoryId": settings.lexoffice_category_id,
            # Optionally include description via remark at voucher level
        }]

        remark = None
        if item_name:
            remark = f"{item_name}"

        create_result = lex.create_purchaseinvoice_voucher(
            voucher_number=parsed.invoice_number,
            voucher_date=parsed.invoice_date or "2025-01-01",
            shipping_date=None,
            due_date=None,
            total_gross_amount=round(amount_gross, 2),
            total_tax_amount=tax_amount,
            tax_type="gross",
            use_collective_contact=False,
            contact_id=contact_id or None,
            remark=remark,
            voucher_items=voucher_items,
            dry_run=settings.dry_run,
        )
        time.sleep(settings.api_delay_seconds)
        logger.debug(f"Voucher create response: {create_result}")

        # Attach the PDF after voucher creation (skip in dry-run)
        if not settings.dry_run:
            voucher_id = create_result.get("id") or create_result.get("voucherId")
            if not voucher_id:
                logger.error("No voucher id returned by API; cannot attach file")
            else:
                logger.info("Attaching PDF to voucher")
                attach_result = lex.attach_file_to_voucher(voucher_id, pdf_path)
                logger.debug(f"Attach response: {attach_result}")

                # Mark in Google Sheets as 'Ja' for 'In LexOffice'
                _update_sheets_status(sheets, parsed.order_number, parsed.invoice_number, "successful creation")

        processed.append(str(pdf_path))
        state["processed_files"] = processed
        _save_state(state_path, state)

        logger.info("Completed invoice processing")

        # CSV output for created voucher branch
        if csv_writer:
            price_value = amount_gross or 0.0
            csv_writer.writerow([
                -abs(price_value) if price_value is not None else 0.0,
                parsed.invoice_number or "",
                parsed.invoice_date or "",
                settings.default_vendor_name,
            ])

        try:
            price_parsed = parsed.total_gross
            price_sheet = comparison_data.get("sheet_total")
            price_used = amount_gross
            send_invoice_success(
                order_number=parsed.order_number,
                invoice_number=parsed.invoice_number,
                price_parsed=price_parsed,
                price_sheet=price_sheet,
                price_used=price_used,
                currency=parsed.currency or comparison_data.get("sheet_currency") or "EUR",
            )
        except Exception as e:
            logger.warning(f"Failed to send Discord webhook: {e}")

    if csv_file:
        try:
            csv_file.close()
        except Exception:
            pass
