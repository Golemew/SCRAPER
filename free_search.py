import re
import time
import random
import requests
from bs4 import BeautifulSoup
from urllib.parse import quote_plus, unquote
from utils import retry

USER_AGENTS = [
    'Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/120.0.0.0 Safari/537.36',
    'Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/120.0.0.0 Safari/537.36',
    'Mozilla/5.0 (Windows NT 10.0; Win64; x64; rv:121.0) Gecko/20100101 Firefox/121.0',
    'Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) AppleWebKit/605.1.15 (KHTML, like Gecko) Version/17.2 Safari/605.1.15',
    'Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/119.0.0.0 Safari/537.36',
    'Mozilla/5.0 (X11; Linux x86_64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/120.0.0.0 Safari/537.36',
]

def get_random_headers():
    return {
        'User-Agent': random.choice(USER_AGENTS),
        'Accept': 'text/html,application/xhtml+xml,application/xml;q=0.9,image/webp,*/*;q=0.8',
        'Accept-Language': 'en-US,en;q=0.5',
        'Accept-Encoding': 'gzip, deflate',
        'DNT': '1',
        'Connection': 'keep-alive',
        'Upgrade-Insecure-Requests': '1',
    }

FREE_SOURCES = {
    "yellowpages": {
        "name": "Yellow Pages",
        "enabled": True,
        "search_type": "direct"
    },
    "bbb": {
        "name": "BBB",
        "enabled": True,
        "search_type": "direct"
    }
}

PHONE_PATTERN = re.compile(r'\+?1?[-.\s]?\(?[0-9]{3}\)?[-.\s]?[0-9]{3}[-.\s]?[0-9]{4}')
EMAIL_PATTERN = re.compile(r'[a-zA-Z0-9._%+-]+@[a-zA-Z0-9.-]+\.[a-zA-Z]{2,}')


def get_enabled_sources():
    return {k: v for k, v in FREE_SOURCES.items() if v.get("enabled", True)}


def format_location(location: str) -> tuple:
    """Parse location into city and state."""
    parts = location.replace(',', ' ').split()
    if len(parts) >= 2:
        state = parts[-1].upper()
        city = ' '.join(parts[:-1])
        return city, state
    return location, ''


@retry(attempts=3, delay=2)
def search_yellowpages(business_type: str, location: str, num_results: int = 100) -> list:
    """Search Yellow Pages directly with pagination."""
    city, state = format_location(location)
    
    all_results = []
    page = 1
    max_pages = 5
    
    while len(all_results) < num_results and page <= max_pages:
        search_url = f"https://www.yellowpages.com/search?search_terms={quote_plus(business_type)}&geo_location_terms={quote_plus(f'{city}, {state}')}&page={page}"
        
        time.sleep(random.uniform(1.5, 3.0))
        
        try:
            response = requests.get(search_url, headers=get_random_headers(), timeout=15)
            
            if response.status_code != 200:
                print(f"Yellow Pages returned status {response.status_code} on page {page}")
                break
            
            soup = BeautifulSoup(response.text, 'html.parser')
            business_cards = soup.find_all('div', class_='result')
            
            if not business_cards:
                break
            
            for card in business_cards:
                try:
                    name_elem = card.find('a', class_='business-name')
                    name = name_elem.get_text(strip=True) if name_elem else ''
                    
                    if not name:
                        continue
                    
                    phone_elem = card.find('div', class_='phone') or card.find('div', class_='phones')
                    phone = phone_elem.get_text(strip=True) if phone_elem else ''
                    
                    address_elem = card.find('div', class_='street-address')
                    locality_elem = card.find('div', class_='locality')
                    address_parts = []
                    if address_elem:
                        address_parts.append(address_elem.get_text(strip=True))
                    if locality_elem:
                        address_parts.append(locality_elem.get_text(strip=True))
                    address = ', '.join(address_parts)
                    
                    website_elem = card.find('a', class_='track-visit-website')
                    website = website_elem.get('href', '') if website_elem else ''
                    
                    # Filter out fake/placeholder websites
                    fake_domains = ['localsearch.com', 'local.com', 'yext.com', 'yellowpages.com', 'superpages.com']
                    if website and any(fake in website.lower() for fake in fake_domains):
                        website = ''
                    
                    link = name_elem.get('href', '') if name_elem else ''
                    source_url = f"https://www.yellowpages.com{link}" if link.startswith('/') else link
                    
                    all_results.append({
                        'name': name,
                        'phone': phone,
                        'email': '',
                        'address': address,
                        'website': website,
                        'source_url': source_url,
                        'source': 'Yellow Pages'
                    })
                except Exception as e:
                    continue
            
            page += 1
            
        except Exception as e:
            print(f"Yellow Pages search error on page {page}: {e}")
            break
    
    return all_results[:num_results]


@retry(attempts=3, delay=2)
def search_bbb(business_type: str, location: str, num_results: int = 20) -> list:
    """Search BBB directly."""
    city, state = format_location(location)
    
    search_url = f"https://www.bbb.org/search?find_country=USA&find_loc={quote_plus(f'{city}, {state}')}&find_text={quote_plus(business_type)}&find_type=Category&page=1&touched=1"
    
    time.sleep(random.uniform(1.0, 2.0))
    
    try:
        response = requests.get(search_url, headers=get_random_headers(), timeout=15)
        
        if response.status_code != 200:
            print(f"BBB returned status {response.status_code}")
            return []
        
        soup = BeautifulSoup(response.text, 'html.parser')
        results = []
        
        business_cards = soup.find_all('div', {'data-testid': 'result-card'})
        if not business_cards:
            business_cards = soup.find_all('a', href=lambda x: x and '/profile/' in x)
        
        seen_names = set()
        for card in business_cards[:num_results * 2]:
            try:
                if hasattr(card, 'name') and card.name == 'a':
                    name = card.get_text(strip=True)
                    link = card.get('href', '')
                else:
                    name_elem = card.find('span', class_='bds-h4') or card.find('a')
                    name = name_elem.get_text(strip=True) if name_elem else ''
                    link_elem = card.find('a', href=lambda x: x and '/profile/' in x)
                    link = link_elem.get('href', '') if link_elem else ''
                
                if not name or name in seen_names:
                    continue
                seen_names.add(name)
                
                phone_elem = card.find('a', href=lambda x: x and 'tel:' in str(x))
                phone = phone_elem.get_text(strip=True) if phone_elem else ''
                
                address = ''
                
                source_url = f"https://www.bbb.org{link}" if link.startswith('/') else link
                
                results.append({
                    'name': name,
                    'phone': phone,
                    'email': '',
                    'address': address,
                    'website': '',
                    'source_url': source_url,
                    'source': 'BBB'
                })
                
                if len(results) >= num_results:
                    break
                    
            except Exception as e:
                continue
        
        return results
        
    except Exception as e:
        print(f"BBB search error: {e}")
        return []


def search_free_sources(
    business_type: str,
    location: str,
    enabled_sources: list = None,
    results_per_source: int = 20,
    extract_details: bool = False,
    progress_callback = None
) -> list:
    """Search enabled free sources for businesses."""
    
    all_results = []
    
    sources_to_search = []
    if enabled_sources:
        for source_key in enabled_sources:
            if source_key in FREE_SOURCES:
                sources_to_search.append((source_key, FREE_SOURCES[source_key]))
    else:
        sources_to_search = [(k, v) for k, v in FREE_SOURCES.items() if v.get('enabled', True)]
    
    total_sources = len(sources_to_search)
    
    for idx, (source_key, source) in enumerate(sources_to_search):
        if progress_callback:
            progress_callback(f"Searching {source['name']}... ({idx+1}/{total_sources})")
        
        try:
            if source_key == 'yellowpages':
                results = search_yellowpages(business_type, location, results_per_source)
            elif source_key == 'bbb':
                results = search_bbb(business_type, location, results_per_source)
            else:
                results = []
            
            for result in results:
                result['business_type'] = business_type
                result['location'] = location
                all_results.append(result)
                
        except Exception as e:
            print(f"Error searching {source['name']}: {e}")
        
        time.sleep(random.uniform(2.0, 4.0))
    
    return all_results


def deduplicate_results(results: list) -> list:
    seen = set()
    unique = []
    
    for result in results:
        key = (result.get('name', '').lower().strip(), result.get('phone', '').strip())
        if key[0] and key not in seen:
            seen.add(key)
            unique.append(result)
    
    return unique


def search_and_filter(
    business_types: list,
    locations: list,
    enabled_sources: list = None,
    results_per_source: int = 20,
    target_count: int = 100,
    extract_details: bool = False,
    progress_callback = None,
    filter_callback = None
) -> list:
    """Main search function that searches across all business types and locations."""
    
    all_results = []
    total_searches = len(business_types) * len(locations)
    current_search = 0
    
    for business_type in business_types:
        for location in locations:
            current_search += 1
            
            if progress_callback:
                progress_callback(f"Searching '{business_type}' in {location} ({current_search}/{total_searches})")
            
            results = search_free_sources(
                business_type=business_type,
                location=location,
                enabled_sources=enabled_sources,
                results_per_source=results_per_source,
                extract_details=extract_details,
                progress_callback=progress_callback
            )
            
            if filter_callback:
                results = [r for r in results if filter_callback(r)]
            
            all_results.extend(results)
            
            if len(all_results) >= target_count:
                break
        
        if len(all_results) >= target_count:
            break
    
    unique_results = deduplicate_results(all_results)
    
    return unique_results[:target_count]


def get_source_options():
    """Get list of available source keys."""
    return list(FREE_SOURCES.keys())


def search_all_free_sources(
    categories: list,
    locations: list,
    selected_sources: list = None,
    target_count: int = 100,
    results_per_source: int = 20,
    extract_details: bool = False,
    progress_callback = None,
    status_callback = None
) -> list:
    """Search all enabled free sources for businesses.
    
    This is the main entry point called by app.py.
    """
    all_results = []
    total_combos = len(categories) * len(locations)
    current_combo = 0
    
    for category in categories:
        for location in locations:
            current_combo += 1
            
            if status_callback:
                status_callback(f"Searching '{category}' in {location} ({current_combo}/{total_combos})")
            
            results = search_free_sources(
                business_type=category,
                location=location,
                enabled_sources=selected_sources,
                results_per_source=results_per_source,
                extract_details=extract_details,
                progress_callback=progress_callback
            )
            
            all_results.extend(results)
            
            if progress_callback:
                progress_callback(f"Found {len(all_results)} businesses so far (target: {target_count})")
            
            if len(all_results) >= target_count:
                break
        
        if len(all_results) >= target_count:
            break
    
    unique_results = deduplicate_results(all_results)
    
    return unique_results[:target_count]
