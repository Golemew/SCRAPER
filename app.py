import streamlit as st
import pandas as pd
import datetime
from places_client import search_places, get_place_details
from filters import should_keep_business
from sheets_client import append_to_sheet, get_existing_rows, initialize_sheet_headers
from config import GOOGLE_PLACE_TYPES, GOOGLE_PLACES_API_KEY, GOOGLE_SHEETS_SPREADSHEET_ID

st.set_page_config(
    page_title="Google Places Business Scraper",
    page_icon="🔍",
    layout="wide",
    initial_sidebar_state="expanded"
)

custom_css = """
<style>
    .main-header {
        text-align: center;
        padding: 2rem 0;
        background: linear-gradient(135deg, #667eea 0%, #764ba2 100%);
        color: white;
        border-radius: 10px;
        margin-bottom: 2rem;
    }
    .info-card {
        background-color: #f0f2f6;
        padding: 1.5rem;
        border-radius: 8px;
        margin: 1rem 0;
        border-left: 4px solid #667eea;
    }
    .metric-container {
        background-color: white;
        padding: 1.5rem;
        border-radius: 8px;
        box-shadow: 0 2px 4px rgba(0,0,0,0.1);
    }
</style>
"""

st.markdown(custom_css, unsafe_allow_html=True)

if not GOOGLE_PLACES_API_KEY or not GOOGLE_SHEETS_SPREADSHEET_ID:
    st.markdown("""
    <div style='text-align: center; padding: 3rem;'>
        <h1>⚠️ Configuration Required</h1>
        <p style='font-size: 1.1rem; color: #666;'>
            Your API keys are not set up yet. Please follow these steps:
        </p>
    </div>
    """, unsafe_allow_html=True)
    
    col1, col2 = st.columns(2)
    
    with col1:
        st.markdown("### 📋 Step 1: Add Secrets")
        st.info("""
        **In Replit, go to Secrets and add:**
        
        1. `GOOGLE_PLACES_API_KEY`
           - Get from: Google Cloud Console → APIs
        
        2. `GOOGLE_SHEETS_SPREADSHEET_ID`
           - Get from: Your Google Sheet URL
        """)
    
    with col2:
        st.markdown("### 🔐 Step 2: Share Your Sheet")
        st.info("""
        **Share your Google Sheet with:**
        
        ```
        maps-scarper@maps-scrapper-479109
        .iam.gserviceaccount.com
        ```
        
        Give it **Editor** access
        """)
    
    st.markdown("### 📁 Step 3: Service Account File")
    st.success("✅ Service account file is already uploaded!")
    
    st.stop()

st.markdown("""
<div class='main-header'>
    <h1>🔍 Google Places Business Scraper</h1>
    <p style='font-size: 1.1rem; margin-top: 0.5rem;'>Find businesses without proper websites and save them to Google Sheets</p>
</div>
""", unsafe_allow_html=True)

st.markdown("""
<div class='info-card'>
    <h3>💡 How It Works</h3>
    <p>Select business categories and a location, then we'll automatically:</p>
    <ul>
        <li>Search Google Places for matching businesses</li>
        <li>Filter to show only those with missing websites or Facebook/Instagram only</li>
        <li>Check for duplicates against your existing data</li>
        <li>Save all results directly to your Google Sheet</li>
    </ul>
</div>
""", unsafe_allow_html=True)

with st.sidebar:
    st.markdown("# ⚙️ Search Configuration")
    
    st.markdown("### 1️⃣ Select Business Types")
    selected_types = st.multiselect(
        "Choose one or more categories:",
        options=sorted(GOOGLE_PLACE_TYPES),
        default=["restaurant", "cafe"],
        help="Hold Ctrl/Cmd to select multiple types",
        key="place_types"
    )
    
    st.markdown("---")
    st.markdown("### 2️⃣ Search Location")
    area = st.text_input(
        "Enter your search area:",
        value="San Francisco, CA",
        help="Examples: 'California', 'New York City', 'London, UK'",
        key="search_area"
    )
    
    st.markdown("---")
    st.markdown("### 3️⃣ Start Search")
    
    col_scrape, col_clear = st.columns(2)
    with col_scrape:
        start_scraping = st.button(
            "🚀 Start Scraping",
            type="primary",
            use_container_width=True,
            help="Click to begin searching for businesses"
        )
    with col_clear:
        if st.button("🔄 Clear Results", use_container_width=True):
            if 'results' in st.session_state:
                del st.session_state['results']
            st.rerun()
    
    st.markdown("---")
    st.markdown("### 📋 Filter Settings")
    st.info("""
    **Businesses saved must have:**
    - ❌ No website listed, OR
    - 📘 Only Facebook, OR  
    - 📷 Only Instagram
    
    Regular websites are filtered out.
    """)

if start_scraping:
    if not selected_types:
        st.error("❌ Please select at least one business type")
    elif not area or area.strip() == "":
        st.error("❌ Please enter a search area")
    else:
        with st.spinner("🔄 Initializing..."):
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
        
        st.markdown("---")
        st.markdown("## 🔎 Searching for Businesses")
        
        progress_container = st.container()
        
        with progress_container:
            progress_bar = st.progress(0)
            status_text = st.empty()
            results_placeholder = st.empty()
        
        new_sheet_rows = []
        final_results = []
        total_types = len(selected_types)
        businesses_found = 0
        businesses_filtered = 0
        businesses_duplicates = 0
        
        for idx, category in enumerate(selected_types):
            progress_value = (idx) / total_types
            progress_bar.progress(progress_value)
            status_text.markdown(f"**Searching:** `{category}` in `{area}`... ({idx + 1}/{total_types})")
            
            places = search_places(category, area)
            
            if not places:
                results_placeholder.info(f"⚠️ No results found for '{category}'")
                continue
            
            for p in places:
                name = p.get("name", "").strip()
                if not name:
                    continue
                
                place_id = p.get("place_id")
                address = p.get("formatted_address", "")
                businesses_found += 1
                
                details = get_place_details(place_id) or {}
                phone = (details.get("phone") or "").strip()
                website = details.get("website")
                url = details.get("maps_url")
                
                key = (name.lower(), phone.lower())
                if key in lookup:
                    businesses_duplicates += 1
                    continue
                
                if not should_keep_business(website):
                    businesses_filtered += 1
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
        status_text.markdown("**✅ Search Complete!**")
        
        if new_sheet_rows:
            with st.spinner("💾 Saving to Google Sheets..."):
                append_to_sheet(new_sheet_rows)
            
            st.markdown("---")
            st.success(f"✅ Successfully saved **{len(new_sheet_rows)} new businesses** to Google Sheets!")
            
            col1, col2, col3, col4 = st.columns(4)
            with col1:
                st.metric("📍 Businesses Found", businesses_found)
            with col2:
                st.metric("✨ Saved", len(new_sheet_rows))
            with col3:
                st.metric("🚫 Filtered Out", businesses_filtered)
            with col4:
                st.metric("🔄 Duplicates", businesses_duplicates)
            
            st.session_state['results'] = final_results
            st.session_state['area'] = area
            st.session_state['categories'] = selected_types
        else:
            st.warning("⚠️ No new businesses matched the criteria")

if 'results' in st.session_state and st.session_state['results']:
    st.markdown("---")
    st.markdown("## 📊 Results Dashboard")
    
    results = st.session_state['results']
    area = st.session_state['area']
    categories = st.session_state['categories']
    
    col1, col2, col3, col4 = st.columns(4)
    
    total = len(results)
    no_site = sum(1 for r in results if not r["Website"])
    fb = sum(1 for r in results if r["Website"] and "facebook" in r["Website"].lower())
    ig = sum(1 for r in results if r["Website"] and "instagram" in r["Website"].lower())
    
    with col1:
        st.markdown("""
        <div class='metric-container'>
            <div style='text-align: center;'>
                <div style='font-size: 2.5rem; font-weight: bold; color: #667eea;'>""" + str(total) + """</div>
                <div style='color: #666; font-size: 0.9rem; margin-top: 0.5rem;'>Total Businesses</div>
            </div>
        </div>
        """, unsafe_allow_html=True)
    
    with col2:
        st.markdown("""
        <div class='metric-container'>
            <div style='text-align: center;'>
                <div style='font-size: 2.5rem; font-weight: bold; color: #f97316;'>""" + str(no_site) + """</div>
                <div style='color: #666; font-size: 0.9rem; margin-top: 0.5rem;'>No Website</div>
            </div>
        </div>
        """, unsafe_allow_html=True)
    
    with col3:
        st.markdown("""
        <div class='metric-container'>
            <div style='text-align: center;'>
                <div style='font-size: 2.5rem; font-weight: bold; color: #3b82f6;'>""" + str(fb) + """</div>
                <div style='color: #666; font-size: 0.9rem; margin-top: 0.5rem;'>Facebook Only</div>
            </div>
        </div>
        """, unsafe_allow_html=True)
    
    with col4:
        st.markdown("""
        <div class='metric-container'>
            <div style='text-align: center;'>
                <div style='font-size: 2.5rem; font-weight: bold; color: #ec4899;'>""" + str(ig) + """</div>
                <div style='color: #666; font-size: 0.9rem; margin-top: 0.5rem;'>Instagram Only</div>
            </div>
        </div>
        """, unsafe_allow_html=True)
    
    st.markdown("---")
    st.markdown("## 📋 Business Directory")
    
    df = pd.DataFrame(results)
    
    col_search, col_export = st.columns([3, 1])
    
    with col_search:
        search_term = st.text_input(
            "🔍 Search businesses by name, phone, or address:",
            placeholder="Type to filter results...",
            key="search_results"
        )
    
    with col_export:
        csv = df.to_csv(index=False)
        st.download_button(
            label="📥 Download CSV",
            data=csv,
            file_name=f"places_scrape_{datetime.datetime.now().strftime('%Y%m%d_%H%M%S')}.csv",
            mime="text/csv",
            use_container_width=True
        )
    
    if search_term:
        mask = df.apply(lambda row: row.astype(str).str.contains(search_term, case=False).any(), axis=1)
        display_df = df[mask]
        st.markdown(f"**Showing {len(display_df)} of {len(df)} results**")
    else:
        display_df = df
    
    st.dataframe(
        display_df,
        use_container_width=True,
        hide_index=True,
        column_config={
            "Name": st.column_config.TextColumn("Business Name", width="medium"),
            "Phone": st.column_config.TextColumn("Phone", width="small"),
            "Website": st.column_config.LinkColumn("Website", width="small"),
            "Category": st.column_config.TextColumn("Type", width="small"),
            "Address": st.column_config.TextColumn("Address", width="medium"),
            "Google Maps URL": st.column_config.LinkColumn("Maps Link", width="small"),
            "Timestamp": st.column_config.TextColumn("Saved", width="small"),
        },
        height=400
    )
    
    st.markdown("---")
    st.markdown("### 📈 Quick Stats")
    
    stat_col1, stat_col2, stat_col3 = st.columns(3)
    
    with stat_col1:
        st.metric("Searched Categories", len(categories))
    
    with stat_col2:
        avg_contacts = len([r for r in results if r["Phone"]]) / len(results) * 100 if results else 0
        st.metric("With Phone", f"{avg_contacts:.0f}%")
    
    with stat_col3:
        with_website = len([r for r in results if r["Website"]]) / len(results) * 100 if results else 0
        st.metric("With Website Info", f"{with_website:.0f}%")

st.markdown("---")
st.markdown("""
<div style='text-align: center; color: #666; padding: 2rem; font-size: 0.9rem;'>
    <p>💡 <strong>Tip:</strong> Share your Google Sheet with: <code>maps-scarper@maps-scrapper-479109.iam.gserviceaccount.com</code></p>
    <p style='margin-top: 0.5rem;'>Data is automatically saved to your Google Sheet as businesses are found</p>
</div>
""", unsafe_allow_html=True)
