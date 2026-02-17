from googleapiclient.discovery import build
from google.oauth2.service_account import Credentials
from persistent_config import get_service_account_info, get_service_account_path, get_spreadsheet_id
import os
import json

GOOGLE_SHEETS_RANGE = "Sheet1!A:M"

SHEET_GOOGLE_MODE = "Google Places"
SHEET_FREE_MODE = "Free Mode"


def _get_spreadsheet_id():
    return get_spreadsheet_id()


def get_sheets_service():
    sa_path = get_service_account_path()
    if sa_path:
        creds = Credentials.from_service_account_file(
            sa_path,
            scopes=["https://www.googleapis.com/auth/spreadsheets"]
        )
        return build("sheets", "v4", credentials=creds)

    sa_info = get_service_account_info()
    if sa_info:
        creds = Credentials.from_service_account_info(
            sa_info,
            scopes=["https://www.googleapis.com/auth/spreadsheets"]
        )
        return build("sheets", "v4", credentials=creds)

    raise FileNotFoundError(
        "No service account credentials found. Go to the Setup page to configure."
    )


def ensure_sheet_exists(sheet_name: str):
    try:
        service = get_sheets_service()
        spreadsheet = service.spreadsheets().get(spreadsheetId=_get_spreadsheet_id()).execute()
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
                spreadsheetId=_get_spreadsheet_id(),
                body=body
            ).execute()
            print(f"Created sheet: {sheet_name}")
            return True
        return True
    except Exception as e:
        print(f"Error ensuring sheet exists: {e}")
        return False


def get_existing_rows(sheet_name: str = None):
    try:
        service = get_sheets_service()
        range_name = f"'{sheet_name}'!A:M" if sheet_name else GOOGLE_SHEETS_RANGE
        result = service.spreadsheets().values().get(
            spreadsheetId=_get_spreadsheet_id(),
            range=range_name
        ).execute()

        return result.get("values", [])

    except Exception as e:
        print("Error reading Google Sheets:", e)
        return []


def append_to_sheet(rows, sheet_name: str = None):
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
            spreadsheetId=_get_spreadsheet_id(),
            range=range_name,
            valueInputOption="RAW",
            body=body
        ).execute()
        return len(rows)

    except Exception as e:
        print("Error writing to Google Sheets:", e)
        return 0


def update_rows_batch(updates: list, sheet_name: str = None):
    if not updates:
        return 0
    try:
        if sheet_name:
            ensure_sheet_exists(sheet_name)
        service = get_sheets_service()
        data = []
        for row_num, row_data in updates:
            range_name = f"'{sheet_name}'!A{row_num}:M{row_num}" if sheet_name else f"Sheet1!A{row_num}:M{row_num}"
            data.append({
                'range': range_name,
                'values': [row_data]
            })
        body = {
            'valueInputOption': 'RAW',
            'data': data
        }
        service.spreadsheets().values().batchUpdate(
            spreadsheetId=_get_spreadsheet_id(),
            body=body
        ).execute()
        return len(updates)
    except Exception as e:
        print(f"Error updating rows: {e}")
        return 0


def initialize_sheet_headers(sheet_name: str = None, include_email=False, include_facebook=False):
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
                spreadsheetId=_get_spreadsheet_id(),
                range=range_name,
                valueInputOption="RAW",
                body=body
            ).execute()
            print(f"Initialized sheet '{sheet_name or 'default'}' with headers.")
    except Exception as e:
        print("Error initializing headers:", e)
