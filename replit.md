# Google Places Business Scraper

## Overview

This is a Streamlit-based web application that searches Google Places API for businesses, filters them based on their web presence (missing websites or only social media links), and exports the results to Google Sheets. The tool helps identify businesses that may need digital marketing services by finding those without proper websites.

## User Preferences

Preferred communication style: Simple, everyday language.

## System Architecture

### Frontend Architecture
- **Framework**: Streamlit web application with interactive UI components
- **Key Features**:
  - Multi-select dropdown for 90+ Google Maps business categories
  - Text input for location-based searching (country/state/city)
  - Target count input (10-5000) for number of qualified businesses to save
  - Multi-round continuous search until target is reached
  - Real-time progress tracking showing saved vs scanned counts
  - Results dashboard with summary statistics
  - CSV export functionality

### Backend Architecture
- **Modular Design**: Separated concerns across multiple modules:
  - `places_client.py`: Google Places API integration with pagination support
  - `filters.py`: Business filtering logic based on website criteria
  - `sheets_client.py`: Google Sheets API integration for data persistence
  - `utils.py`: Shared utilities including retry decorator for API resilience
  - `config.py`: Centralized configuration and environment variables
  - `summary.py`: Report generation logic

- **Data Flow**:
  1. User selects business types, location, and target count through Streamlit UI
  2. Application searches Google Places API in multiple rounds using query variations
  3. Each business is fetched with place details (phone, website)
  4. Results are filtered based on:
     - Phone number presence (REQUIRED)
     - Website presence (no website OR only Facebook/Instagram)
  5. Filtered businesses are deduplicated against existing Google Sheets data
  6. Process continues until target number of qualified businesses is saved
  7. New entries are appended to Google Sheets
  8. Summary statistics are displayed showing saved vs scanned counts

- **Multi-Round Search Strategy**:
  - Uses query variations to get different results each round:
    - "category in area", "category near area", "best category in area", etc.
  - Continues searching until target saved count is reached or results exhausted
  - Safety limit of 50 rounds to prevent infinite loops
  - Early termination if results become too sparse

- **Error Handling**: Retry decorator with exponential backoff for API calls (5 attempts with 1-second delay)

### Data Storage
- **Google Sheets**: Primary data persistence layer
  - Acts as both database and output format
  - Range: "Sheet1!A:G" (7 columns for business data)
  - Deduplication by checking existing rows before appending
  - Service account authentication for programmatic access

### Authentication & Authorization
- **Google Places API**: API key-based authentication stored in environment variables
- **Google Sheets API**: Service account credentials via JSON key file (`service_account.json`)
  - OAuth 2.0 scopes: `https://www.googleapis.com/auth/spreadsheets`
  - Spreadsheet must be shared with service account email

### Business Logic
- **Filtering Criteria**: Businesses are saved if they meet ALL requirements:
  - MUST have phone number listed (added Nov 23, 2025)
  - MUST have either:
    - No website at all, OR
    - Only Facebook/Instagram links (indicating no independent web presence)
- **Target Count**: Refers to number of qualified businesses saved (not total scanned)
  - App continues searching until target saved count is reached
  - Progress shows: saved/target (scanned: X, filtered: Y)
- **Rationale**: Targets contactable businesses that may benefit from web development/digital marketing services

## Recent Changes

### November 23, 2025
- Added phone number requirement filter
- Implemented multi-round continuous search with query variations
- Updated target count to refer to saved businesses (not total scanned)
- Enhanced progress messaging to distinguish saved vs scanned counts

## External Dependencies

### Third-Party APIs
- **Google Places API (Text Search)**: 
  - Endpoint: `https://maps.googleapis.com/maps/api/place/textsearch/json`
  - Supports pagination via `next_page_token`
  - Returns basic business information
  
- **Google Places API (Place Details)**:
  - Endpoint: `https://maps.googleapis.com/maps/api/place/details/json`
  - Fetches additional details like phone numbers and websites

- **Google Sheets API v4**:
  - Read/write access to spreadsheets
  - Batch append operations for efficiency

### Python Libraries
- `streamlit`: Web application framework
- `google-api-python-client`: Google API client library
- `google-auth`: Authentication for Google services
- `requests`: HTTP client for Places API calls
- `python-dotenv`: Environment variable management
- `pandas`: Data manipulation and CSV export

### Configuration Requirements
- Environment variables: `GOOGLE_PLACES_API_KEY`, `GOOGLE_SHEETS_SPREADSHEET_ID`
- Service account JSON file must be uploaded to project root
- Google Cloud Platform project with both Places API and Sheets API enabled