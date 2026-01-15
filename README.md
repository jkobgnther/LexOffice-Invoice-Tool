# LexTool - Automated Invoice Processing System

> **A Python-based automation tool for processing PDF invoices, enriching data from Google Sheets, and creating purchase vouchers in Lexoffice via API integration.**

---

## Overview

LexTool is an end-to-end invoice automation pipeline designed to streamline accounting workflows. It extracts structured data from PDF invoices using pattern matching, cross-references order information with Google Sheets, validates pricing, and automatically creates purchase vouchers in Lexoffice through their REST API.

The system includes intelligent error handling, duplicate detection, Discord webhook notifications, and configurable price reconciliation strategies.

---

## Key Features

- **📄 PDF Invoice Parsing**: Regex-based extraction of invoice numbers, dates, amounts, customer/order numbers from various invoice formats
- **📊 Google Sheets Integration**: Automatic data enrichment and status tracking via Google Sheets API
- **💼 Lexoffice API Integration**: Automated voucher creation and file attachment using Lexoffice REST API
- **🔍 Duplicate Detection**: State-based tracking prevents reprocessing of invoices
- **💰 Price Validation**: Configurable strategies for handling price discrepancies between PDF and Sheets data
- **🔔 Discord Notifications**: Real-time webhook notifications for successful processing, errors, and warnings
- **🛡️ Error Resilience**: Comprehensive error handling with detailed logging and recovery mechanisms
- **⚙️ Flexible Configuration**: Environment-based configuration supporting dry-run mode and multiple behavioral options

---

## Architecture

### Project Structure

```
lextool/
├── config.py              # Configuration management and environment variable loading
├── parser_pdf.py          # PDF text extraction and pattern-based invoice parsing
├── client_sheets.py       # Google Sheets API client with data normalization
├── client_lexoffice.py    # Lexoffice API client for voucher operations
├── discord_webhooks.py    # Discord notification system
└── pipeline.py            # Main orchestration logic and workflow coordination

main.py                    # Application entry point
requirements.txt           # Python dependencies
CONFIGURATION.md           # Detailed setup and configuration guide
```

### Core Components

#### 1. **PDF Parser** (`parser_pdf.py`)
- Utilizes `pdfminer` for text extraction
- Multi-pattern regex matching for robust field extraction
- Handles multiple invoice formats and date representations
- Supports both European (comma) and US (period) decimal separators
- Extracts: invoice number, customer number, order number, date, total amount, currency, item names

#### 2. **Google Sheets Client** (`client_sheets.py`)
- OAuth2 service account authentication
- Dual lookup strategy: order number (primary) and customer number (fallback)
- Intelligent number parsing with locale-aware decimal separator detection
- Date format validation to prevent false number matches
- Cell-level updates for status tracking ("In LexOffice" column)

#### 3. **Lexoffice API Client** (`client_lexoffice.py`)
- RESTful API integration for voucher management
- Purchase invoice voucher creation with line items
- File attachment to existing vouchers
- Voucher search and duplicate detection
- Proper multipart form-data handling for file uploads

#### 4. **Pipeline Orchestrator** (`pipeline.py`)
- Iterates through PDF files in configured directory
- Maintains processing state to prevent duplicates
- Price comparison and reconciliation logic
- Configurable behavior for price mismatches (skip/use PDF/use Sheets)
- CSV export functionality for accounting records
- Comprehensive error handling with Discord notifications

#### 5. **Configuration System** (`config.py`)
- Environment variable-based configuration
- Type-safe settings with dataclasses
- Boolean parsing for various string representations
- Automatic directory creation and state initialization

#### 6. **Notification System** (`discord_webhooks.py`)
- Rich embed formatting for Discord messages
- Separate notification types: success, warning, duplicate detection
- Structured field display for invoice details and price comparisons

---

## Technical Highlights

### Data Flow

```mermaid
graph LR
    A[PDF Invoices] --> B[PDF Parser]
    B --> C[Extract Metadata]
    C --> D[Lookup in Google Sheets]
    D --> E[Price Validation]
    E --> F{Price Match?}
    F -->|Yes| G[Create Voucher]
    F -->|No| H{Behavior?}
    H -->|Skip| I[Mark Processed]
    H -->|Use PDF| G
    H -->|Use Sheets| G
    G --> J[Attach PDF]
    J --> K[Update Sheets Status]
    K --> L[Send Discord Notification]
    I --> L
```

### Price Reconciliation Strategies

The system supports three configurable behaviors when PDF and Sheets prices differ:

1. **`skip`**: Mark invoice as processed without creating voucher
2. **`sheets`**: Use price from Google Sheets (default)
3. **`pdf`**: Use price parsed from PDF

### State Management

- JSON-based state file tracks processed invoices by file path
- Prevents duplicate processing across multiple runs
- Atomic state updates after each successful processing

### Error Handling Patterns

- Graceful degradation: continues processing remaining invoices on individual failures
- Detailed logging at multiple levels (DEBUG, INFO, WARNING, ERROR)
- Discord webhook notifications for critical errors requiring manual intervention
- Dry-run mode for safe testing without API mutations

---

## Technology Stack

- **Python 3.10+**: Core language with modern type hints
- **pdfminer.six**: PDF text extraction
- **gspread**: Google Sheets API wrapper
- **google-auth**: OAuth2 authentication for Google APIs
- **requests**: HTTP client for Lexoffice API and Discord webhooks
- **python-dotenv**: Environment variable management
- **loguru**: Advanced logging with custom handlers

---

## Configuration

The system is configured via environment variables (`.env` file). Key configuration options:

### API Credentials
- `LEXOFFICE_API_TOKEN`: Lexoffice API authentication token
- `GOOGLE_SA_JSON_PATH`: Path to Google service account JSON credentials
- `DISCORD_WEBHOOK_URL`: Discord webhook URL for notifications

### Data Sources
- `GOOGLE_SHEET_ID`: Target Google Sheet identifier
- `GOOGLE_SHEET_TAB`: Worksheet name (default: "Customers")
- `INVOICES_DIR`: Directory containing PDF invoices to process

### Behavioral Options
- `DRY_RUN`: Enable test mode without API mutations (default: true)
- `PRICE_DIFFERENCE_BEHAVIOR`: Strategy for price mismatches (skip/sheets/pdf)
- `CHECK_SHEETS_ON_SKIP`: Update Sheets even when skipping voucher creation
- `CSV_OUTPUT`: Enable CSV export of processed invoices

See [`CONFIGURATION.md`](file:///c:/Users/jkobg/PycharmProjects/LexTool/CONFIGURATION.md) for complete setup instructions.

---

## Workflow Example

1. **Invoice Arrival**: PDF invoices placed in `Invoices/` directory
2. **Parsing**: System extracts order number `10108631408582` and total `€136.76`
3. **Enrichment**: Looks up order in Google Sheets, finds matching row with item details
4. **Validation**: Compares PDF price (€136.76) with Sheets price (€136.76) → Match ✅
5. **Voucher Creation**: Creates purchase invoice voucher in Lexoffice with 19% VAT calculation
6. **File Attachment**: Attaches original PDF to voucher
7. **Status Update**: Sets "In LexOffice" column to "Ja" in Google Sheets
8. **Notification**: Sends success notification to Discord with price details
9. **State Tracking**: Records invoice as processed to prevent future reprocessing

---

## Error Handling & Resilience

### Duplicate Prevention
- Checks Lexoffice for existing vouchers before creation
- Maintains local state file to skip already-processed PDFs
- Sends "already exists" notification instead of failing

### Price Mismatch Handling
- Logs clear warnings with exact price differences
- Configurable behavior: skip, use PDF price, or use Sheets price
- Discord notifications for manual review when needed

### Google Sheets Failures
- Continues processing even if Sheets update fails
- Sends warning webhooks when status cannot be updated
- Detailed error messages for troubleshooting (row/column not found, etc.)

---

## Dependencies

See [`requirements.txt`](file:///c:/Users/jkobg/PycharmProjects/LexTool/requirements.txt) for complete list. Key dependencies:

```
pdfminer.six>=20221105
gspread>=5.12.0
google-auth>=2.23.4
requests>=2.31.0
python-dotenv>=1.0.0
loguru>=0.7.2
```

---