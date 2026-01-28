import re
import time
import random
import requests
from bs4 import BeautifulSoup
from urllib.parse import quote_plus, unquote
from utils import retry

rate_limit_backoff = {'multiplier': 1.0, 'last_429': 0}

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
    "facebook": {
        "name": "Facebook",
        "site": "facebook.com",
        "enabled": True
    },
    "instagram": {
        "name": "Instagram", 
        "site": "instagram.com",
        "enabled": True
    },
    "linkedin": {
        "name": "LinkedIn",
        "site": "linkedin.com/company",
        "enabled": True
    },
    "yelp": {
        "name": "Yelp",
        "site": "yelp.com",
        "enabled": True
    },
    "yellowpages": {
        "name": "Yellow Pages",
        "site": "yellowpages.com",
        "enabled": True
    },
    "bbb": {
        "name": "BBB",
        "site": "bbb.org",
        "enabled": True
    },
    "angi": {
        "name": "Angi",
        "site": "angi.com",
        "enabled": True
    },
    "thumbtack": {
        "name": "Thumbtack",
        "site": "thumbtack.com",
        "enabled": True
    },
    "houzz": {
        "name": "Houzz",
        "site": "houzz.com",
        "enabled": True
    },
    "homeadvisor": {
        "name": "HomeAdvisor",
        "site": "homeadvisor.com",
        "enabled": True
    },
    "tripadvisor": {
        "name": "TripAdvisor",
        "site": "tripadvisor.com",
        "enabled": True
    },
    "opentable": {
        "name": "OpenTable",
        "site": "opentable.com",
        "enabled": True
    },
    "manta": {
        "name": "Manta",
        "site": "manta.com",
        "enabled": True
    },
    "mapquest": {
        "name": "MapQuest",
        "site": "mapquest.com",
        "enabled": True
    },
    "healthgrades": {
        "name": "Healthgrades",
        "site": "healthgrades.com",
        "enabled": True
    },
    "avvo": {
        "name": "Avvo",
        "site": "avvo.com",
        "enabled": True
    },
    "clutch": {
        "name": "Clutch",
        "site": "clutch.co",
        "enabled": True
    },
    "crunchbase": {
        "name": "Crunchbase",
        "site": "crunchbase.com",
        "enabled": True
    },
    "twitter": {
        "name": "Twitter/X",
        "site": "twitter.com",
        "enabled": True
    },
    "pinterest": {
        "name": "Pinterest",
        "site": "pinterest.com",
        "enabled": True
    },
    "bark": {
        "name": "Bark",
        "site": "bark.com",
        "enabled": True
    },
    "nextdoor": {
        "name": "Nextdoor",
        "site": "nextdoor.com",
        "enabled": True
    },
    "craigslist": {
        "name": "Craigslist",
        "site": "craigslist.org",
        "enabled": True
    },
    "web_search": {
        "name": "Web Search (find websites)",
        "site": "",
        "enabled": True,
        "is_general_search": True
    }
}

PHONE_PATTERN = re.compile(r'\+?1?[-.\s]?\(?[0-9]{3}\)?[-.\s]?[0-9]{3}[-.\s]?[0-9]{4}')
EMAIL_PATTERN = re.compile(r'[a-zA-Z0-9._%+-]+@[a-zA-Z0-9.-]+\.[a-zA-Z]{2,}')


def get_enabled_sources():
    return {k: v for k, v in FREE_SOURCES.items() if v.get("enabled", True)}


@retry(attempts=3, delay=5)
def search_google_site(query: str, site: str, num_results: int = 10) -> list:
    global rate_limit_backoff
    full_query = f'{query} site:{site}'
    search_url = f"https://www.google.com/search?q={quote_plus(full_query)}&num={num_results}"
    
    base_delay = random.uniform(4.0, 8.0) * rate_limit_backoff['multiplier']
    time.sleep(base_delay)
    
    try:
        response = requests.get(search_url, headers=get_random_headers(), timeout=15)
        
        if response.status_code == 429:
            rate_limit_backoff['multiplier'] = min(rate_limit_backoff['multiplier'] * 1.5, 5.0)
            wait_time = random.uniform(30, 60) * rate_limit_backoff['multiplier']
            print(f"Rate limited on {site}, waiting {int(wait_time)} seconds (backoff: {rate_limit_backoff['multiplier']:.1f}x)...")
            time.sleep(wait_time)
            return []
        
        response.raise_for_status()
        
        soup = BeautifulSoup(response.text, 'html.parser')
        
        results = []
        seen_urls = set()
        
        for link in soup.find_all('a', href=True):
            href = link.get('href', '')
            
            if '/url?q=' in href:
                actual_url = href.split('/url?q=')[1].split('&')[0]
                actual_url = unquote(actual_url)
            else:
                actual_url = href
            
            if site.split('/')[0] in actual_url.lower():
                clean_url = actual_url.split('&')[0].rstrip('/')
                
                skip_patterns = ['/sharer', '/share', '/login', '/help', 
                                '/policies', '/settings', '/search', '/explore',
                                '/hashtag', '/i/', '/status/']
                if any(skip in clean_url.lower() for skip in skip_patterns):
                    continue
                
                if clean_url not in seen_urls and len(clean_url) > 20:
                    seen_urls.add(clean_url)
                    results.append(clean_url)
        
        if results:
            rate_limit_backoff['multiplier'] = max(1.0, rate_limit_backoff['multiplier'] * 0.9)
        
        return results[:num_results]
        
    except Exception as e:
        print(f"Google site search error for '{query}' on {site}: {e}")
        return []


@retry(attempts=3, delay=5)
def search_google_general(query: str, num_results: int = 10) -> list:
    """Search Google without site restriction to find business websites."""
    global rate_limit_backoff
    search_url = f"https://www.google.com/search?q={quote_plus(query)}&num={num_results}"
    
    base_delay = random.uniform(4.0, 8.0) * rate_limit_backoff['multiplier']
    time.sleep(base_delay)
    
    try:
        response = requests.get(search_url, headers=get_random_headers(), timeout=15)
        
        if response.status_code == 429:
            rate_limit_backoff['multiplier'] = min(rate_limit_backoff['multiplier'] * 1.5, 5.0)
            wait_time = random.uniform(30, 60) * rate_limit_backoff['multiplier']
            print(f"Rate limited on general search, waiting {int(wait_time)} seconds (backoff: {rate_limit_backoff['multiplier']:.1f}x)...")
            time.sleep(wait_time)
            return []
        
        response.raise_for_status()
        
        soup = BeautifulSoup(response.text, 'html.parser')
        
        results = []
        seen_domains = set()
        
        skip_domains = [
            'google.com', 'youtube.com', 'facebook.com', 'instagram.com', 
            'twitter.com', 'linkedin.com', 'yelp.com', 'yellowpages.com',
            'bbb.org', 'mapquest.com', 'tripadvisor.com', 'pinterest.com',
            'wikipedia.org', 'reddit.com', 'amazon.com', 'ebay.com',
            'craigslist.org', 'indeed.com', 'glassdoor.com', 'angi.com',
            'thumbtack.com', 'houzz.com', 'homeadvisor.com', 'nextdoor.com',
            'manta.com', 'clutch.co', 'crunchbase.com', 'bark.com'
        ]
        
        for link in soup.find_all('a', href=True):
            href = link.get('href', '')
            
            if '/url?q=' in href:
                actual_url = href.split('/url?q=')[1].split('&')[0]
                actual_url = unquote(actual_url)
            else:
                continue
            
            if not actual_url.startswith('http'):
                continue
            
            try:
                from urllib.parse import urlparse
                parsed = urlparse(actual_url)
                domain = parsed.netloc.lower().replace('www.', '')
            except:
                continue
            
            if any(skip in domain for skip in skip_domains):
                continue
            
            if domain in seen_domains:
                continue
            
            clean_url = actual_url.split('&')[0].rstrip('/')
            if len(clean_url) > 15:
                seen_domains.add(domain)
                results.append({
                    'url': clean_url,
                    'domain': domain
                })
        
        if results:
            rate_limit_backoff['multiplier'] = max(1.0, rate_limit_backoff['multiplier'] * 0.9)
        
        return results[:num_results]
        
    except Exception as e:
        print(f"Google general search error for '{query}': {e}")
        return []


def extract_name_from_url(url: str, source: str) -> str:
    try:
        path = url.rstrip('/').split('/')[-1]
        path = path.split('?')[0]
        name = path.replace('-', ' ').replace('_', ' ').replace('.', ' ')
        name = ' '.join(word.capitalize() for word in name.split() if len(word) > 1)
        return name if name else f"Business on {source}"
    except:
        return f"Business on {source}"


def extract_details_from_page(url: str, source_key: str) -> dict:
    details = {
        'name': extract_name_from_url(url, FREE_SOURCES.get(source_key, {}).get('name', source_key)),
        'phone': '',
        'email': '',
        'address': '',
        'website': '',
        'source_url': url,
        'source': FREE_SOURCES.get(source_key, {}).get('name', source_key)
    }
    
    try:
        response = requests.get(url, headers=get_random_headers(), timeout=10)
        if response.status_code != 200:
            return details
            
        text = response.text
        soup = BeautifulSoup(text, 'html.parser')
        
        title = soup.find('title')
        if title and title.string:
            title_text = title.string.strip()
            separators = [' | ', ' - ', ' :: ', ' — ']
            for sep in separators:
                if sep in title_text:
                    title_text = title_text.split(sep)[0].strip()
                    break
            if len(title_text) > 3 and len(title_text) < 100:
                details['name'] = title_text
        
        phones = PHONE_PATTERN.findall(text)
        if phones:
            phone = phones[0].strip()
            digits = re.sub(r'\D', '', phone)
            if 10 <= len(digits) <= 11:
                details['phone'] = phone
        
        emails = EMAIL_PATTERN.findall(text)
        invalid_domains = ['example.com', 'email.com', 'domain.com', 'test.com', 
                          'sentry.io', 'facebook.com', 'fb.com', 'instagram.com',
                          'twitter.com', 'linkedin.com', 'google.com', 'yelp.com']
        valid_emails = [e for e in emails 
                       if not any(d in e.lower() for d in invalid_domains)
                       and not e.startswith('_')
                       and len(e) < 50]
        if valid_emails:
            details['email'] = valid_emails[0]
        
        website_patterns = [
            r'(?:website|web|site|url|homepage)[:\s]*(?:<[^>]+>)?\s*(https?://[^\s<>"\']+)',
            r'href=["\']?(https?://(?!(?:facebook|instagram|twitter|linkedin|yelp|yellowpages|tripadvisor)[^"\'<>\s]+)[^"\'<>\s]+)',
        ]
        for pattern in website_patterns:
            matches = re.findall(pattern, text, re.IGNORECASE)
            for match in matches:
                if any(s in match.lower() for s in ['facebook.com', 'instagram.com', 'twitter.com', 
                                                     'linkedin.com', 'yelp.com', 'yellowpages.com',
                                                     'tripadvisor.com', 'google.com', 'bbb.org']):
                    continue
                if 'http' in match and len(match) < 100:
                    details['website'] = match.strip('"\'')
                    break
            if details['website']:
                break
        
        address_patterns = [
            r'(\d+\s+[A-Za-z\s]+(?:Street|St|Avenue|Ave|Road|Rd|Boulevard|Blvd|Drive|Dr|Lane|Ln|Way|Court|Ct)[,.\s]+[A-Za-z\s]+,\s*[A-Z]{2}\s*\d{5})',
        ]
        for pattern in address_patterns:
            matches = re.findall(pattern, text)
            if matches:
                details['address'] = matches[0].strip()
                break
                
    except Exception as e:
        print(f"Error extracting details from {url}: {e}")
    
    return details


def search_free_sources(business_type: str, location: str, 
                        selected_sources: list = None,
                        results_per_source: int = 10,
                        extract_details: bool = True,
                        progress_callback=None) -> list:
    all_results = []
    sources_to_search = selected_sources or list(get_enabled_sources().keys())
    
    total_sources = len(sources_to_search)
    
    for idx, source_key in enumerate(sources_to_search):
        source = FREE_SOURCES.get(source_key)
        if not source:
            continue
            
        if progress_callback:
            progress_callback(f"Searching {source['name']}... ({idx+1}/{total_sources})")
        
        query = f'"{business_type}" "{location}"'
        
        if source.get('is_general_search'):
            web_results = search_google_general(query, results_per_source)
            for i, web_result in enumerate(web_results):
                url = web_result['url']
                domain = web_result['domain']
                
                if i > 0:
                    time.sleep(random.uniform(0.5, 1.5))
                
                if extract_details:
                    details = extract_details_from_page(url, source_key)
                    if not details.get('website'):
                        details['website'] = url
                else:
                    details = {
                        'name': domain.split('.')[0].title(),
                        'phone': '',
                        'email': '',
                        'address': '',
                        'website': url,
                        'source_url': url,
                        'source': source['name']
                    }
                
                details['business_type'] = business_type
                details['location'] = location
                all_results.append(details)
        else:
            urls = search_google_site(query, source['site'], results_per_source)
            
            for i, url in enumerate(urls):
                if i > 0:
                    time.sleep(random.uniform(0.5, 1.5))
                
                if extract_details:
                    details = extract_details_from_page(url, source_key)
                else:
                    details = {
                        'name': extract_name_from_url(url, source['name']),
                        'phone': '',
                        'email': '',
                        'address': '',
                        'website': '',
                        'source_url': url,
                        'source': source['name']
                    }
                
                details['business_type'] = business_type
                details['location'] = location
                all_results.append(details)
        
        source_delay = random.uniform(5.0, 10.0) * rate_limit_backoff['multiplier']
        time.sleep(source_delay)
    
    return all_results


def deduplicate_results(results: list) -> list:
    seen = set()
    unique = []
    
    for r in results:
        phone = r.get('phone', '').strip()
        email = r.get('email', '').strip().lower()
        name = r.get('name', '').strip().lower()
        
        if phone:
            phone_digits = re.sub(r'\D', '', phone)
            key = f"phone:{phone_digits}"
        elif email:
            key = f"email:{email}"
        elif name:
            key = f"name:{name[:30]}"
        else:
            key = f"url:{r.get('source_url', '')}"
        
        if key not in seen:
            seen.add(key)
            unique.append(r)
    
    return unique


def search_all_free_sources(categories: list, locations: list,
                            selected_sources: list = None,
                            target_count: int = 100,
                            results_per_source: int = 10,
                            extract_details: bool = True,
                            progress_callback=None,
                            status_callback=None) -> list:
    all_results = []
    sources_to_search = selected_sources or list(get_enabled_sources().keys())
    
    total_combos = len(categories) * len(locations)
    combo_idx = 0
    
    for category in categories:
        for location in locations:
            combo_idx += 1
            
            if len(all_results) >= target_count:
                break
                
            if status_callback:
                status_callback(f"Searching: {category} in {location} ({combo_idx}/{total_combos})")
            
            results = search_free_sources(
                business_type=category,
                location=location,
                selected_sources=sources_to_search,
                results_per_source=results_per_source,
                extract_details=extract_details,
                progress_callback=progress_callback
            )
            
            all_results.extend(results)
            all_results = deduplicate_results(all_results)
            
            if progress_callback:
                progress_callback(f"Found {len(all_results)} unique leads so far...")
        
        if len(all_results) >= target_count:
            break
    
    return all_results[:target_count]


def get_source_options():
    return [(v['name'], k) for k, v in FREE_SOURCES.items()]
