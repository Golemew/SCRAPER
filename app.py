import streamlit as st
import pandas as pd
import datetime
import os
import json
from persistent_config import (
    is_configured, save_service_account_json, save_app_config,
    get_service_account_path, get_spreadsheet_id, get_places_api_key,
    has_service_account, load_app_config, delete_service_account, delete_app_config
)
from places_client import search_places, get_place_details
from filters import should_keep_business, check_phone_required, is_chain_or_franchise
from sheets_client import append_to_sheet, get_existing_rows, initialize_sheet_headers, update_rows_batch, SHEET_GOOGLE_MODE, SHEET_FREE_MODE
from config import GOOGLE_PLACE_TYPES, LOCATIONS, CHAIN_FRANCHISES
from email_extractor import extract_email_from_website, extract_website_from_facebook
from facebook_search import search_facebook_pages
from free_search import FREE_SOURCES, search_all_free_sources, get_source_options, reset_source_stats, get_source_stats, get_source_summary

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

GOOGLE_PLACES_API_KEY = get_places_api_key()
GOOGLE_SHEETS_SPREADSHEET_ID = get_spreadsheet_id()

def show_setup_page():
    st.markdown("""
<div class='main-header'>
    <h1>🔧 Initial Setup</h1>
    <p style='font-size: 1.1rem; margin-top: 0.5rem;'>Configure your credentials once - they'll be saved permanently</p>
</div>
""", unsafe_allow_html=True)

    st.markdown("### Step 1: Google Service Account JSON")
    st.markdown("Paste the entire contents of your `service_account.json` file below. This is the JSON key file you downloaded from Google Cloud Console.")

    sa_json_input = st.text_area(
        "Service Account JSON",
        height=200,
        placeholder='{\n  "type": "service_account",\n  "project_id": "your-project",\n  ...\n}',
        key="setup_sa_json"
    )

    st.markdown("### Step 2: Google Sheets Spreadsheet ID")
    st.markdown("Find this in your Google Sheets URL: `https://docs.google.com/spreadsheets/d/`**SPREADSHEET_ID**`/edit`")

    spreadsheet_id_input = st.text_input(
        "Spreadsheet ID",
        placeholder="e.g. 1z1UkmYbqdK0pO8pWldZPyF5ijF-OE_uuTO3Y2m8dMVc",
        key="setup_spreadsheet_id"
    )

    st.markdown("### Step 3: Google Places API Key (Optional)")
    st.markdown("Required only for Google Places (Paid) mode. Free Mode works without it.")

    api_key_input = st.text_input(
        "Google Places API Key",
        type="password",
        placeholder="AIza...",
        key="setup_api_key"
    )

    if st.button("Save Configuration", type="primary", use_container_width=True):
        errors = []
        if not sa_json_input.strip():
            errors.append("Service Account JSON is required")
        if not spreadsheet_id_input.strip():
            errors.append("Spreadsheet ID is required")

        if errors:
            for e in errors:
                st.error(e)
        else:
            sa_ok = save_service_account_json(sa_json_input.strip())
            if not sa_ok:
                st.error("Invalid Service Account JSON. Make sure you paste the complete JSON content with 'type' and 'project_id' fields.")
                return

            config_ok = save_app_config(spreadsheet_id_input.strip(), api_key_input.strip())
            if not config_ok:
                st.error("Failed to save configuration. Please try again.")
                return

            st.success("Configuration saved successfully! The app will now reload.")
            st.balloons()
            st.rerun()

    st.markdown("---")
    st.markdown("##### How to get these credentials:")
    with st.expander("Google Service Account Setup", expanded=False):
        st.markdown("""
1. Go to [Google Cloud Console](https://console.cloud.google.com)
2. Create or select a project
3. Enable **Google Sheets API** and **Google Places API**
4. Go to **IAM & Admin > Service Accounts**
5. Create a service account and download the JSON key
6. Share your Google Sheet with the service account email
""")
    with st.expander("Railway / Server Deployment", expanded=False):
        st.markdown("""
If you're deploying on **Railway** or another hosting platform, you can set these as **environment variables** instead of pasting them here:

- `GOOGLE_SERVICE_ACCOUNT_JSON` - paste the entire service account JSON content
- `GOOGLE_SHEETS_SPREADSHEET_ID` - your spreadsheet ID
- `GOOGLE_PLACES_API_KEY` - your Places API key (optional, for paid mode)

Set these in Railway's **Variables** tab and the app will use them automatically without needing this setup page.
""")

if not is_configured():
    show_setup_page()
    st.stop()

st.markdown("""
<div class='main-header'>
    <h1>🔍 Google Places Business Scraper</h1>
    <p style='font-size: 1.1rem; margin-top: 0.5rem;'>Find businesses and save them to Google Sheets</p>
</div>
""", unsafe_allow_html=True)

with st.sidebar:
    st.markdown("# ⚙️ Search Configuration")
    
    with st.expander("🔑 Credentials", expanded=False):
        api_key_set = bool(GOOGLE_PLACES_API_KEY)
        sheet_id_set = bool(GOOGLE_SHEETS_SPREADSHEET_ID)
        sa_set = has_service_account()
        
        st.markdown(f"**Google Places API Key:** {'✅ Configured' if api_key_set else '⚠️ Not set (Free Mode only)'}")
        st.markdown(f"**Google Sheets ID:** {'✅ Configured' if sheet_id_set else '❌ Not set'}")
        st.markdown(f"**Service Account:** {'✅ Configured' if sa_set else '❌ Not set'}")
        
        if st.button("Reconfigure Credentials", key="reconfig_btn"):
            delete_service_account()
            delete_app_config()
            st.rerun()
    
    # Load filters from session state if available
    def get_session_val(key, default):
        return st.session_state.get(f"filter_{key}", default)

    st.markdown("### 0️⃣ Search Mode")
    
    saved_search_mode = get_session_val("search_mode", "Google Places (Paid)")
    mode_options = ["Google Places (Paid)", "Free Mode (25+ Sources)", "Both"]
    mode_index = mode_options.index(saved_search_mode) if saved_search_mode in mode_options else 0
    
    search_mode = st.radio(
        "Choose search mode:",
        options=mode_options,
        index=mode_index,
        help="Google Places uses your API quota. Free Mode scrapes public directories at no cost."
    )
    
    selected_free_sources = []
    if search_mode in ["Free Mode (25+ Sources)", "Both"]:
        with st.expander("🆓 Configure Free Sources", expanded=True):
            st.caption("Select which directories to search (all selected by default)")
            
            source_options = list(FREE_SOURCES.keys())
            source_names = [FREE_SOURCES[s]['name'] for s in source_options]
            
            col_all, col_none = st.columns(2)
            with col_all:
                if st.button("Select All", key="select_all_sources"):
                    st.session_state["free_sources"] = source_options
                    st.rerun()
            with col_none:
                if st.button("Clear All", key="clear_all_sources"):
                    st.session_state["free_sources"] = []
                    st.rerun()
            
            saved_sources = get_session_val("free_sources", source_options)
            valid_saved_sources = [s for s in saved_sources if s in source_options]
            default_sources = valid_saved_sources if valid_saved_sources else source_options
            selected_free_sources = st.multiselect(
                "Sources to search:",
                options=source_options,
                default=default_sources,
                format_func=lambda x: FREE_SOURCES[x]['name'],
                key="free_sources_select"
            )
            
            st.info(f"**{len(selected_free_sources)}** sources selected")
    
    st.markdown("---")
    st.markdown("### 1️⃣ Select Business Types")
    
    use_custom_categories = st.toggle("Paste custom categories list", value=get_session_val("use_custom", False))
    
    custom_categories_text = ""
    if use_custom_categories:
        custom_categories_text = st.text_area(
            "Paste categories (one per line):",
            value=get_session_val("custom_cats", ""),
            placeholder="Dentist\nRoofing Contractor\nPlumber",
            help="Enter each business category on a new line"
        )
        selected_types = [c.strip() for c in (custom_categories_text or "").split("\n") if c.strip()]
    else:
        selected_types = st.multiselect(
            "Choose one or more categories:",
            options=sorted(GOOGLE_PLACE_TYPES),
            default=get_session_val("types", []),
            help="Hold Ctrl/Cmd to select multiple types",
            key="place_types"
        )
    
    st.markdown("---")
    st.markdown("### 2️⃣ Search Location")
    
    countries = sorted(LOCATIONS.keys())
    us_index = countries.index("United States") if "United States" in countries else 0
    saved_country = get_session_val("country", "United States")
    country_index = countries.index(saved_country) if saved_country in countries else us_index
    
    selected_country = st.selectbox(
        "Select Country:",
        options=countries,
        index=country_index,
        help="Choose a country from Outscraper's supported locations",
        key="search_country"
    )
    
    country_data = LOCATIONS.get(selected_country, [])
    curated_areas = []
    
    if isinstance(country_data, dict):
        st.markdown("**🏙️ Quick Select: Cities by State**")
        st.caption("Click + to expand each state and select cities")
        for state in sorted(country_data.keys()):
            with st.expander(f"📍 {state}"):
                cities_in_state = country_data[state]
                
                col1, col2 = st.columns([1, 3])
                with col1:
                    if st.button(f"Select All", key=f"select_all_{state}"):
                        st.session_state[f"cities_{state}"] = cities_in_state
                        st.rerun()
                
                selected = st.multiselect(
                    f"Cities in {state}:",
                    options=cities_in_state,
                    default=get_session_val(f"cities_{state}", []),
                    key=f"cities_{state}",
                    label_visibility="collapsed"
                )
                for city in selected:
                    curated_areas.append(f"{city}, {state}")
    else:
        selected_cities = st.multiselect(
            "Select Cities:",
            options=country_data,
            default=get_session_val("cities", [country_data[0]] if country_data else []),
            help="Hold Ctrl/Cmd to select multiple cities",
            key="search_cities"
        )
        curated_areas = selected_cities if selected_cities else [selected_country]
    
    areas = curated_areas
    if areas:
        st.info(f"📍 **Total locations selected: {len(areas)}**")
    
    st.markdown("---")
    st.markdown("### 3️⃣ Target Results")
    target_count = st.number_input(
        "Number of qualified businesses to save:",
        min_value=10,
        max_value=25000,
        value=get_session_val("target", 1000),
        step=50,
        help="The scraper will keep searching until it SAVES this many businesses"
    )
    
    st.markdown("---")
    st.markdown("### 4️⃣ Extra Features")
    
    extract_emails = st.checkbox(
        "📧 Extract Emails from Websites",
        value=get_session_val("extract_emails", True),
        help="Automatically extract emails when a business has a website (disable to skip)"
    )
    
    search_facebook = st.checkbox(
        "📘 Also Search Facebook Pages",
        value=get_session_val("search_fb", True),
        help="Search Google for Facebook pages matching your business types and locations"
    )
    
    enrich_google_maps = st.checkbox(
        "🗺️ Look Up Google Maps URLs (Free Mode)",
        value=get_session_val("enrich_maps", True),
        help="For Free Mode results, search for each business on Google Maps to add their Maps URL. Adds ~1 sec per business."
    )
    
    st.markdown("---")
    st.markdown("### 🌐 Proxy Settings (Optional)")
    
    proxy_text = st.text_area(
        "Proxies (one per line)",
        value=get_session_val("proxy_text", ""),
        height=100,
        help="Enter proxies in format IP:PORT:USERNAME:PASSWORD (one per line). Multiple proxies will be rotated automatically. Leave empty to use server IP."
    )
    st.session_state["filter_proxy_text"] = proxy_text
    
    if proxy_text.strip():
        proxy_count = len([p for p in proxy_text.strip().split('\n') if p.strip() and not p.strip().startswith('#')])
        st.caption(f"✓ {proxy_count} proxy(ies) configured - will rotate automatically")
    
    st.markdown("---")
    st.markdown("### 5️⃣ Filter Settings")
    
    require_phone = st.checkbox(
        "📞 Require Phone Number",
        value=get_session_val("require_phone", True),
        help="Only save businesses that have a phone number listed"
    )
    
    website_options = [
        ("All businesses", "all"),
        ("Has real website (not social)", "has_website"),
        ("No website at all", "no_website"),
        ("Only social media (FB/IG)", "social_only"),
        ("No real website (none or social only)", "no_real_website"),
        ("Has any web presence (website or social)", "has_any"),
    ]
    saved_web_filter = get_session_val("web_filter", "all")
    web_filter_index = 0
    if saved_web_filter:
        for i, opt in enumerate(website_options):
            if opt[1] == saved_web_filter:
                web_filter_index = i
                break

    website_filter = st.selectbox(
        "🌐 Website Filter:",
        options=website_options,
        format_func=lambda x: x[0] if x else "",
        index=web_filter_index,
        help="Filter businesses by their web presence"
    )
    website_filter_value = website_filter[1]
    
    st.markdown("**⭐ Reviews Filter** (0 = no filter)")
    col_rev1, col_rev2 = st.columns(2)
    with col_rev1:
        min_reviews = st.number_input("Min Reviews:", min_value=0, max_value=10000, value=get_session_val("min_reviews", 0), step=1)
    with col_rev2:
        max_reviews = st.number_input("Max Reviews:", min_value=0, max_value=10000, value=get_session_val("max_reviews", 0), step=1, help="0 = no maximum")
    
    st.markdown("**📷 Photos Filter** (0 = no filter)")
    col_ph1, col_ph2 = st.columns(2)
    with col_ph1:
        min_photos = st.number_input("Min Photos:", min_value=0, max_value=100, value=get_session_val("min_photos", 0), step=1)
    with col_ph2:
        max_photos = st.number_input("Max Photos:", min_value=0, max_value=100, value=get_session_val("max_photos", 0), step=1, help="0 = no maximum")
    
    st.markdown("**🔗 Filter Logic for Reviews & Photos**")
    filter_logic = st.radio(
        "How should reviews and photos filters combine?",
        options=["AND (must pass ALL filters)", "OR (must pass ANY filter)"],
        index=0 if get_session_val("filter_logic", "AND") == "AND" else 1,
        help="AND = business must meet ALL filter criteria. OR = business passes if it meets ANY one filter.",
        horizontal=True
    )
    filter_logic_value = "AND" if "AND" in filter_logic else "OR"
    
    exclude_chains = st.checkbox(
        "🏪 Exclude Chains & Franchises",
        value=get_session_val("exclude_chains", True),
        help="Filter out known chain businesses and franchises (500+ brands like McDonald's, Starbucks, Walmart, etc.)"
    )
    
    # Save current filters to session state for persistence
    st.session_state["filter_use_custom"] = use_custom_categories
    if use_custom_categories:
        st.session_state["filter_custom_cats"] = custom_categories_text
    else:
        st.session_state["filter_types"] = selected_types
    st.session_state["filter_country"] = selected_country
    st.session_state["filter_target"] = target_count
    st.session_state["filter_extract_emails"] = extract_emails
    st.session_state["filter_search_fb"] = search_facebook
    st.session_state["filter_enrich_maps"] = enrich_google_maps
    st.session_state["filter_require_phone"] = require_phone
    st.session_state["filter_web_filter"] = website_filter_value
    st.session_state["filter_min_reviews"] = min_reviews
    st.session_state["filter_max_reviews"] = max_reviews
    st.session_state["filter_min_photos"] = min_photos
    st.session_state["filter_max_photos"] = max_photos
    st.session_state["filter_filter_logic"] = filter_logic_value
    st.session_state["filter_exclude_chains"] = exclude_chains
    st.session_state["filter_search_mode"] = search_mode
    st.session_state["filter_free_sources"] = selected_free_sources
    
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

if start_scraping:
    if not selected_types:
        st.error("❌ Please select at least one business type")
    elif not areas:
        st.error("❌ Please select at least one location")
    elif search_mode in ["Free Mode (25+ Sources)", "Both"] and not selected_free_sources:
        st.error("❌ Please select at least one free source to search")
    else:
        with st.spinner("🔄 Initializing sheets..."):
            if search_mode in ["Google Places API (Paid)", "Both"]:
                initialize_sheet_headers(sheet_name=SHEET_GOOGLE_MODE)
            if search_mode in ["Free Mode (25+ Sources)", "Both"]:
                initialize_sheet_headers(sheet_name=SHEET_FREE_MODE)
            
            lookup = set()
            initial_saved_count = 0
            existing_fb_urls = set()
            
            import re as _re
            for sn in [SHEET_GOOGLE_MODE, SHEET_FREE_MODE]:
                existing_rows = get_existing_rows(sheet_name=sn)
                for row in existing_rows[1:]:
                    try:
                        name = row[0].strip().lower()
                        address = row[6].strip().lower() if len(row) > 6 else ""
                        addr_parts = _re.sub(r'[^a-z0-9\s]', '', address).split()
                        addr_key = ' '.join(sorted(set(addr_parts)))[:50] if addr_parts else ''
                        if not addr_key:
                            addr_key = f"sheet:{sn}:{initial_saved_count}"
                        lookup.add((name, addr_key))
                        initial_saved_count += 1
                        if len(row) > 4 and row[4]:
                            existing_fb_urls.add(row[4].strip().lower())
                    except:
                        continue
            
            st.session_state['total_saved_to_date'] = initial_saved_count
            st.session_state['existing_fb_urls'] = existing_fb_urls
        
        st.markdown("---")
        mode_label = search_mode.split(" (")[0]
        st.markdown(f"## 🔎 Searching for Businesses - {mode_label} (Found {initial_saved_count} in sheet)")
        
        progress_container = st.container()
        
        with progress_container:
            progress_bar = st.progress(0)
            status_text = st.empty()
            results_placeholder = st.empty()
        
        new_sheet_rows = []
        batch_rows = []
        final_results = []
        businesses_found = 0
        businesses_filtered = 0
        businesses_duplicates = 0
        emails_found = 0
        free_mode_found = 0
        
        current_session_saved = 0
        
        # ==================== GOOGLE PLACES SEARCH ====================
        if search_mode in ["Google Places (Paid)", "Both"]:
            search_round = 0
            max_rounds = 50
            
            while current_session_saved < target_count and search_round < max_rounds:
                search_round += 1
                
                for area in areas:
                    if current_session_saved >= target_count:
                        break
                        
                    for idx, category in enumerate(selected_types):
                        if current_session_saved >= target_count:
                            break
                        
                        progress_value = min(current_session_saved / target_count, 0.99)
                        progress_bar.progress(progress_value)
                        total_display = st.session_state.get('total_saved_to_date', 0) + current_session_saved
                        extra_info = f" | Emails: {emails_found}" if extract_emails else ""
                        status_text.markdown(
                            f"**Round {search_round}:** Searching `{category}` in `{area}`... "
                            f"**{current_session_saved}/{target_count} this session** (Total: {total_display}, Scanned: {businesses_found}{extra_info})"
                        )
                        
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
                            
                            import re as _re
                            addr_raw = address.lower().strip()
                            addr_key = ' '.join(sorted(set(_re.sub(r'[^a-z0-9\s]', '', addr_raw).split())))[:50]
                            key = (name.lower(), addr_key)
                            if key in lookup:
                                businesses_duplicates += 1
                                continue
                            
                            if not check_phone_required(phone, require_phone):
                                businesses_filtered += 1
                                continue
                            
                            if not should_keep_business(website, website_filter_value):
                                businesses_filtered += 1
                                continue
                            
                            if exclude_chains and is_chain_or_franchise(name, CHAIN_FRANCHISES):
                                businesses_filtered += 1
                                continue
                            
                            rating = details.get("rating") or ""
                            reviews_count = details.get("reviews_count") or 0
                            photos_count = details.get("photos_count") or 0
                            
                            # Check reviews filter
                            reviews_pass = True
                            if min_reviews > 0 and (not reviews_count or reviews_count < min_reviews):
                                reviews_pass = False
                            if max_reviews > 0 and reviews_count and reviews_count > max_reviews:
                                reviews_pass = False
                            
                            # Check photos filter
                            photos_pass = True
                            if min_photos > 0 and photos_count < min_photos:
                                photos_pass = False
                            if max_photos > 0 and photos_count > max_photos:
                                photos_pass = False
                            
                            # Apply AND/OR logic for reviews and photos filters
                            has_reviews_filter = min_reviews > 0 or max_reviews > 0
                            has_photos_filter = min_photos > 0 or max_photos > 0
                            
                            if has_reviews_filter or has_photos_filter:
                                if filter_logic_value == "AND":
                                    # Must pass ALL active filters
                                    if has_reviews_filter and not reviews_pass:
                                        businesses_filtered += 1
                                        continue
                                    if has_photos_filter and not photos_pass:
                                        businesses_filtered += 1
                                        continue
                                else:
                                    # OR logic: must pass ANY ONE active filter
                                    passes_any = False
                                    if has_reviews_filter and reviews_pass:
                                        passes_any = True
                                    if has_photos_filter and photos_pass:
                                        passes_any = True
                                    if not passes_any:
                                        businesses_filtered += 1
                                        continue
                            
                            email = ""
                            facebook_url = ""
                            if website and "facebook.com" not in (website or "").lower() and "instagram.com" not in (website or "").lower():
                                if extract_emails:
                                    status_text.markdown(f"📧 Extracting email and FB link from {website[:50]}...")
                                    email, facebook_url = extract_email_from_website(website, proxy_string=proxy_text)
                                    if email:
                                        emails_found += 1
                            
                            row_data = {
                                "Name": name,
                                "Phone": phone,
                                "Website": website,
                                "Email": email,
                                "Facebook URL": facebook_url,
                                "Category": category,
                                "Address": address,
                                "Google Maps URL": url,
                                "Rating": rating,
                                "Reviews": reviews_count,
                                "Photos": photos_count,
                                "Timestamp": datetime.datetime.now().isoformat(),
                                "Source": "Google Places",
                            }
                            
                            final_results.append(row_data)
                            
                            sheet_row = [
                                row_data["Name"], row_data["Phone"], row_data["Website"], row_data["Email"],
                                row_data["Facebook URL"], row_data["Category"], row_data["Address"], 
                                row_data["Google Maps URL"], str(row_data["Rating"]), str(row_data["Reviews"]), str(row_data["Photos"]), row_data["Timestamp"], row_data["Source"]
                            ]
                            
                            new_sheet_rows.append(sheet_row)
                            batch_rows.append(sheet_row)
                            current_session_saved += 1
                            lookup.add(key)

                            if len(batch_rows) >= 25:
                                status_text.markdown(f"💾 **Saving batch of 25 leads to Google Sheets...**")
                                append_to_sheet(batch_rows, sheet_name=SHEET_GOOGLE_MODE)
                                batch_rows = []
                
                if search_round > 1 and current_session_saved < 10 * search_round:
                    st.warning(f"⚠️ Limited results available. Saved {current_session_saved} qualified businesses after {search_round} rounds.")
                    break
        
        # Save any remaining batch from Google Places
        if batch_rows:
            with st.spinner("💾 Saving Google Places leads..."):
                append_to_sheet(batch_rows, sheet_name=SHEET_GOOGLE_MODE)
                batch_rows = []
        
        # ==================== FREE MODE SEARCH ====================
        if search_mode in ["Free Mode (25+ Sources)", "Both"]:
            st.markdown("---")
            st.markdown("## 🆓 Free Mode - Searching Public Directories...")
            
            reset_source_stats()
            
            col_status, col_dashboard = st.columns([1, 1])
            
            with col_status:
                st.markdown("### Search Progress")
                free_progress = st.progress(0)
                free_status = st.empty()
                running_indicator = st.empty()
                running_indicator.markdown("🟢 **RUNNING**")
            
            with col_dashboard:
                st.markdown("### Source Statistics")
                source_dashboard = st.empty()
            
            remaining_target = target_count - current_session_saved
            if remaining_target <= 0:
                free_status.markdown("✅ Target already reached from Google Places search")
                running_indicator.markdown("🔴 **STOPPED** - Target reached")
            else:
                def update_free_progress(msg):
                    free_status.markdown(msg)
                    source_dashboard.markdown(f"```\n{get_source_summary()}\n```" if get_source_summary() else "Initializing...")
                
                def update_free_status(msg):
                    free_status.markdown(f"**{msg}**")
                    source_dashboard.markdown(f"```\n{get_source_summary()}\n```" if get_source_summary() else "Initializing...")
                
                free_results = search_all_free_sources(
                    categories=selected_types,
                    locations=areas,
                    selected_sources=selected_free_sources,
                    target_count=remaining_target,
                    results_per_source=100,
                    extract_details=True,
                    progress_callback=update_free_progress,
                    status_callback=update_free_status,
                    proxy_text=proxy_text,
                    enrich_google_maps=enrich_google_maps
                )
                
                existing_free_rows = get_existing_rows(sheet_name=SHEET_FREE_MODE)
                sheet_next_row = len(existing_free_rows) + 1

                free_batch = []
                saved_rows_info = []
                for fr in free_results:
                    name = fr.get('name', '').strip()
                    phone = fr.get('phone', '').strip()
                    email = fr.get('email', '')
                    website = fr.get('website', '')
                    
                    address_raw = (fr.get('address', '') or fr.get('location', '')).lower().strip()
                    addr_parts = _re.sub(r'[^a-z0-9\s]', '', address_raw).split()
                    addr_key = ' '.join(sorted(set(addr_parts)))[:50] if addr_parts else ''
                    if not addr_key:
                        source_url = fr.get('source_url', '')
                        if source_url:
                            addr_key = f"url:{hash(source_url) % 100000}"
                        else:
                            addr_key = f"src:{fr.get('source', 'unknown')}"
                    key = (name.lower(), addr_key)
                    if key in lookup and key[0]:
                        businesses_duplicates += 1
                        continue
                    
                    if require_phone and not phone:
                        businesses_filtered += 1
                        continue
                    
                    if not should_keep_business(website, website_filter_value):
                        businesses_filtered += 1
                        continue
                    
                    if exclude_chains and is_chain_or_franchise(name, CHAIN_FRANCHISES):
                        businesses_filtered += 1
                        continue
                    
                    facebook_url = ''
                    source_url = fr.get('source_url', '')
                    source_name_lower = fr.get('source', '').lower()
                    
                    if 'facebook' in source_name_lower and source_url:
                        facebook_url = source_url
                    
                    source_name = fr.get('source', 'Free Mode')
                    category_with_source = fr.get('business_type', '') + f" (via {source_name})"
                    google_maps_url = fr.get('google_maps_url', '')
                    row_data = {
                        "Name": name,
                        "Phone": phone,
                        "Website": website,
                        "Email": email,
                        "Facebook URL": facebook_url or (fr.get('source_url', '') if 'facebook' in source_name.lower() else ''),
                        "Category": category_with_source,
                        "Address": fr.get('address', '') or fr.get('location', ''),
                        "Google Maps URL": google_maps_url,
                        "Rating": "",
                        "Reviews": "",
                        "Photos": "",
                        "Timestamp": datetime.datetime.now().isoformat(),
                        "Source": source_name,
                    }
                    
                    if not row_data["Facebook URL"] and 'facebook' not in source_name.lower():
                        row_data["Facebook URL"] = ""
                    
                    final_results.append(row_data)
                    
                    sheet_row = [
                        row_data["Name"], row_data["Phone"], row_data["Website"], row_data["Email"],
                        row_data["Facebook URL"], row_data["Category"], row_data["Address"], 
                        row_data["Google Maps URL"], str(row_data["Rating"]), str(row_data["Reviews"]), str(row_data["Photos"]), row_data["Timestamp"], row_data["Source"]
                    ]
                    
                    free_batch.append(sheet_row)
                    saved_rows_info.append({
                        'row_num': sheet_next_row + free_mode_found,
                        'row_data': row_data,
                        'website': website,
                        'facebook_url': facebook_url,
                        'source_name': source_name,
                    })
                    current_session_saved += 1
                    free_mode_found += 1
                    lookup.add(key)
                    
                    if len(free_batch) >= 25:
                        free_status.markdown(f"Saving {len(free_batch)} leads to Google Sheets...")
                        append_to_sheet(free_batch, sheet_name=SHEET_FREE_MODE)
                        free_batch = []
                        source_dashboard.markdown(f"```\n{get_source_summary()}\n```")
                
                if free_batch:
                    free_status.markdown(f"Saving final {len(free_batch)} leads to Google Sheets...")
                    append_to_sheet(free_batch, sheet_name=SHEET_FREE_MODE)
                    free_batch = []
                
                free_progress.progress(0.8)
                source_dashboard.markdown(f"```\n{get_source_summary()}\n```")
                free_status.markdown(f"Saved **{free_mode_found}** leads. Starting email/Facebook enrichment...")

                if extract_emails and saved_rows_info:
                    enrich_updates = []
                    for idx, info in enumerate(saved_rows_info):
                        website = info['website']
                        facebook_url = info['facebook_url']
                        email = info['row_data']['Email']
                        updated = False

                        if website and 'facebook.com' not in website.lower() and 'instagram.com' not in website.lower():
                            free_status.markdown(f"📧 ({idx+1}/{len(saved_rows_info)}) Extracting email from {website[:50]}...")
                            extracted_email, fb_url = extract_email_from_website(website, proxy_string=proxy_text)
                            if extracted_email:
                                email = extracted_email
                                info['row_data']['Email'] = email
                                emails_found += 1
                                updated = True
                            if fb_url and not facebook_url:
                                facebook_url = fb_url
                                info['row_data']['Facebook URL'] = facebook_url
                                updated = True

                        if facebook_url and (not website or not email):
                            free_status.markdown(f"({idx+1}/{len(saved_rows_info)}) Extracting data from Facebook page...")
                            fb_website, fb_email = extract_website_from_facebook(facebook_url, proxy_string=proxy_text)
                            if fb_website and not website:
                                website = fb_website
                                info['row_data']['Website'] = website
                                updated = True
                            if fb_email and not email:
                                email = fb_email
                                info['row_data']['Email'] = email
                                emails_found += 1
                                updated = True

                        if website and not email and 'facebook.com' not in website.lower():
                            free_status.markdown(f"📧 ({idx+1}/{len(saved_rows_info)}) Extracting email from {website[:50]}...")
                            extracted_email, _ = extract_email_from_website(website, proxy_string=proxy_text)
                            if extracted_email:
                                email = extracted_email
                                info['row_data']['Email'] = email
                                emails_found += 1
                                updated = True

                        if updated:
                            rd = info['row_data']
                            updated_row = [
                                rd["Name"], rd["Phone"], rd["Website"], rd["Email"],
                                rd["Facebook URL"], rd["Category"], rd["Address"],
                                rd["Google Maps URL"], str(rd["Rating"]), str(rd["Reviews"]), str(rd["Photos"]), rd["Timestamp"], rd["Source"]
                            ]
                            enrich_updates.append((info['row_num'], updated_row))

                        if len(enrich_updates) >= 25:
                            free_status.markdown(f"Updating {len(enrich_updates)} enriched rows in Google Sheets...")
                            update_rows_batch(enrich_updates, sheet_name=SHEET_FREE_MODE)
                            enrich_updates = []

                    if enrich_updates:
                        free_status.markdown(f"Updating final {len(enrich_updates)} enriched rows in Google Sheets...")
                        update_rows_batch(enrich_updates, sheet_name=SHEET_FREE_MODE)

                free_progress.progress(1.0)
                running_indicator.markdown("**STOPPED** - Search complete")
                source_dashboard.markdown(f"```\n{get_source_summary()}\n```")
                free_status.markdown(f"Free Mode complete! Found **{free_mode_found}** leads from {len(selected_free_sources)} sources")
        
        if batch_rows:
            with st.spinner("💾 Saving final leads..."):
                append_to_sheet(batch_rows, sheet_name=SHEET_GOOGLE_MODE)
        
        if search_facebook and current_session_saved > 0:
            st.markdown("---")
            st.markdown("## 📘 Searching Facebook Pages...")
            fb_progress = st.progress(0)
            fb_status = st.empty()
            
            fb_results = []
            total_fb_searches = len(selected_types) * len(areas)
            fb_search_count = 0
            
            for area in areas:
                for category in selected_types:
                    fb_search_count += 1
                    fb_progress.progress(fb_search_count / total_fb_searches)
                    fb_status.markdown(f"Searching Facebook for `{category}` in `{area}`...")
                    
                    fb_pages = search_facebook_pages(category, area, num_results=5)
                    
                    for fb_page in fb_pages:
                        fb_url = fb_page.get('facebook_url', '')
                        fb_name = fb_page.get('page_name', '')
                        
                        existing_fb = st.session_state.get('existing_fb_urls', set())
                        session_fb_urls = [r.get('Facebook URL', '').lower() for r in final_results if r.get('Facebook URL')]
                        
                        if fb_url and fb_url.lower() not in existing_fb and fb_url.lower() not in session_fb_urls:
                            fb_row_data = {
                                "Name": fb_name,
                                "Phone": "",
                                "Website": "",
                                "Email": "",
                                "Facebook URL": fb_url,
                                "Category": category,
                                "Address": area,
                                "Google Maps URL": "",
                                "Rating": "",
                                "Reviews": "",
                                "Photos": "",
                                "Timestamp": datetime.datetime.now().isoformat(),
                                "Source": "Facebook Search",
                            }
                            fb_results.append(fb_row_data)
                            existing_fb.add(fb_url.lower())
            
            if fb_results:
                fb_sheet_rows = [
                    [r["Name"], r["Phone"], r["Website"], r["Email"], r["Facebook URL"], 
                     r["Category"], r["Address"], r["Google Maps URL"], str(r["Rating"]), str(r["Reviews"]), str(r["Photos"]), r["Timestamp"], r["Source"]]
                    for r in fb_results
                ]
                append_to_sheet(fb_sheet_rows, sheet_name=SHEET_FREE_MODE)
                final_results.extend(fb_results)
                fb_status.markdown(f"✅ Found {len(fb_results)} Facebook pages!")
            else:
                fb_status.markdown("No additional Facebook pages found.")
            
            fb_progress.progress(1.0)
        
        progress_bar.progress(1.0)
        if current_session_saved >= target_count:
            status_text.markdown(f"**✅ Target Reached!** Saved {current_session_saved} qualified businesses (scanned {businesses_found} total)")
        else:
            status_text.markdown(f"**✅ Search Complete!** Saved {current_session_saved} qualified businesses (scanned {businesses_found} total)")
        
        if current_session_saved > 0:
            st.markdown("---")
            st.success(f"✅ Successfully saved **{current_session_saved} new businesses** to Google Sheets!")
            
            cols = st.columns(6)
            with cols[0]:
                st.metric("📍 Scanned", businesses_found)
            with cols[1]:
                st.metric("✨ Saved", current_session_saved)
            with cols[2]:
                st.metric("🆓 Free Mode", free_mode_found)
            with cols[3]:
                st.metric("🚫 Filtered", businesses_filtered)
            with cols[4]:
                st.metric("🔄 Duplicates", businesses_duplicates)
            with cols[5]:
                st.metric("📧 Emails", emails_found)
            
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
    no_site = sum(1 for r in results if not r.get("Website"))
    with_email = sum(1 for r in results if r.get("Email"))
    with_fb = sum(1 for r in results if r.get("Facebook URL"))
    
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
                <div style='font-size: 2.5rem; font-weight: bold; color: #10b981;'>""" + str(with_email) + """</div>
                <div style='color: #666; font-size: 0.9rem; margin-top: 0.5rem;'>With Email</div>
            </div>
        </div>
        """, unsafe_allow_html=True)
    
    with col4:
        st.markdown("""
        <div class='metric-container'>
            <div style='text-align: center;'>
                <div style='font-size: 2.5rem; font-weight: bold; color: #3b82f6;'>""" + str(with_fb) + """</div>
                <div style='color: #666; font-size: 0.9rem; margin-top: 0.5rem;'>With Facebook</div>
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
            "Email": st.column_config.TextColumn("Email", width="small"),
            "Facebook URL": st.column_config.LinkColumn("Facebook", width="small"),
            "Category": st.column_config.TextColumn("Type", width="small"),
            "Address": st.column_config.TextColumn("Address", width="medium"),
            "Google Maps URL": st.column_config.LinkColumn("Maps", width="small"),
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
        avg_contacts = len([r for r in results if r.get("Phone")]) / len(results) * 100 if results else 0
        st.metric("With Phone", f"{avg_contacts:.0f}%")
    
    with stat_col3:
        email_pct = len([r for r in results if r.get("Email")]) / len(results) * 100 if results else 0
        st.metric("With Email", f"{email_pct:.0f}%")

st.markdown("---")
st.markdown("""
<div style='text-align: center; color: #666; padding: 2rem; font-size: 0.9rem;'>
    <p>💡 <strong>Tip:</strong> Share your Google Sheet with: <code>maps-scarper@maps-scrapper-479109.iam.gserviceaccount.com</code></p>
    <p style='margin-top: 0.5rem;'>Data is automatically saved to your Google Sheet as businesses are found</p>
</div>
""", unsafe_allow_html=True)
