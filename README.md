# Google Places Business Scraper

A web application that searches Google Places API for businesses and saves filtered results to Google Sheets.

## Features

- **Interactive Interface**: Select multiple place types from 90+ Google Maps categories
- **Flexible Search**: Search by country, state, city, or specific location
- **Smart Filtering**: Automatically filters businesses with missing websites or only Facebook/Instagram
- **Deduplication**: Prevents duplicate entries by checking existing Google Sheets data
- **Real-time Progress**: Watch as businesses are discovered and processed
- **Results Dashboard**: View summary statistics and detailed business information
- **Export Options**: Download results as CSV

## Setup Instructions

### 1. Get Google Places API Key

1. Go to [Google Cloud Console](https://console.cloud.google.com/)
2. Create a new project or select existing one
3. Enable "Places API"
4. Go to "Credentials" and create an API key
5. Copy the API key

### 2. Set Up Google Sheets

1. Create a new Google Spreadsheet
2. Copy the Spreadsheet ID from the URL (the long string between `/d/` and `/edit`)
3. Go to [Google Cloud Console](https://console.cloud.google.com/)
4. Enable "Google Sheets API"
5. Create a Service Account:
   - Go to "IAM & Admin" > "Service Accounts"
   - Create a new service account
   - Download the JSON key file
6. Share your Google Sheet with the service account email (found in the JSON file)

### 3. Configure Replit Secrets

Add the following secrets in Replit:

- `GOOGLE_PLACES_API_KEY`: Your Google Places API key
- `GOOGLE_SHEETS_SPREADSHEET_ID`: Your Google Sheets spreadsheet ID

### 4. Upload Service Account File

Upload your `service_account.json` file to the root of the project.

### 5. Run the Application

The app will automatically start. If not, click the "Run" button.

## Usage

1. **Select Place Types**: Choose one or more business categories from the dropdown
2. **Enter Search Area**: Type the location you want to search (e.g., "California", "New York City")
3. **Start Scraping**: Click the "Start Scraping" button
4. **View Results**: See real-time progress and results in the dashboard
5. **Export Data**: Download results as CSV if needed

## How It Works

1. Searches Google Places API for businesses matching selected types and area
2. Fetches detailed information (phone, website, address, Google Maps URL)
3. Filters out businesses with valid websites (keeps only missing/Facebook/Instagram)
4. Checks for duplicates against existing Google Sheets data
5. Appends new businesses to Google Sheets with timestamp
6. Displays summary and detailed results

## Data Collected

For each business, the following information is saved:

- **Name**: Business name
- **Phone**: Phone number (if available)
- **Website**: Website URL (if available)
- **Category**: Place type (e.g., restaurant, cafe)
- **Address**: Full address
- **Google Maps URL**: Direct link to business on Google Maps
- **Timestamp**: When the data was collected

## Filters

The application only saves businesses that:

- Have no website listed, OR
- Only have Facebook as their website, OR
- Only have Instagram as their website

This helps identify businesses that may benefit from website development services.
