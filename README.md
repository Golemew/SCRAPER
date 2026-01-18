# Google Places Business Scraper

A Streamlit web application that searches Google Places API for businesses, filters them based on configurable criteria, extracts emails from websites, searches for Facebook pages, and exports results to Google Sheets.

## Features

- **Multi-category search**: Choose from 480+ Google Maps business categories
- **Comprehensive US locations**: 698 cities, towns, and villages across all 50 states
- **Configurable filters**:
  - Phone number requirement (on/off)
  - No website filter (on/off)
  - Social media only filter (on/off)
- **Email extraction**: Scrapes emails from business websites
- **Facebook search**: Finds matching Facebook business pages
- **Auto-save**: Batch saves every 25 leads to prevent data loss
- **Resume capability**: Automatically continues from existing sheet data

## Deployment on Railway

### 1. Prepare Your Repository

Before deploying, rename `railway_requirements.txt` to `requirements.txt`:

```bash
mv railway_requirements.txt requirements.txt
```

**Alternative:** In Railway dashboard, set the Install Command to:
```
pip install -r railway_requirements.txt
```

### 2. Push to GitHub

```bash
git init
git add .
git commit -m "Initial commit"
git remote add origin https://github.com/YOUR_USERNAME/YOUR_REPO.git
git push -u origin main
```

### 3. Deploy on Railway

1. Go to [Railway](https://railway.app)
2. Click "New Project" → "Deploy from GitHub repo"
3. Select your repository
4. Railway will auto-detect the Procfile and start deploying

### 4. Set Environment Variables

In Railway dashboard, go to your project → Variables tab and add:

| Variable | Description |
|----------|-------------|
| `GOOGLE_PLACES_API_KEY` | Your Google Places API key |
| `GOOGLE_SHEETS_SPREADSHEET_ID` | ID from your Google Sheet URL |
| `GOOGLE_SERVICE_ACCOUNT_JSON` | Full JSON content of your service account file (copy entire file contents) |

**To get the service account JSON:**
1. Open `service_account.json` in a text editor
2. Copy the entire contents
3. Paste as the value for `GOOGLE_SERVICE_ACCOUNT_JSON` in Railway

### 5. Share Google Sheet

Share your Google Sheet with the service account email:
- Find the `client_email` in your service account JSON
- Share the Google Sheet with that email (give Editor access)

## Local Development

### Prerequisites

- Python 3.11+
- Google Cloud Project with:
  - Places API enabled
  - Sheets API enabled
  - Billing enabled (for Places API)

### Setup

1. Clone the repository
2. Install dependencies:
   ```bash
   pip install -r requirements.txt
   ```

3. Create `.env` file:
   ```
   GOOGLE_PLACES_API_KEY=your_api_key_here
   GOOGLE_SHEETS_SPREADSHEET_ID=your_spreadsheet_id_here
   ```

4. Add `service_account.json` to project root

5. Run the app:
   ```bash
   streamlit run app.py --server.port 5000
   ```

## Changing API Keys

API keys can be changed at any time:

- **On Railway**: Update the environment variables in the Variables tab
- **On Replit**: Update the Secrets in the Secrets pane
- **Locally**: Edit the `.env` file

The app shows current API key status in the sidebar under "API Status" dropdown.

## Google Sheet Format

The app saves data with these columns:
1. Name
2. Phone
3. Website
4. Email
5. Facebook URL
6. Category
7. Address
8. Google Maps URL
9. Timestamp

## Cost Considerations

- **Google Places API**: ~$17 per 1000 searches (with $200/month free credit)
- **Railway**: Free tier available, then ~$5/month
- **Google Sheets API**: Free

## Troubleshooting

### "REQUEST_DENIED" from Places API
- Ensure billing is enabled on your Google Cloud project
- Check that Places API is enabled
- Verify API key restrictions allow Places API

### "Service account not found"
- Set `GOOGLE_SERVICE_ACCOUNT_JSON` environment variable with full JSON content
- Or upload `service_account.json` file to project root

### "Permission denied" on Google Sheets
- Share your Google Sheet with the service account email
- Give Editor access (not just Viewer)
