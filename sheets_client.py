from googleapiclient.discovery import build
from google.oauth2.service_account import Credentials
from config import GOOGLE_SHEETS_SPREADSHEET_ID, GOOGLE_SHEETS_RANGE
import os
import json

SERVICE_ACCOUNT_FILE = "service_account.json"

SHEET_GOOGLE_MODE = "Google Places"
SHEET_FREE_MODE = "Free Mode"


def get_sheets_service():
    service_account_json = os.getenv("GOOGLE_SERVICE_ACCOUNT_JSON")
    
    if service_account_json:
        try:
            service_account_info = json.loads(service_account_json)
            creds = Credentials.from_service_account_info(
                service_account_info,
                scopes=["https://www.googleapis.com/auth/spreadsheets"]
            )
            return build("sheets", "v4", credentials=creds)
        except json.JSONDecodeError as e:
            raise ValueError(f"Invalid GOOGLE_SERVICE_ACCOUNT_JSON format: {e}")
    
    if os.path.exists(SERVICE_ACCOUNT_FILE):
        creds = Credentials.from_service_account_file(
            SERVICE_ACCOUNT_FILE,
            scopes=["https://www.googleapis.com/auth/spreadsheets"]
        )
        return build("sheets", "v4", credentials=creds)
    
    raise FileNotFoundError(
        "No service account credentials found. Either:\n"
        "1. Set GOOGLE_SERVICE_ACCOUNT_JSON environment variable with JSON content, or\n"
        "2. Upload service_account.json file to the project root."
    )


def ensure_sheet_exists(sheet_name: str):
    """Create a sheet tab if it doesn't exist."""
    try:
        service = get_sheets_service()
        spreadsheet = service.spreadsheets().get(spreadsheetId=GOOGLE_SHEETS_SPREADSHEET_ID).execute()
        existing_sheets = [s['properties']['title'] for s in spreadsheet.get('sheets', [])]
        
        if sheet_name not in existing_sheets:
            body = {
                'requests': [{
                    'addSheet': {
                        'properties': {'title': sheet_name}
                    }
                }]
            }
            service.spreadsheets().batchUpdate(
                spreadsheetId=GOOGLE_SHEETS_SPREADSHEET_ID,
                body=body
            ).execute()
            print(f"Created sheet: {sheet_name}")
            return True
        return True
    except Exception as e:
        print(f"Error ensuring sheet exists: {e}")
        return False


def get_existing_rows(sheet_name: str = None):
    """Read existing rows to avoid duplicates."""
    try:
        service = get_sheets_service()
        range_name = f"'{sheet_name}'!A:M" if sheet_name else GOOGLE_SHEETS_RANGE
        result = service.spreadsheets().values().get(
            spreadsheetId=GOOGLE_SHEETS_SPREADSHEET_ID,
            range=range_name
        ).execute()

        return result.get("values", [])

    except Exception as e:
        print("Error reading Google Sheets:", e)
        return []


def append_to_sheet(rows, sheet_name: str = None):
    """Append deduplicated rows to Google Sheets."""
    if not rows:
        print("No new rows to append.")
        return 0

    try:
        if sheet_name:
            ensure_sheet_exists(sheet_name)
        
        service = get_sheets_service()
        range_name = f"'{sheet_name}'!A:M" if sheet_name else GOOGLE_SHEETS_RANGE
        body = {"values": rows}
        service.spreadsheets().values().append(
            spreadsheetId=GOOGLE_SHEETS_SPREADSHEET_ID,
            range=range_name,
            valueInputOption="RAW",
            body=body
        ).execute()
        return len(rows)

    except Exception as e:
        print("Error writing to Google Sheets:", e)
        return 0


def initialize_sheet_headers(sheet_name: str = None, include_email=False, include_facebook=False):
    """Initialize Google Sheets with headers if empty."""
    try:
        if sheet_name:
            ensure_sheet_exists(sheet_name)
        
        existing_rows = get_existing_rows(sheet_name)
        if not existing_rows:
            headers = ["Name", "Phone", "Website", "Email", "Facebook URL", "Category", "Address", "Google Maps URL", "Rating", "Reviews", "Photos", "Timestamp", "Source"]
            service = get_sheets_service()
            range_name = f"'{sheet_name}'!A1:M1" if sheet_name else GOOGLE_SHEETS_RANGE
            body = {"values": [headers]}
            service.spreadsheets().values().update(
                spreadsheetId=GOOGLE_SHEETS_SPREADSHEET_ID,
                range=range_name,
                valueInputOption="RAW",
                body=body
            ).execute()
            print(f"Initialized sheet '{sheet_name or 'default'}' with headers.")
    except Exception as e:
        print("Error initializing headers:", e)
