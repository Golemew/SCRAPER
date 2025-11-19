import streamlit as st
import pandas as pd
import datetime
from places_client import search_places, get_place_details
from filters import should_keep_business
from sheets_client import append_to_sheet, get_existing_rows, initialize_sheet_headers
from config import GOOGLE_PLACE_TYPES, GOOGLE_PLACES_API_KEY, GOOGLE_SHEETS_SPREADSHEET_ID

st.set_page_config(page_title="Google Places Scraper", page_icon="🔍", layout="wide")

st.title("🔍 Google Places Business Scraper")
st.markdown("Search for businesses on Google Maps and automatically save results to Google Sheets")

if not GOOGLE_PLACES_API_KEY:
    st.error("⚠️ GOOGLE_PLACES_API_KEY not found. Please add it to your Replit Secrets.")
    st.stop()

if not GOOGLE_SHEETS_SPREADSHEET_ID:
    st.error("⚠️ GOOGLE_SHEETS_SPREADSHEET_ID not found. Please add it to your Replit Secrets.")
    st.stop()

st.sidebar.header("Configuration")

selected_types = st.sidebar.multiselect(
    "Select Place Types",
    options=sorted(GOOGLE_PLACE_TYPES),
    default=["restaurant", "cafe"],
    help="Choose one or more business types to search for"
)

area = st.sidebar.text_input(
    "Search Area",
    value="San Francisco, CA",
    help="Enter a location (e.g., 'California', 'New York City', 'Tokyo, Japan')"
)

st.sidebar.markdown("---")
st.sidebar.markdown("### Filters")
st.sidebar.info("Only businesses with missing websites OR Facebook/Instagram will be saved")

if st.sidebar.button("🚀 Start Scraping", type="primary", use_container_width=True):
    if not selected_types:
        st.error("Please select at least one place type")
    elif not area:
        st.error("Please enter a search area")
    else:
        progress_bar = st.progress(0)
        status_text = st.empty()
        
        initialize_sheet_headers()
        
        existing_rows = get_existing_rows()
        lookup = set()
        
        for row in existing_rows[1:]:
            try:
                name = row[0].strip().lower()
                phone = row[1].strip().lower() if len(row) > 1 else ""
                lookup.add((name, phone))
            except:
                continue
        
        new_sheet_rows = []
        final_results = []
        
        total_types = len(selected_types)
        
        for idx, category in enumerate(selected_types):
            status_text.text(f"Searching '{category}' in '{area}'... ({idx + 1}/{total_types})")
            progress_bar.progress((idx + 1) / total_types)
            
            places = search_places(category, area)
            
            if not places:
                st.warning(f"No results found for '{category}'")
                continue
            
            for p in places:
                name = p.get("name", "").strip()
                if not name:
                    continue
                
                place_id = p.get("place_id")
                address = p.get("formatted_address", "")
                
                details = get_place_details(place_id) or {}
                phone = (details.get("phone") or "").strip()
                website = details.get("website")
                url = details.get("maps_url")
                
                key = (name.lower(), phone.lower())
                if key in lookup:
                    continue
                
                if not should_keep_business(website):
                    continue
                
                row = {
                    "Name": name,
                    "Phone": phone,
                    "Website": website,
                    "Category": category,
                    "Address": address,
                    "Google Maps URL": url,
                    "Timestamp": datetime.datetime.now().isoformat(),
                }
                
                final_results.append(row)
                
                new_sheet_rows.append([
                    row["Name"], row["Phone"], row["Website"], row["Category"],
                    row["Address"], row["Google Maps URL"], row["Timestamp"]
                ])
                
                lookup.add(key)
        
        progress_bar.progress(100)
        status_text.text("Processing complete!")
        
        if new_sheet_rows:
            append_to_sheet(new_sheet_rows)
            st.success(f"✅ Successfully saved {len(new_sheet_rows)} businesses to Google Sheets!")
            
            st.session_state['results'] = final_results
            st.session_state['area'] = area
            st.session_state['categories'] = selected_types
        else:
            st.info("No new businesses found matching the criteria (all may be duplicates or have valid websites)")

if 'results' in st.session_state and st.session_state['results']:
    st.markdown("---")
    st.header("📊 Results Summary")
    
    results = st.session_state['results']
    area = st.session_state['area']
    categories = st.session_state['categories']
    
    col1, col2, col3, col4 = st.columns(4)
    
    total = len(results)
    no_site = sum(1 for r in results if not r["Website"])
    fb = sum(1 for r in results if r["Website"] and "facebook" in r["Website"].lower())
    ig = sum(1 for r in results if r["Website"] and "instagram" in r["Website"].lower())
    
    col1.metric("Total Businesses", total)
    col2.metric("No Website", no_site)
    col3.metric("Facebook Only", fb)
    col4.metric("Instagram Only", ig)
    
    st.markdown("---")
    st.subheader("📋 Business Details")
    
    df = pd.DataFrame(results)
    
    search_term = st.text_input("🔍 Search in results", "")
    if search_term:
        mask = df.apply(lambda row: row.astype(str).str.contains(search_term, case=False).any(), axis=1)
        df = df[mask]
    
    st.dataframe(
        df,
        use_container_width=True,
        hide_index=True,
        column_config={
            "Google Maps URL": st.column_config.LinkColumn("Google Maps URL"),
            "Website": st.column_config.LinkColumn("Website"),
        }
    )
    
    if st.button("📥 Download as CSV"):
        csv = df.to_csv(index=False)
        st.download_button(
            label="Download CSV",
            data=csv,
            file_name=f"places_scrape_{datetime.datetime.now().strftime('%Y%m%d_%H%M%S')}.csv",
            mime="text/csv"
        )

st.sidebar.markdown("---")
st.sidebar.markdown("### Setup Instructions")
st.sidebar.markdown("""
1. Add `GOOGLE_PLACES_API_KEY` to Secrets
2. Add `GOOGLE_SHEETS_SPREADSHEET_ID` to Secrets
3. Upload `service_account.json` file
4. Select place types and area
5. Click 'Start Scraping'
""")
