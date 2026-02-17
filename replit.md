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
  - `filters.py`: Business filtering logic based on configurable website/phone criteria
  - `sheets_client.py`: Google Sheets API integration for data persistence
  - `utils.py`: Shared utilities including retry decorator for API resilience
  - `config.py`: Centralized configuration and environment variables
  - `email_extractor.py`: Website scraping for email extraction
  - `facebook_search.py`: Google-based Facebook page search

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
  - Range: "Sheet1!A:M" (13 columns: Name, Phone, Website, Email, Facebook URL, Category, Address, Google Maps URL, Rating, Reviews, Photos, Timestamp, Source)
  - Deduplication by checking existing rows before appending
  - Service account authentication for programmatic access
  - Batch saves every 25 leads for data safety

### Authentication & Authorization
- **Credential Priority** (env vars first, then local files):
  1. Environment variables: `GOOGLE_SERVICE_ACCOUNT_JSON`, `GOOGLE_SHEETS_SPREADSHEET_ID`, `GOOGLE_PLACES_API_KEY`
  2. Local `data/` directory: `data/service_account.json`, `data/app_config.json`
  3. Setup page: Users paste credentials via UI, saved to `data/` directory
- **persistent_config.py**: Centralized credential management module
- **Google Places API**: API key-based authentication
- **Google Sheets API**: Service account credentials (JSON key file or env var)
  - OAuth 2.0 scopes: `https://www.googleapis.com/auth/spreadsheets`
  - Spreadsheet must be shared with service account email
- **Railway/Server Deployment**: Set env vars in Railway's Variables tab; no data/ directory needed

### Business Logic
- **Filtering Criteria**: Fully configurable via sidebar:
  - Exclude chains & franchises: Toggle to filter out 1,300+ known chain businesses
  - Phone number requirement: On by default, can be disabled
  - Website filter dropdown with 6 options: all, has_website, no_website, social_only, no_real_website, has_any
  - Reviews filter: min/max review count (0 = no filter) - great for finding new businesses
  - Photos filter: min/max photo count (0 = no filter)
- **Extra Features**:
  - Email Extraction: Enabled by default, scrapes emails from business websites (skips social media URLs)
  - Facebook Search: Optionally searches for Facebook pages matching criteria
  - Rating & Reviews: Automatically extracted from Google Places API
  - Photo Count: Extracted from Google Places API
- **Target Count**: Refers to number of qualified businesses saved (not total scanned)
  - App continues searching until target saved count is reached
  - Progress shows: saved/target (scanned: X, filtered: Y)
- **Batch Saving**: Saves every 25 leads to prevent data loss during long scraping sessions

## Recent Changes

### February 17, 2026
- **Fixed credential management for Railway deployment**:
  - New `persistent_config.py` module handles all credential loading
  - Priority: env vars first (`GOOGLE_SERVICE_ACCOUNT_JSON`, `GOOGLE_SHEETS_SPREADSHEET_ID`, `GOOGLE_PLACES_API_KEY`), then `data/` directory files, then setup page
  - Setup page: paste service account JSON and spreadsheet ID once, saved permanently to `data/` directory
  - Railway/server deployments use env vars (no `data/` directory needed)
  - Removed hardcoded spreadsheet ID from config.py
  - `data/` and `service_account.json` added to `.gitignore`

- **Fixed US location search returning non-US results**:
  - City selections from US states now include state name (e.g., "Birmingham, Alabama" instead of just "Birmingham")
  - Prevents searches from returning UK or other international results

### February 7, 2026
- **Massive Free Mode search optimization**:
  - **Parallel search engine**: Uses ThreadPoolExecutor scaled to proxy count (100 proxies = 100 concurrent workers, min 3 without proxies). All source×category×location combinations fanned out across thread pool simultaneously.
  - **Per-thread proxy assignment**: Each worker gets a dedicated proxy via round-robin assignment, preventing proxy reuse/throttling across concurrent threads.
  - **Phone extraction from directory pages**: After finding businesses via DuckDuckGo site: searches, visits actual listing pages (Yelp, BBB, Manta, Angi, Thumbtack, etc.) to extract phone numbers via JSON-LD structured data, tel: links, and smart regex. Falls back to DuckDuckGo phone lookup search.
  - **Early stopping**: threading.Event signals all workers to stop as soon as target count of qualified results (with phone) is reached. No more 3x overshoot.
  - **Improved deduplication**: Uses name+location (normalized) instead of name+phone. Handles empty addresses with source_url hash fallback. Merges data from duplicate entries (phone, email, website).
  - **Thread-safe SourceStats**: All stats tracking methods protected by threading.Lock. New fields: with_phone, pages_visited, phones_extracted.
  - **Stricter phone extraction**: Prefers JSON-LD and tel: links. Regex fallback limited to main content area (excludes headers/footers/nav). Phone digit count validation (10-11 digits only).
  - **Dashboard stats**: Shows phone extraction counts per source (e.g., "Yelp: 100 found (45+12 w/phone)").
  - **Separate Google Sheets tabs**: "Google Places" tab for API results, "Free Mode" tab for free sources and Facebook search.

### January 26, 2026
- **Added AND/OR filter logic selector**:
  - New radio button to choose how reviews and photos filters combine
  - AND mode: business must pass ALL active filters (reviews AND photos)
  - OR mode: business must pass ANY ONE of the active filters
  - Filter logic preference saved to session state for persistence
  - Enables more flexible filtering strategies (e.g., find businesses with low reviews OR few photos)

- **Added Free Mode - Search 25+ public directories at no cost**:
  - New search mode selector: Google Places (Paid), Free Mode, or Both
  - `free_search.py`: Comprehensive module to search 25+ free public directories via Google site: searches
  - **Social Networks**: Facebook, Instagram, LinkedIn, Twitter/X, Pinterest
  - **Business Directories**: Yelp, Yellow Pages, BBB, Manta, MapQuest
  - **Service-Specific**: Angi, Thumbtack, Houzz, HomeAdvisor, Bark
  - **Industry**: TripAdvisor, OpenTable, Healthgrades, Avvo, Clutch, Crunchbase
  - **Local**: Nextdoor, Craigslist
  - **General**: Web Search (finds actual business websites, not directory listings)
  - Select/deselect individual sources via multi-select dropdown
  - Extracts business name, phone, email, address, website from each source
  - Deduplication across all sources to prevent duplicates
  - No API key required - completely free web scraping
  - Can run independently or alongside Google Places search

### January 25, 2026
- **Added Reviews and Photos filters**:
  - Min/max reviews filter to find new businesses (0-5 reviews = likely new)
  - Min/max photos filter for additional filtering
  - Rating, Reviews, and Photos now saved to Google Sheets (12 columns total)
  - Website filter redesigned as dropdown with 6 options
  - Email extraction now enabled by default and skips social media URLs

### January 18, 2026
- **Added Email Extraction feature**:
  - New `email_extractor.py` module to scrape emails from business websites
  - Visits main page and common contact pages (/contact, /about, etc.)
  - Smart email validation to exclude invalid/placeholder emails
  - Toggle on/off via checkbox in sidebar
  
- **Added Facebook Page Search feature**:
  - New `facebook_search.py` module using Google site:facebook.com approach
  - Searches for Facebook business pages matching selected categories and locations
  - Extracts page names and URLs
  - Toggle on/off via checkbox in sidebar
  
- **Made filter settings fully configurable**:
  - Phone number requirement: toggle on/off (default: required)
  - "Only No Website" filter: toggle on/off
  - "Only Social Media (FB/IG)" filter: toggle on/off
  - Filters can be combined or disabled entirely
  
- **Updated Google Sheets columns**:
  - Now saves 9 columns: Name, Phone, Website, Email, Facebook URL, Category, Address, Google Maps URL, Timestamp
  
- **Progress persistence improvements**:
  - Saves leads in batches of 25 to prevent data loss
  - Auto-resumes count from existing Google Sheet rows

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