import streamlit as st
import pandas as pd
import datetime
from places_client import search_places, get_place_details
from filters import should_keep_business
from sheets_client import append_to_sheet, get_existing_rows, initialize_sheet_headers
from config import GOOGLE_PLACE_TYPES, GOOGLE_PLACES_API_KEY, GOOGLE_SHEETS_SPREADSHEET_ID, LOCATIONS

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
    st.warning("""
    ⚠️ **API Configuration Needed** - Add `GOOGLE_PLACES_API_KEY` and `GOOGLE_SHEETS_SPREADSHEET_ID` to Replit Secrets, 
    then share your Google Sheet with: `maps-scarper@maps-scrapper-479109.iam.gserviceaccount.com`
    """)
    st.info("👇 You can still explore the interface below - scraping will be enabled once you add your API keys.")

st.markdown("""
<div class='main-header'>
    <h1>🔍 Google Places Business Scraper</h1>
    <p style='font-size: 1.1rem; margin-top: 0.5rem;'>Find businesses without proper websites and save them to Google Sheets</p>
</div>
""", unsafe_allow_html=True)

with st.sidebar:
    st.markdown("# ⚙️ Search Configuration")
    
    st.markdown("### 1️⃣ Select Business Types")
    selected_types = st.multiselect(
        "Choose one or more categories:",
        options=sorted(GOOGLE_PLACE_TYPES),
        default=[],
        help="Hold Ctrl/Cmd to select multiple types",
        key="place_types"
    )
    
    st.markdown("---")
    st.markdown("### 2️⃣ Search Location")
    
    countries = sorted(LOCATIONS.keys())
    us_index = countries.index("United States") if "United States" in countries else 0
    selected_country = st.selectbox(
        "Select Country:",
        options=countries,
        index=us_index,
        help="Choose a country from Outscraper's supported locations",
        key="search_country"
    )
    
    country_data = LOCATIONS.get(selected_country, [])
    curated_areas = []
    
    if isinstance(country_data, dict):
        # US style with states and cities
        st.markdown("**🏙️ Quick Select: Cities by State**")
        st.caption("Click + to expand each state and select cities")
        for state in sorted(country_data.keys()):
            with st.expander(f"📍 {state}"):
                cities_in_state = country_data[state]
                
                # Add "Select All" button for this state
                col1, col2 = st.columns([1, 3])
                with col1:
                    if st.button(f"Select All", key=f"select_all_{state}"):
                        st.session_state[f"cities_{state}"] = cities_in_state
                        st.rerun()
                
                selected = st.multiselect(
                    f"Cities in {state}:",
                    options=cities_in_state,
                    key=f"cities_{state}",
                    label_visibility="collapsed"
                )
                curated_areas.extend(selected)
    else:
        # Other countries as list
        selected_cities = st.multiselect(
            "Select Cities:",
            options=country_data,
            default=[country_data[0]] if country_data else [],
            help="Hold Ctrl/Cmd to select multiple cities",
            key="search_cities"
        )
        curated_areas = selected_cities if selected_cities else [selected_country]
    
    # Show total selected locations
    areas = curated_areas
    if areas:
        st.info(f"📍 **Total locations selected: {len(areas)}**")
    
    st.markdown("---")
    st.markdown("### 3️⃣ Target Results")
    target_count = st.number_input(
        "Number of qualified businesses to save:",
        min_value=10,
        max_value=5000,
        value=1000,
        step=50,
        help="The scraper will keep searching until it SAVES this many businesses that pass all filters (phone + no website/FB/IG only)"
    )
    
    st.markdown("---")
    st.markdown("### 4️⃣ Start Search")
    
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
    - ✅ Phone number listed
    - ❌ No website, OR
    - 📘 Only Facebook, OR  
    - 📷 Only Instagram
    
    Businesses with regular websites or no phone are filtered out.
    """)

if start_scraping:
    if not selected_types:
        st.error("❌ Please select at least one business type")
    elif not areas:
        st.error("❌ Please select at least one location")
    else:
        with st.spinner("🔄 Initializing..."):
            initialize_sheet_headers()
            existing_rows = get_existing_rows()
            lookup = set()
            
            # Auto-resume: Count existing businesses in sheet
            initial_saved_count = 0
            for row in existing_rows[1:]:
                try:
                    name = row[0].strip().lower()
                    phone = row[1].strip().lower() if len(row) > 1 else ""
                    lookup.add((name, phone))
                    initial_saved_count += 1
                except:
                    continue
            
            st.session_state['total_saved_to_date'] = initial_saved_count
        
        st.markdown("---")
        st.markdown(f"## 🔎 Searching for Businesses (Found {initial_saved_count} in sheet)")
        
        progress_container = st.container()
        
        with progress_container:
            progress_bar = st.progress(0)
            status_text = st.empty()
            results_placeholder = st.empty()
        
        new_sheet_rows = []
        batch_rows = [] # Buffer for saving every 25
        final_results = []
        businesses_found = 0
        businesses_filtered = 0
        businesses_duplicates = 0
        
        # Total target includes what we already have
        current_session_saved = 0
        
        # Continue searching until we reach target
        search_round = 0
        max_rounds = 50  # Safety limit to prevent infinite loops
        
        while current_session_saved < target_count and search_round < max_rounds:
            search_round += 1
            
            for area in areas:
                if current_session_saved >= target_count:
                    break
                    
                for idx, category in enumerate(selected_types):
                    if current_session_saved >= target_count:
                        break
                    
                    # Update progress
                    progress_value = min(current_session_saved / target_count, 0.99)
                    progress_bar.progress(progress_value)
                    total_display = st.session_state.get('total_saved_to_date', 0) + current_session_saved
                    status_text.markdown(
                        f"**Round {search_round}:** Searching `{category}` in `{area}`... "
                        f"**{current_session_saved}/{target_count} this session** (Total: {total_display}, Scanned: {businesses_found})"
                    )
                    
                    # Search with variations to get different results each round
                    places = search_places(category, area, search_round)
                
                    if not places:
                        continue
                    
                    for p in places:
                        if current_session_saved >= target_count:
                            break
                        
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
                        
                        # Skip businesses without phone numbers
                        if not phone:
                            businesses_filtered += 1
                            continue
                        
                        row_data = {
                            "Name": name,
                            "Phone": phone,
                            "Website": website,
                            "Category": category,
                            "Address": address,
                            "Google Maps URL": url,
                            "Timestamp": datetime.datetime.now().isoformat(),
                        }
                        
                        final_results.append(row_data)
                        
                        sheet_row = [
                            row_data["Name"], row_data["Phone"], row_data["Website"], row_data["Category"],
                            row_data["Address"], row_data["Google Maps URL"], row_data["Timestamp"]
                        ]
                        
                        new_sheet_rows.append(sheet_row)
                        batch_rows.append(sheet_row)
                        current_session_saved += 1
                        lookup.add(key)

                        # Save every 25 leads automatically
                        if len(batch_rows) >= 25:
                            status_text.markdown(f"💾 **Saving batch of 25 leads to Google Sheets...**")
                            append_to_sheet(batch_rows)
                            batch_rows = [] # Clear batch buffer
            
            # If we got very few new results this round, we might be exhausting the search
            if search_round > 1 and current_session_saved < 10 * search_round:
                st.warning(f"⚠️ Limited results available. Saved {current_session_saved} qualified businesses after {search_round} rounds.")
                break
        
        # Save any remaining leads that didn't make a full batch of 25
        if batch_rows:
            with st.spinner("💾 Saving final leads..."):
                append_to_sheet(batch_rows)
        
        progress_bar.progress(1.0)
        if current_session_saved >= target_count:
            status_text.markdown(f"**✅ Target Reached!** Saved {current_session_saved} qualified businesses (scanned {businesses_found} total)")
        else:
            status_text.markdown(f"**✅ Search Complete!** Saved {current_session_saved} qualified businesses (scanned {businesses_found} total)")
        
        if current_session_saved > 0:
            st.markdown("---")
            st.success(f"✅ Successfully saved **{current_session_saved} new businesses** to Google Sheets!")
            
            col1, col2, col3, col4 = st.columns(4)
            with col1:
                st.metric("📍 Businesses Found", businesses_found)
            with col2:
                st.metric("✨ Saved This Session", current_session_saved)
            with col3:
                st.metric("🚫 Filtered Out", businesses_filtered)
            with col4:
                st.metric("🔄 Duplicates", businesses_duplicates)
            
            st.session_state['results'] = final_results
            st.session_state['areas'] = areas
            st.session_state['categories'] = selected_types
        else:
            st.warning("⚠️ No new businesses matched the criteria")

if 'results' in st.session_state and st.session_state['results']:
    st.markdown("---")
    st.markdown("## 📊 Results Dashboard")
    
    results = st.session_state['results']
    areas = st.session_state['areas']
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
