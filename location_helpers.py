"""
Location normalization and validation helpers for the Google Places scraper.
"""
import re
import io

# US State names and abbreviations for parsing
US_STATES = {
    'alabama': 'AL', 'alaska': 'AK', 'arizona': 'AZ', 'arkansas': 'AR', 'california': 'CA',
    'colorado': 'CO', 'connecticut': 'CT', 'delaware': 'DE', 'florida': 'FL', 'georgia': 'GA',
    'hawaii': 'HI', 'idaho': 'ID', 'illinois': 'IL', 'indiana': 'IN', 'iowa': 'IA',
    'kansas': 'KS', 'kentucky': 'KY', 'louisiana': 'LA', 'maine': 'ME', 'maryland': 'MD',
    'massachusetts': 'MA', 'michigan': 'MI', 'minnesota': 'MN', 'mississippi': 'MS', 'missouri': 'MO',
    'montana': 'MT', 'nebraska': 'NE', 'nevada': 'NV', 'new hampshire': 'NH', 'new jersey': 'NJ',
    'new mexico': 'NM', 'new york': 'NY', 'north carolina': 'NC', 'north dakota': 'ND', 'ohio': 'OH',
    'oklahoma': 'OK', 'oregon': 'OR', 'pennsylvania': 'PA', 'rhode island': 'RI', 'south carolina': 'SC',
    'south dakota': 'SD', 'tennessee': 'TN', 'texas': 'TX', 'utah': 'UT', 'vermont': 'VT',
    'virginia': 'VA', 'washington': 'WA', 'west virginia': 'WV', 'wisconsin': 'WI', 'wyoming': 'WY',
    # Add abbreviations as keys too
    'al': 'AL', 'ak': 'AK', 'az': 'AZ', 'ar': 'AR', 'ca': 'CA', 'co': 'CO', 'ct': 'CT', 'de': 'DE',
    'fl': 'FL', 'ga': 'GA', 'hi': 'HI', 'id': 'ID', 'il': 'IL', 'in': 'IN', 'ia': 'IA', 'ks': 'KS',
    'ky': 'KY', 'la': 'LA', 'me': 'ME', 'md': 'MD', 'ma': 'MA', 'mi': 'MI', 'mn': 'MN', 'ms': 'MS',
    'mo': 'MO', 'mt': 'MT', 'ne': 'NE', 'nv': 'NV', 'nh': 'NH', 'nj': 'NJ', 'nm': 'NM', 'ny': 'NY',
    'nc': 'NC', 'nd': 'ND', 'oh': 'OH', 'ok': 'OK', 'or': 'OR', 'pa': 'PA', 'ri': 'RI', 'sc': 'SC',
    'sd': 'SD', 'tn': 'TN', 'tx': 'TX', 'ut': 'UT', 'vt': 'VT', 'va': 'VA', 'wa': 'WA', 'wv': 'WV',
    'wi': 'WI', 'wy': 'WY'
}


def normalize_location(location_str):
    """
    Normalize a location string by trimming whitespace and basic validation.
    
    Args:
        location_str (str): Raw location string
        
    Returns:
        str: Normalized location or None if invalid
    """
    if not location_str:
        return None
    
    # Strip whitespace
    normalized = location_str.strip()
    
    # Skip empty strings
    if not normalized:
        return None
    
    # Skip obviously invalid entries
    if len(normalized) < 2:
        return None
    
    return normalized


def is_valid_zip_code(text):
    """
    Check if text looks like a US zip code (5 digits or 9 digits with hyphen).
    
    Args:
        text (str): Text to check
        
    Returns:
        bool: True if looks like a zip code
    """
    zip_pattern = r'^\d{5}(-\d{4})?$'
    return bool(re.match(zip_pattern, text.strip()))


def parse_custom_locations(text_input):
    """
    Parse custom location text input into a list of normalized locations.
    Supports comma-separated or line-separated entries.
    Handles both state abbreviations and full state names (e.g., "Albany, NY" or "Albany, New York").
    
    Args:
        text_input (str): Multi-line or comma-separated location input
        
    Returns:
        list: List of normalized location strings
    """
    if not text_input:
        return []
    
    locations = []
    
    # First split by newlines
    lines = text_input.split('\n')
    
    for line in lines:
        # Then split each line by commas
        parts = [p.strip() for p in line.split(',') if p.strip()]
        
        if not parts:
            continue
        
        # Try to detect "City, State" pattern
        i = 0
        while i < len(parts):
            # Check if we have at least 2 parts left
            if i + 1 < len(parts):
                city = parts[i]
                potential_state = parts[i + 1].lower()
                
                # Check if second part is a valid state name or abbreviation
                if potential_state in US_STATES:
                    # Convert to abbreviation format
                    state_abbr = US_STATES[potential_state]
                    location = f"{city}, {state_abbr}"
                    normalized = normalize_location(location)
                    if normalized:
                        locations.append(normalized)
                    i += 2
                    continue
                
                # Check for multi-word state names (e.g., "Albany, New York" split becomes ["Albany", "New", "York"])
                if i + 2 < len(parts):
                    two_word_state = f"{parts[i + 1].lower()} {parts[i + 2].lower()}"
                    if two_word_state in US_STATES:
                        state_abbr = US_STATES[two_word_state]
                        location = f"{city}, {state_abbr}"
                        normalized = normalize_location(location)
                        if normalized:
                            locations.append(normalized)
                        i += 3
                        continue
            
            # No state pattern detected, treat as standalone location
            normalized = normalize_location(parts[i])
            if normalized:
                locations.append(normalized)
            i += 1
    
    return locations


def parse_csv_file(uploaded_file):
    """
    Parse a CSV file containing locations.
    Expects first column to contain location strings.
    
    Args:
        uploaded_file: Streamlit UploadedFile object
        
    Returns:
        tuple: (list of locations, error message if any)
    """
    try:
        import csv
        
        # Read CSV content
        content = uploaded_file.getvalue().decode('utf-8')
        lines = content.strip().split('\n')
        
        # Use csv module for proper parsing
        reader = csv.reader(lines)
        rows = list(reader)
        
        if not rows:
            return [], "CSV file is empty"
        
        locations = []
        
        # Check if first row is a header (all cells are non-numeric strings)
        first_row = rows[0]
        is_header = all(
            cell.strip().lower() in ['location', 'city', 'town', 'village', 'zip', 'zipcode', 'place', 'area', 'state', 'name']
            for cell in first_row if cell.strip()
        )
        
        # Skip header if detected
        start_idx = 1 if is_header else 0
        
        for row in rows[start_idx:]:
            if not row or not row[0].strip():
                continue
            
            location = row[0].strip()
            
            # If there's a second column and it looks like a state abbreviation, combine them
            if len(row) > 1 and row[1].strip() and len(row[1].strip()) <= 3:
                location = f"{location}, {row[1].strip()}"
            
            normalized = normalize_location(location)
            if normalized:
                locations.append(normalized)
        
        return locations, None
    
    except Exception as e:
        return [], f"Error parsing CSV: {str(e)}"


def deduplicate_locations(locations):
    """
    Remove duplicate locations while preserving order.
    
    Args:
        locations (list): List of location strings
        
    Returns:
        list: Deduplicated list
    """
    seen = set()
    result = []
    
    for loc in locations:
        # Normalize for comparison (lowercase, strip)
        normalized = loc.lower().strip()
        if normalized not in seen:
            seen.add(normalized)
            result.append(loc)
    
    return result


def combine_and_validate_locations(curated_locations, custom_locations, csv_locations):
    """
    Combine locations from multiple sources, deduplicate, and validate.
    
    Args:
        curated_locations (list): Locations selected from dropdowns
        custom_locations (list): Locations from custom text input
        csv_locations (list): Locations from CSV upload
        
    Returns:
        tuple: (final_locations list, stats dict)
    """
    all_locations = []
    
    # Add curated locations
    all_locations.extend(curated_locations)
    
    # Add custom locations
    all_locations.extend(custom_locations)
    
    # Add CSV locations
    all_locations.extend(csv_locations)
    
    # Deduplicate
    final_locations = deduplicate_locations(all_locations)
    
    # Calculate stats
    stats = {
        'curated': len(curated_locations),
        'custom': len(custom_locations),
        'csv': len(csv_locations),
        'total_before_dedup': len(all_locations),
        'final': len(final_locations),
        'duplicates_removed': len(all_locations) - len(final_locations)
    }
    
    return final_locations, stats
