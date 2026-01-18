from googleapiclient.discovery import build
from google.oauth2.service_account import Credentials
from config import GOOGLE_SHEETS_SPREADSHEET_ID, GOOGLE_SHEETS_RANGE
import os

SERVICE_ACCOUNT_FILE = "service_account.json"


def get_sheets_service():
    if not os.path.exists(SERVICE_ACCOUNT_FILE):
        raise FileNotFoundError(f"{SERVICE_ACCOUNT_FILE} not found. Please upload your service account JSON file.")
    
    creds = Credentials.from_service_account_file(
        SERVICE_ACCOUNT_FILE,
        scopes=["https://www.googleapis.com/auth/spreadsheets"]
    )
    return build("sheets", "v4", credentials=creds)


def get_existing_rows():
    """Read existing rows to avoid duplicates."""
    try:
        service = get_sheets_service()
        result = service.spreadsheets().values().get(
            spreadsheetId=GOOGLE_SHEETS_SPREADSHEET_ID,
            range=GOOGLE_SHEETS_RANGE
        ).execute()

        return result.get("values", [])

    except Exception as e:
        print("Error reading Google Sheets:", e)
        return []


def append_to_sheet(rows):
    """Append deduplicated rows to Google Sheets."""
    if not rows:
        print("No new rows to append.")
        return

    try:
        service = get_sheets_service()
        body = {"values": rows}
        service.spreadsheets().values().append(
            spreadsheetId=GOOGLE_SHEETS_SPREADSHEET_ID,
            range=GOOGLE_SHEETS_RANGE,
            valueInputOption="RAW",
            body=body
        ).execute()

    except Exception as e:
        print("Error writing to Google Sheets:", e)


def initialize_sheet_headers(include_email=False, include_facebook=False):
    """Initialize Google Sheets with headers if empty."""
    try:
        existing_rows = get_existing_rows()
        if not existing_rows:
            headers = ["Name", "Phone", "Website", "Email", "Facebook URL", "Category", "Address", "Google Maps URL", "Timestamp"]
            service = get_sheets_service()
            body = {"values": [headers]}
            service.spreadsheets().values().update(
                spreadsheetId=GOOGLE_SHEETS_SPREADSHEET_ID,
                range=GOOGLE_SHEETS_RANGE,
                valueInputOption="RAW",
                body=body
            ).execute()
            print("Initialized Google Sheets with headers.")
    except Exception as e:
        print("Error initializing headers:", e)
