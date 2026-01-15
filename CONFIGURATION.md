# LexTool Configuration Guide

This guide explains how to set up the required configuration files for LexTool.

## Required Files

### 1. `.env` File

Create a `.env` file in your project root with the following variables:

```env
# Lexoffice API Configuration
LEXOFFICE_API_TOKEN=your_lexoffice_api_token_here
LEXOFFICE_BASE_URL=https://api.lexoffice.io
LEXOFFICE_CONTACT_ID=your_contact_id_here

# Google Sheets Configuration
GOOGLE_SA_JSON_PATH=service_account.json
GOOGLE_SHEET_ID=your_google_sheet_id_here
GOOGLE_SHEET_TAB=Customers
GOOGLE_SHEET_CUSTOMER_NUMBER_COLUMN=customer_number
GOOGLE_SHEET_ORDER_NUMBER_COLUMN=order_number

# File Paths
INVOICES_DIR=Invoices
STATE_DB_PATH=.state/state.json

# Runtime Configuration
DRY_RUN=true
LOG_LEVEL=INFO

# Discord Webhooks
DISCORD_WEBHOOK_URL=https://discord.com/api/webhooks/xxxxxxxx/yyyyyyyy

# Price Difference Behavior
# one of: skip | sheets | pdf
PRICE_DIFFERENCE_BEHAVIOR=sheets
CHECK_SHEETS_ON_SKIP=false
```

#### Environment Variables Explained:

**Lexoffice Settings:**
- `LEXOFFICE_API_TOKEN`: Your Lexoffice API token (required)
- `LEXOFFICE_BASE_URL`: Lexoffice API base URL (default: https://api.lexoffice.io)
- `LEXOFFICE_CONTACT_ID`: Static contact ID to use for all vouchers (optional)
- `LEXOFFICE_CATEGORY_ID`: Category ID for voucher line items (default: 97938aa5-c5a7-4d31-bdac-a19209ba432e)

**Google Sheets Settings:**
- `GOOGLE_SA_JSON_PATH`: Path to your Google service account JSON file (default: service_account.json)
- `GOOGLE_SHEET_ID`: The ID of your Google Sheet (found in the URL)
- `GOOGLE_SHEET_TAB`: Name of the worksheet tab (default: "Customers")
- `GOOGLE_SHEET_CUSTOMER_NUMBER_COLUMN`: Column name containing customer numbers (default: "customer_number")
- `GOOGLE_SHEET_ORDER_NUMBER_COLUMN`: Column name containing order numbers (default: "order_number")

**File Paths:**
- `INVOICES_DIR`: Directory containing PDF invoices to process (default: "Invoices")
- `STATE_DB_PATH`: Path to state file for tracking processed invoices (default: ".state/state.json")

**Runtime Settings:**
- `DRY_RUN`: Set to "true" to test without making actual API calls (default: true)
- `LOG_LEVEL`: Logging level - DEBUG, INFO, WARNING, ERROR (default: "INFO")
- `CSV_OUTPUT`: Enable CSV export of processed invoices (default: false)

**Discord Settings:**
- `DISCORD_WEBHOOK_URL`: Discord webhook URL to receive notifications (required for webhooks)

**Price Difference Behavior:**
- `PRICE_DIFFERENCE_BEHAVIOR`: What to do when PDF and Sheets totals differ.
  - `skip`: Skip creating a voucher and mark the invoice processed.
  - `sheets`: Use the price from Google Sheets (default).
  - `pdf`: Use the price parsed from the PDF.

**Skip Behavior:**
- `CHECK_SHEETS_ON_SKIP`: If true, still set "In LexOffice" to "Ja" in Google Sheets when a voucher is skipped (existing voucher or price difference with behavior=skip). Default: false.

**Advanced Configuration:**
- `API_DELAY_SECONDS`: Delay in seconds between voucher creation and file attachment (default: 3)
- `DEFAULT_TAX_RATE`: Default tax rate percentage for vouchers (default: 19)
- `DEFAULT_VENDOR_NAME`: Default vendor name for CSV export (default: "Zalando")

### 2. `service_account.json` File

This file contains your Google Cloud service account credentials for accessing Google Sheets.

#### How to Create a Service Account:

1. **Go to Google Cloud Console:**
   - Visit [Google Cloud Console](https://console.cloud.google.com/)
   - Select or create a project

2. **Enable Google Sheets API:**
   - Go to "APIs & Services" > "Library"
   - Search for "Google Sheets API" and enable it
   - Also enable "Google Drive API"

3. **Create Service Account:**
   - Go to "IAM & Admin" > "Service Accounts"
   - Click "Create Service Account"
   - Give it a name (e.g., "lextool-sheets-access")
   - Add description: "Service account for LexTool Google Sheets access"
   - Click "Create and Continue"

4. **Grant Permissions:**
   - Skip role assignment for now (click "Continue")
   - Click "Done"

5. **Create and Download Key:**
   - Click on your newly created service account
   - Go to "Keys" tab
   - Click "Add Key" > "Create new key"
   - Choose "JSON" format
   - Download the file and rename it to `service_account.json`
   - Place it in your project root

6. **Share Google Sheet:**
   - Open your Google Sheet
   - Click "Share" button
   - Add the service account email (found in the JSON file as `client_email`)
   - Give it "Viewer" permissions

#### Example `service_account.json` Structure:

```json
{
  "type": "service_account",
  "project_id": "your-project-id",
  "private_key_id": "key-id",
  "private_key": "-----BEGIN PRIVATE KEY-----\nYOUR_PRIVATE_KEY_HERE\n-----END PRIVATE KEY-----\n",
  "client_email": "your-service-account@your-project.iam.gserviceaccount.com",
  "client_id": "client-id",
  "auth_uri": "https://accounts.google.com/o/oauth2/auth",
  "token_uri": "https://oauth2.googleapis.com/token",
  "auth_provider_x509_cert_url": "https://www.googleapis.com/oauth2/v1/certs",
  "client_x509_cert_url": "https://www.googleapis.com/robot/v1/metadata/x509/your-service-account%40your-project.iam.gserviceaccount.com"
}
```

## Getting Your Lexoffice API Token

1. **Log into Lexoffice:**
   - Go to [Lexoffice](https://app.lexoffice.de/)
   - Log in with your account

2. **Access API Settings:**
   - Go to "Settings" (Einstellungen)
   - Navigate to "API" section
   - Click "Create API Key" or "Generate Token"

3. **Copy the Token:**
   - Copy the generated API token
   - Add it to your `.env` file as `LEXOFFICE_API_TOKEN`

## Getting Your Lexoffice Contact ID

You can find contact IDs in the Lexoffice web interface:
- Go to "Contacts" (Kontakte)
- Click on a contact
- The contact ID is in the URL: `https://app.lexoffice.de/contacts/contact-id-here`

## Getting Your Google Sheet ID

1. **Open your Google Sheet**
2. **Look at the URL:**
   ```
   https://docs.google.com/spreadsheets/d/1BxiMVs0XRA5nFMdKvBdBZjgmUUqptlbs74OgvE2upms/edit
   ```
3. **The Sheet ID is the long string between `/d/` and `/edit`:**
   ```
   1BxiMVs0XRA5nFMdKvBdBZjgmUUqptlbs74OgvE2upms
   ```

## Google Sheet Structure

Your Google Sheet should have a structure like this:

| order_number | customer_number | company_name | currency | other_data |
|--------------|----------------|--------------|----------|------------|
| 10108631408582 | 47620189647510 | Company A    | EUR      | ...        |
| 10108631408583 | 47620189647511 | Company B    | USD      | ...        |

- The `order_number` column should match the order numbers found in your PDF invoices (primary lookup)
- The `customer_number` column should match the customer numbers found in your PDF invoices (fallback lookup)
- You can have additional columns with any data you want to include in the metadata

## Troubleshooting

### Common Issues:

1. **"Invalid credentials" error:**
   - Check that your service account JSON file is valid
   - Ensure the service account email has access to the Google Sheet

2. **"Sheet not found" error:**
   - Verify the Google Sheet ID is correct
   - Check that the worksheet tab name matches `GOOGLE_SHEET_TAB`

3. **"API token invalid" error:**
   - Verify your Lexoffice API token is correct
   - Check that the token has the necessary permissions

4. **"Customer not found" error:**
   - Ensure the customer number in the PDF matches exactly with the sheet
   - Check the column name in `GOOGLE_SHEET_CUSTOMER_NUMBER_COLUMN`
