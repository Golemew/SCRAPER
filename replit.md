# Google Places Business Scraper

## Overview

This is a Streamlit-based web application that searches Google Places API for businesses, filters them based on their web presence (missing websites or only social media links), and exports the results to Google Sheets. The tool helps identify businesses that may need digital marketing services by finding those without proper websites.

## User Preferences

Preferred communication style: Simple, everyday language.

## System Architecture

### Frontend Architecture
- **Framework**: Streamlit web application with interactive UI components
- **Key Features**:
  - Multi-select dropdown for 480+ Google Maps business categories (from Outscraper)
  - Comprehensive location system with quick select dropdowns:
    - **698 pre-selected cities, towns, and villages** across all 50 US states
    - **Expandable state selectors**: Click + to see all locations in a state
    - **Select All buttons**: Quick selection of all locations in a state with one click
    - Locations carefully chosen to ensure complete geographic coverage
  - Target count input (10-5000) for number of qualified businesses to save
  - Multi-round continuous search until target is reached
  - Real-time progress tracking showing saved vs scanned counts
  - Results dashboard with summary statistics
  - CSV export functionality for results

### Backend Architecture
- **Modular Design**: Separated concerns across multiple modules:
  - `places_client.py`: Google Places API integration with pagination support
  - `filters.py`: Business filtering logic based on website criteria
  - `sheets_client.py`: Google Sheets API integration for data persistence
  - `utils.py`: Shared utilities including retry decorator for API resilience
  - `config.py`: Centralized configuration and environment variables
  - `summary.py`: Report generation logic
  - `location_helpers.py`: Location normalization, validation, deduplication, and CSV parsing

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

### November 24, 2025
- **Integrated comprehensive villages/towns lists from Britannica and Wikipedia into quick search dropdowns**:
  - Replaced hybrid system with direct integration of comprehensive location data from Britannica
  - Expanded US locations to 693 cities, towns, and villages across all 50 states
  - 12-39 locations per state ensuring complete geographic coverage
  - All 50 US states with multiple cities, towns, and villages
  - Simplified UI with only quick select dropdowns (no custom input or CSV upload)
  - "Select All" button for each state for quick bulk selection
  - Clean, focused interface for rapid location selection
  - Used comprehensive sources:
    - **Britannica**: https://www.britannica.com/topic/list-of-cities-and-towns-in-the-United-States-2023068
    - **Wikipedia**: https://en.wikipedia.org/wiki/Category:Lists_of_villages_in_the_United_States
- Removed hybrid system (location_helpers.py, custom text input, CSV upload) - no longer needed
- Updated config.py with comprehensive LOCATIONS dictionary containing all US state locations

### November 23, 2025
- Added phone number requirement filter
- Implemented multi-round continuous search with query variations
- Updated target count to refer to saved businesses (not total scanned)
- Enhanced progress messaging to distinguish saved vs scanned counts
- Business categories updated to Outscraper's comprehensive list of 480+ professional categories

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