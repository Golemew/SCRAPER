import re
import json
import time
import random
import threading
import requests
from concurrent.futures import ThreadPoolExecutor, as_completed
from bs4 import BeautifulSoup
from urllib.parse import quote_plus, unquote, urlparse
from utils import retry
from proxy_manager import get_proxy, set_proxies, has_proxies, get_proxy_count, proxy_manager, get_random_proxy

USER_AGENTS = [
    'Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/120.0.0.0 Safari/537.36',
    'Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/120.0.0.0 Safari/537.36',
    'Mozilla/5.0 (Windows NT 10.0; Win64; x64; rv:121.0) Gecko/20100101 Firefox/121.0',
    'Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) AppleWebKit/605.1.15 (KHTML, like Gecko) Version/17.2 Safari/605.1.15',
    'Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/119.0.0.0 Safari/537.36',
    'Mozilla/5.0 (X11; Linux x86_64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/120.0.0.0 Safari/537.36',
]

FREE_SOURCES = {
    "yellowpages": {"name": "Yellow Pages", "enabled": True, "search_type": "direct"},
    "bbb": {"name": "BBB", "enabled": True, "search_type": "direct"},
    "yelp": {"name": "Yelp", "enabled": True, "search_type": "google_site"},
    "manta": {"name": "Manta", "enabled": True, "search_type": "google_site"},
    "mapquest": {"name": "MapQuest", "enabled": True, "search_type": "google_site"},
    "facebook": {"name": "Facebook", "enabled": True, "search_type": "google_site"},
    "linkedin": {"name": "LinkedIn", "enabled": True, "search_type": "google_site"},
    "instagram": {"name": "Instagram", "enabled": True, "search_type": "google_site"},
    "twitter": {"name": "Twitter/X", "enabled": True, "search_type": "google_site"},
    "pinterest": {"name": "Pinterest", "enabled": True, "search_type": "google_site"},
    "angi": {"name": "Angi", "enabled": True, "search_type": "google_site"},
    "thumbtack": {"name": "Thumbtack", "enabled": True, "search_type": "google_site"},
    "houzz": {"name": "Houzz", "enabled": True, "search_type": "google_site"},
    "homeadvisor": {"name": "HomeAdvisor", "enabled": True, "search_type": "google_site"},
    "bark": {"name": "Bark", "enabled": True, "search_type": "google_site"},
    "tripadvisor": {"name": "TripAdvisor", "enabled": True, "search_type": "google_site"},
    "opentable": {"name": "OpenTable", "enabled": True, "search_type": "google_site"},
    "healthgrades": {"name": "Healthgrades", "enabled": True, "search_type": "google_site"},
    "avvo": {"name": "Avvo", "enabled": True, "search_type": "google_site"},
    "clutch": {"name": "Clutch", "enabled": True, "search_type": "google_site"},
    "crunchbase": {"name": "Crunchbase", "enabled": True, "search_type": "google_site"},
    "nextdoor": {"name": "Nextdoor", "enabled": True, "search_type": "google_site"},
    "craigslist": {"name": "Craigslist", "enabled": True, "search_type": "google_site"},
    "websearch": {"name": "Web Search", "enabled": True, "search_type": "google_web"},
}

SITE_DOMAINS = {
    "yelp": "yelp.com",
    "manta": "manta.com",
    "mapquest": "mapquest.com",
    "facebook": "facebook.com",
    "linkedin": "linkedin.com",
    "instagram": "instagram.com",
    "twitter": "twitter.com",
    "pinterest": "pinterest.com",
    "angi": "angi.com",
    "thumbtack": "thumbtack.com",
    "houzz": "houzz.com",
    "homeadvisor": "homeadvisor.com",
    "bark": "bark.com",
    "tripadvisor": "tripadvisor.com",
    "opentable": "opentable.com",
    "healthgrades": "healthgrades.com",
    "avvo": "avvo.com",
    "clutch": "clutch.co",
    "crunchbase": "crunchbase.com",
    "nextdoor": "nextdoor.com",
    "craigslist": "craigslist.org",
}

PHONE_SOURCES_WORTH_VISITING = {
    "yelp", "manta", "bbb", "yellowpages", "angi", "thumbtack",
    "houzz", "homeadvisor", "bark", "tripadvisor", "healthgrades",
    "avvo", "mapquest", "opentable", "clutch"
}

SOCIAL_SOURCES = {"facebook", "linkedin", "instagram", "twitter", "pinterest", "nextdoor"}

PHONE_PATTERN = re.compile(r'\(?\d{3}\)?[\s.\-]?\d{3}[\s.\-]?\d{4}')
EMAIL_PATTERN = re.compile(r'[a-zA-Z0-9._%+-]+@[a-zA-Z0-9.-]+\.[a-zA-Z]{2,}')

FAKE_DOMAINS = ['localsearch.com', 'local.com', 'yext.com', 'yellowpages.com', 'superpages.com']


class SourceStats:
    def __init__(self):
        self.stats = {}
        self.disabled_sources = set()
        self.failure_threshold = 15
        self.zero_results_threshold = 10
        self._lock = threading.Lock()

    def init_source(self, source_key: str, source_name: str):
        with self._lock:
            if source_key not in self.stats:
                self.stats[source_key] = {
                    'name': source_name,
                    'found': 0,
                    'with_phone': 0,
                    'pages_visited': 0,
                    'phones_extracted': 0,
                    'errors': 0,
                    'captcha': 0,
                    'timeout': 0,
                    'blocked': 0,
                    'zero_results': 0,
                    'searches': 0,
                    'status': 'active'
                }

    def record_success(self, source_key: str, count: int, with_phone: int = 0):
        with self._lock:
            if source_key in self.stats:
                self.stats[source_key]['found'] += count
                self.stats[source_key]['with_phone'] += with_phone
                self.stats[source_key]['searches'] += 1
                if count > 0:
                    self.stats[source_key]['zero_results'] = 0
                else:
                    self.stats[source_key]['zero_results'] += 1
                    self._check_disable(source_key)

    def record_page_visit(self, source_key: str, phone_found: bool):
        with self._lock:
            if source_key in self.stats:
                self.stats[source_key]['pages_visited'] += 1
                if phone_found:
                    self.stats[source_key]['phones_extracted'] += 1

    def record_error(self, source_key: str, error_type: str = 'error'):
        with self._lock:
            if source_key in self.stats:
                self.stats[source_key]['searches'] += 1
                if error_type == 'captcha':
                    self.stats[source_key]['captcha'] += 1
                elif error_type == 'timeout':
                    self.stats[source_key]['timeout'] += 1
                elif error_type == 'blocked':
                    self.stats[source_key]['blocked'] += 1
                else:
                    self.stats[source_key]['errors'] += 1
                self._check_disable(source_key)

    def _check_disable(self, source_key: str):
        s = self.stats.get(source_key, {})
        hard_fails = s.get('errors', 0) + s.get('captcha', 0) + s.get('blocked', 0)
        timeouts = s.get('timeout', 0)
        weighted_score = hard_fails + (timeouts * 0.5)
        if weighted_score >= self.failure_threshold:
            self.disable_source(source_key, 'too many failures')
        elif s.get('zero_results', 0) >= self.zero_results_threshold:
            self.disable_source(source_key, 'no results')

    def disable_source(self, source_key: str, reason: str = ''):
        self.disabled_sources.add(source_key)
        if source_key in self.stats:
            self.stats[source_key]['status'] = f'disabled ({reason})'

    def is_disabled(self, source_key: str) -> bool:
        return source_key in self.disabled_sources

    def get_stats(self) -> dict:
        with self._lock:
            return {k: v.copy() for k, v in self.stats.items()}

    def get_summary(self) -> str:
        with self._lock:
            lines = []
            for key, s in self.stats.items():
                status_icon = "🟢" if s['status'] == 'active' else "🔴"
                phone_info = f" ({s['with_phone']}+{s['phones_extracted']} w/phone)" if (s['with_phone'] + s['phones_extracted']) > 0 else ""
                line = f"{status_icon} {s['name']}: {s['found']} found{phone_info}"
                issues = []
                if s['errors'] > 0:
                    issues.append(f"{s['errors']} errors")
                if s['captcha'] > 0:
                    issues.append(f"{s['captcha']} captcha")
                if s['timeout'] > 0:
                    issues.append(f"{s['timeout']} timeout")
                if s['blocked'] > 0:
                    issues.append(f"{s['blocked']} blocked")
                if issues:
                    line += f" | {', '.join(issues)}"
                if s['status'] != 'active':
                    line += f" | {s['status']}"
                lines.append(line)
            return "\n".join(lines)


source_stats = SourceStats()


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


def make_request(url: str, timeout: int = 15, proxy: dict = None) -> requests.Response:
    if proxy is None:
        proxy = get_proxy() if has_proxies() else None
    try:
        response = requests.get(
            url,
            headers=get_random_headers(),
            timeout=timeout,
            proxies=proxy,
            allow_redirects=True
        )
        return response
    except Exception as e:
        if proxy:
            proxy_alt = get_proxy()
            if proxy_alt and proxy_alt != proxy:
                return requests.get(
                    url,
                    headers=get_random_headers(),
                    timeout=timeout,
                    proxies=proxy_alt,
                    allow_redirects=True
                )
        raise e


def get_enabled_sources():
    return {k: v for k, v in FREE_SOURCES.items() if v.get("enabled", True)}


def format_location(location: str) -> tuple:
    parts = location.replace(',', ' ').split()
    if len(parts) >= 2:
        state = parts[-1].upper()
        city = ' '.join(parts[:-1])
        return city, state
    return location, ''


def is_fake_website(website: str) -> bool:
    if not website:
        return False
    return any(fake in website.lower() for fake in FAKE_DOMAINS)


def extract_business_name_from_title(title: str, source_name: str) -> str:
    separators = [' - ', ' | ', ' :: ', ' — ', ' – ']
    for sep in separators:
        if sep in title:
            parts = title.split(sep)
            for part in parts:
                clean = part.strip()
                if clean and source_name.lower() not in clean.lower():
                    if len(clean) > 3 and len(clean) < 100:
                        return clean

    clean = title.strip()
    for src in ['Yelp', 'Facebook', 'LinkedIn', 'Instagram', 'Twitter', 'Pinterest', 'TripAdvisor']:
        clean = clean.replace(f' - {src}', '').replace(f' | {src}', '').replace(f' on {src}', '')

    return clean if len(clean) > 3 and len(clean) < 100 else ''


def extract_phone_from_page(url: str, proxy: dict = None) -> dict:
    extracted = {'phone': '', 'email': '', 'address': '', 'website': ''}
    try:
        response = make_request(url, timeout=12, proxy=proxy)
        if response.status_code != 200:
            return extracted

        text = response.text
        soup = BeautifulSoup(text, 'html.parser')

        for script in soup.find_all('script', type='application/ld+json'):
            try:
                data = json.loads(script.string or '{}')
                if isinstance(data, list):
                    for item in data:
                        if isinstance(item, dict):
                            phone = item.get('telephone', '') or item.get('phone', '')
                            if phone:
                                extracted['phone'] = phone
                            email_val = item.get('email', '')
                            if email_val and '@' in email_val:
                                extracted['email'] = email_val.replace('mailto:', '')
                            addr = item.get('address', {})
                            if isinstance(addr, dict):
                                parts = [addr.get('streetAddress', ''), addr.get('addressLocality', ''), addr.get('addressRegion', '')]
                                extracted['address'] = ', '.join(p for p in parts if p)
                            website_val = item.get('url', '') or item.get('website', '')
                            if website_val and 'facebook.com' not in website_val and 'yelp.com' not in website_val:
                                extracted['website'] = website_val
                            if extracted['phone']:
                                return extracted
                elif isinstance(data, dict):
                    phone = data.get('telephone', '') or data.get('phone', '')
                    if phone:
                        extracted['phone'] = phone
                    email_val = data.get('email', '')
                    if email_val and '@' in email_val:
                        extracted['email'] = email_val.replace('mailto:', '')
                    addr = data.get('address', {})
                    if isinstance(addr, dict):
                        parts = [addr.get('streetAddress', ''), addr.get('addressLocality', ''), addr.get('addressRegion', '')]
                        extracted['address'] = ', '.join(p for p in parts if p)
                    website_val = data.get('url', '') or data.get('website', '')
                    if website_val and 'facebook.com' not in website_val and 'yelp.com' not in website_val:
                        extracted['website'] = website_val
                    if extracted['phone']:
                        return extracted
            except (json.JSONDecodeError, TypeError):
                continue

        phone_link = soup.find('a', href=lambda x: x and x.startswith('tel:'))
        if phone_link:
            phone_text = phone_link.get('href', '').replace('tel:', '').replace('+1', '').strip()
            if len(phone_text) >= 10:
                extracted['phone'] = phone_text
                return extracted

        main_content = soup.find('main') or soup.find('article') or soup.find('div', {'role': 'main'})
        if main_content:
            body_text = main_content.get_text(' ', strip=True)
        else:
            for tag in soup.find_all(['header', 'footer', 'nav', 'script', 'style']):
                tag.decompose()
            body_text = soup.get_text(' ', strip=True)

        phones = PHONE_PATTERN.findall(body_text[:3000])
        if phones:
            for p in phones:
                digits = re.sub(r'\D', '', p)
                if len(digits) >= 10 and len(digits) <= 11:
                    extracted['phone'] = p
                    break

        if not extracted['email']:
            emails = EMAIL_PATTERN.findall(body_text[:5000])
            invalid = ['example.com', 'email.com', 'domain.com', 'test.com', 'sentry.io', 'wixpress.com']
            for em in emails:
                if not any(inv in em.lower() for inv in invalid):
                    extracted['email'] = em
                    break

    except Exception:
        pass

    return extracted


def phone_lookup_via_search(name: str, location: str, proxy: dict = None) -> str:
    query = f'"{name}" "{location}" phone number'
    search_url = f"https://html.duckduckgo.com/html/?q={quote_plus(query)}"

    try:
        response = make_request(search_url, timeout=12, proxy=proxy)
        if response.status_code not in [200, 202]:
            return ''

        soup = BeautifulSoup(response.text, 'html.parser')
        for r in soup.find_all('div', class_='result'):
            snippet_elem = r.find('a', class_='result__snippet')
            snippet = snippet_elem.get_text(strip=True) if snippet_elem else ''
            phones = PHONE_PATTERN.findall(snippet)
            if phones:
                digits = re.sub(r'\D', '', phones[0])
                if len(digits) >= 10:
                    return phones[0]
    except Exception:
        pass

    return ''


@retry(attempts=3, delay=2)
def search_yellowpages(business_type: str, location: str, num_results: int = 100) -> list:
    city, state = format_location(location)
    all_results = []
    page = 1
    max_pages = 5

    while len(all_results) < num_results and page <= max_pages:
        search_url = f"https://www.yellowpages.com/search?search_terms={quote_plus(business_type)}&geo_location_terms={quote_plus(f'{city}, {state}')}&page={page}"
        time.sleep(random.uniform(0.5, 1.5))

        try:
            response = make_request(search_url)
            if response.status_code != 200:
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
                    if is_fake_website(website):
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
                except Exception:
                    continue

            page += 1
        except Exception as e:
            print(f"Yellow Pages error page {page}: {e}")
            break

    return all_results[:num_results]


@retry(attempts=3, delay=2)
def search_bbb(business_type: str, location: str, num_results: int = 20) -> list:
    city, state = format_location(location)
    search_url = f"https://www.bbb.org/search?find_country=USA&find_loc={quote_plus(f'{city}, {state}')}&find_text={quote_plus(business_type)}&find_type=Category&page=1&touched=1"
    time.sleep(random.uniform(0.5, 1.5))

    try:
        response = make_request(search_url)
        if response.status_code != 200:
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
                source_url = f"https://www.bbb.org{link}" if link.startswith('/') else link

                results.append({
                    'name': name, 'phone': phone, 'email': '', 'address': '',
                    'website': '', 'source_url': source_url, 'source': 'BBB'
                })

                if len(results) >= num_results:
                    break
            except Exception:
                continue

        return results
    except Exception as e:
        print(f"BBB search error: {e}")
        return []


@retry(attempts=2, delay=1)
def search_duckduckgo_site(business_type: str, location: str, site_domain: str, source_name: str, num_results: int = 20) -> list:
    city, state = format_location(location)
    query = f'site:{site_domain} {business_type} {city} {state}'
    search_url = f"https://html.duckduckgo.com/html/?q={quote_plus(query)}"
    time.sleep(random.uniform(0.5, 1.5))

    try:
        response = make_request(search_url, timeout=20)
        if response.status_code not in [200, 202]:
            return []

        soup = BeautifulSoup(response.text, 'html.parser')
        results = []
        seen_names = set()

        for r in soup.find_all('div', class_='result'):
            try:
                title_elem = r.find('a', class_='result__a')
                if not title_elem:
                    continue

                title = title_elem.get_text(strip=True)
                raw_link = title_elem.get('href', '')
                link = ''
                if 'uddg=' in raw_link:
                    link = unquote(raw_link.split('uddg=')[1].split('&')[0])
                elif raw_link.startswith('http'):
                    link = raw_link

                if not link or site_domain not in link:
                    continue

                name = extract_business_name_from_title(title, source_name)
                if not name or name in seen_names:
                    continue
                seen_names.add(name)

                snippet_elem = r.find('a', class_='result__snippet')
                snippet = snippet_elem.get_text(strip=True) if snippet_elem else ''

                phone = ''
                phones = PHONE_PATTERN.findall(snippet)
                if phones:
                    phone = phones[0]

                results.append({
                    'name': name,
                    'phone': phone,
                    'email': '',
                    'address': '',
                    'website': link if source_name in ['Facebook', 'LinkedIn', 'Instagram', 'Twitter/X'] else '',
                    'source_url': link,
                    'source': source_name
                })

                if len(results) >= num_results:
                    break
            except Exception:
                continue

        return results
    except Exception as e:
        print(f"DuckDuckGo site search error for {source_name}: {e}")
        return []


@retry(attempts=2, delay=1)
def search_duckduckgo_web(business_type: str, location: str, num_results: int = 20) -> list:
    city, state = format_location(location)
    query = f'{business_type} {city} {state} contact'
    search_url = f"https://html.duckduckgo.com/html/?q={quote_plus(query)}"
    time.sleep(random.uniform(0.5, 1.5))

    try:
        response = make_request(search_url, timeout=20)
        if response.status_code not in [200, 202]:
            return []

        soup = BeautifulSoup(response.text, 'html.parser')
        results = []
        seen_domains = set()
        skip_domains = list(SITE_DOMAINS.values()) + FAKE_DOMAINS + ['google.com', 'bing.com', 'yahoo.com', 'duckduckgo.com']

        for r in soup.find_all('div', class_='result'):
            try:
                title_elem = r.find('a', class_='result__a')
                if not title_elem:
                    continue

                title = title_elem.get_text(strip=True)
                raw_link = title_elem.get('href', '')
                link = ''
                if 'uddg=' in raw_link:
                    link = unquote(raw_link.split('uddg=')[1].split('&')[0])
                elif raw_link.startswith('http'):
                    link = raw_link

                if not link or not link.startswith('http'):
                    continue
                if any(skip in link.lower() for skip in skip_domains):
                    continue

                domain = urlparse(link).netloc
                if domain in seen_domains:
                    continue
                seen_domains.add(domain)

                snippet_elem = r.find('a', class_='result__snippet')
                snippet = snippet_elem.get_text(strip=True) if snippet_elem else ''

                phone = ''
                phones = PHONE_PATTERN.findall(snippet)
                if phones:
                    phone = phones[0]

                name = title.split(' - ')[0].split(' | ')[0].strip()

                results.append({
                    'name': name, 'phone': phone, 'email': '', 'address': '',
                    'website': link, 'source_url': link, 'source': 'Web Search'
                })

                if len(results) >= num_results:
                    break
            except Exception:
                continue

        return results
    except Exception as e:
        print(f"DuckDuckGo web search error: {e}")
        return []


def create_google_maps_search_url(business_name: str, location: str) -> str:
    if not business_name:
        return ''
    query = f"{business_name}"
    if location:
        query = f"{business_name} {location}"
    return f"https://www.google.com/maps/search/{quote_plus(query)}"


def lookup_google_maps_url(business_name: str, location: str, try_search: bool = False) -> str:
    if not business_name:
        return ''
    if not try_search:
        return create_google_maps_search_url(business_name, location)

    query = f'{business_name} {location} google maps'
    search_url = f"https://html.duckduckgo.com/html/?q={quote_plus(query)}"
    time.sleep(random.uniform(0.3, 0.8))

    try:
        response = make_request(search_url, timeout=15)
        if response.status_code not in [200, 202]:
            return create_google_maps_search_url(business_name, location)

        soup = BeautifulSoup(response.text, 'html.parser')
        for link in soup.find_all('a'):
            try:
                href = link.get('href', '')
                if 'uddg=' in href:
                    import urllib.parse
                    parsed = urllib.parse.parse_qs(urllib.parse.urlparse(href).query)
                    if 'uddg' in parsed:
                        href = unquote(parsed['uddg'][0])
                if 'google.com/maps' in href or 'maps.google.com' in href:
                    if '/place/' in href or 'cid=' in href:
                        return href
            except Exception:
                continue

        return create_google_maps_search_url(business_name, location)
    except Exception:
        return create_google_maps_search_url(business_name, location)


def enrich_with_google_maps(results: list, progress_callback=None) -> list:
    total = len(results)
    enriched = 0

    for idx, result in enumerate(results):
        if progress_callback and idx % 5 == 0:
            progress_callback(f"Looking up Google Maps ({idx+1}/{total})...")
        if result.get('google_maps_url'):
            continue
        name = result.get('name', '')
        location = result.get('location', '') or result.get('address', '')
        if name:
            maps_url = lookup_google_maps_url(name, location)
            if maps_url:
                result['google_maps_url'] = maps_url
                enriched += 1

    if progress_callback:
        progress_callback(f"Found Google Maps URLs for {enriched}/{total} businesses")
    return results


def search_source(source_key: str, business_type: str, location: str, num_results: int = 20) -> list:
    source = FREE_SOURCES.get(source_key)
    if not source:
        return []

    source_name = source['name']
    search_type = source.get('search_type', 'direct')

    if search_type == 'direct':
        if source_key == 'yellowpages':
            return search_yellowpages(business_type, location, num_results)
        elif source_key == 'bbb':
            return search_bbb(business_type, location, num_results)
    elif search_type == 'google_site':
        domain = SITE_DOMAINS.get(source_key)
        if domain:
            return search_duckduckgo_site(business_type, location, domain, source_name, num_results)
    elif search_type == 'google_web':
        return search_duckduckgo_web(business_type, location, num_results)

    return []


def _search_task(source_key, business_type, location, num_results, tracker, stop_event, dedicated_proxy=None):
    if stop_event.is_set():
        return []

    source = FREE_SOURCES.get(source_key)
    if not source:
        return []

    tracker.init_source(source_key, source['name'])

    if tracker.is_disabled(source_key):
        return []

    try:
        results = search_source(source_key, business_type, location, num_results)

        with_phone = sum(1 for r in results if r.get('phone', '').strip())

        if source_key in PHONE_SOURCES_WORTH_VISITING and not stop_event.is_set():
            no_phone_results = [r for r in results if not r.get('phone', '').strip()]
            for r in no_phone_results:
                if stop_event.is_set():
                    break
                source_url = r.get('source_url', '')
                if source_url and source_url.startswith('http'):
                    page_data = extract_phone_from_page(source_url, proxy=dedicated_proxy)
                    tracker.record_page_visit(source_key, bool(page_data.get('phone')))
                    if page_data.get('phone'):
                        r['phone'] = page_data['phone']
                        with_phone += 1
                    if page_data.get('email') and not r.get('email'):
                        r['email'] = page_data['email']
                    if page_data.get('address') and not r.get('address'):
                        r['address'] = page_data['address']
                    if page_data.get('website') and not r.get('website'):
                        r['website'] = page_data['website']

        if source_key not in SOCIAL_SOURCES and not stop_event.is_set():
            still_no_phone = [r for r in results if not r.get('phone', '').strip()]
            for r in still_no_phone:
                if stop_event.is_set():
                    break
                name = r.get('name', '')
                loc = r.get('location', '') or r.get('address', '') or location
                if name:
                    found_phone = phone_lookup_via_search(name, loc, proxy=dedicated_proxy)
                    if found_phone:
                        r['phone'] = found_phone
                        with_phone += 1
                        tracker.record_page_visit(source_key, True)
                    else:
                        tracker.record_page_visit(source_key, False)

        tracker.record_success(source_key, len(results), with_phone)

        for result in results:
            result['business_type'] = business_type
            result['location'] = location

        return results

    except requests.exceptions.Timeout:
        tracker.record_error(source_key, 'timeout')
        return []
    except Exception as e:
        error_str = str(e).lower()
        if '403' in error_str or 'forbidden' in error_str:
            tracker.record_error(source_key, 'blocked')
        elif 'captcha' in error_str:
            tracker.record_error(source_key, 'captcha')
        else:
            tracker.record_error(source_key, 'error')
        return []


def deduplicate_results(results: list) -> list:
    seen = {}
    unique = []

    for result in results:
        name = result.get('name', '').lower().strip()
        if not name:
            continue

        location = (result.get('location', '') or result.get('address', '')).lower().strip()
        loc_parts = re.sub(r'[^a-z0-9\s]', '', location).split()
        loc_key = ' '.join(sorted(set(loc_parts)))[:50] if loc_parts else ''

        if not loc_key:
            source_url = result.get('source_url', '')
            if source_url:
                loc_key = f"url:{hash(source_url) % 100000}"
            else:
                loc_key = f"src:{result.get('source', 'unknown')}"

        key = (name, loc_key)
        if key not in seen:
            seen[key] = len(unique)
            unique.append(result)
        else:
            existing = unique[seen[key]]
            if not existing.get('phone') and result.get('phone'):
                existing['phone'] = result['phone']
            if not existing.get('email') and result.get('email'):
                existing['email'] = result['email']
            if not existing.get('website') and result.get('website'):
                existing['website'] = result['website']
            if not existing.get('address') and result.get('address'):
                existing['address'] = result['address']

    return unique


def search_all_free_sources(
    categories: list,
    locations: list,
    selected_sources: list = None,
    target_count: int = 100,
    results_per_source: int = 100,
    extract_details: bool = False,
    progress_callback=None,
    status_callback=None,
    proxy_text: str = None,
    enrich_google_maps: bool = False
) -> list:
    if proxy_text:
        set_proxies(proxy_text)
        if has_proxies():
            print(f"Using {get_proxy_count()} proxies with rotation")

    num_proxies = get_proxy_count() if has_proxies() else 0
    max_workers = max(num_proxies, 3)
    max_workers = min(max_workers, 150)

    if status_callback:
        status_callback(f"Starting parallel search with {max_workers} workers ({num_proxies} proxies)")

    sources_to_search = []
    if selected_sources:
        for sk in selected_sources:
            if sk in FREE_SOURCES:
                sources_to_search.append(sk)
    else:
        sources_to_search = [k for k, v in FREE_SOURCES.items() if v.get('enabled', True)]

    for sk in sources_to_search:
        source_stats.init_source(sk, FREE_SOURCES[sk]['name'])

    all_tasks = []
    for category in categories:
        for location in locations:
            for source_key in sources_to_search:
                all_tasks.append((source_key, category, location))

    random.shuffle(all_tasks)

    if status_callback:
        status_callback(f"Created {len(all_tasks)} search tasks across {len(sources_to_search)} sources, {len(categories)} categories, {len(locations)} locations")

    all_results = []
    results_lock = threading.Lock()
    qualified_count = 0
    stop_event = threading.Event()
    completed_tasks = 0
    total_tasks = len(all_tasks)

    _thread_proxy = threading.local()

    def _get_thread_proxy():
        if not has_proxies():
            return None
        if not hasattr(_thread_proxy, 'proxy'):
            _thread_proxy.proxy = get_proxy()
        return _thread_proxy.proxy

    def _rotate_thread_proxy():
        if not has_proxies():
            return None
        _thread_proxy.proxy = get_proxy()
        return _thread_proxy.proxy

    def process_task(task):
        nonlocal qualified_count, completed_tasks
        if stop_event.is_set():
            return

        source_key, category, location = task
        dedicated_proxy = _get_thread_proxy()
        results = _search_task(source_key, category, location, results_per_source, source_stats, stop_event, dedicated_proxy=dedicated_proxy)
        if not results and has_proxies():
            s = source_stats.stats.get(source_key, {})
            if s.get('errors', 0) + s.get('blocked', 0) + s.get('timeout', 0) + s.get('captcha', 0) > 0:
                _rotate_thread_proxy()

        if stop_event.is_set():
            return

        with results_lock:
            for r in results:
                all_results.append(r)
                if r.get('phone', '').strip():
                    qualified_count += 1

            completed_tasks += 1

            if qualified_count >= target_count:
                stop_event.set()

    with ThreadPoolExecutor(max_workers=max_workers) as executor:
        futures = []
        task_idx = 0
        submit_batch = max_workers

        while task_idx < total_tasks and not stop_event.is_set():
            batch_end = min(task_idx + submit_batch, total_tasks)
            for i in range(task_idx, batch_end):
                if stop_event.is_set():
                    break
                futures.append(executor.submit(process_task, all_tasks[i]))
            task_idx = batch_end

            for future in as_completed(futures[task_idx - submit_batch:task_idx] if task_idx >= submit_batch else futures):
                if stop_event.is_set():
                    break
                try:
                    future.result(timeout=120)
                except Exception:
                    pass

            if progress_callback:
                progress_callback(f"Progress: {completed_tasks}/{total_tasks} tasks | {qualified_count} with phone (target: {target_count})")

        stop_event.set()

        for f in futures:
            f.cancel()
        executor.shutdown(wait=False)

    unique_results = deduplicate_results(all_results)

    if progress_callback:
        with_phone = sum(1 for r in unique_results if r.get('phone', '').strip())
        progress_callback(f"Dedup: {len(all_results)} raw -> {len(unique_results)} unique ({with_phone} with phone)")

    if enrich_google_maps and unique_results:
        if progress_callback:
            progress_callback("Enriching results with Google Maps URLs...")
        unique_results = enrich_with_google_maps(unique_results, progress_callback)

    return unique_results


def reset_source_stats():
    global source_stats
    source_stats = SourceStats()


def get_source_stats() -> dict:
    return source_stats.get_stats()


def get_source_summary() -> str:
    return source_stats.get_summary()


def get_source_options():
    return list(FREE_SOURCES.keys())


def search_and_filter(
    business_types: list,
    locations: list,
    enabled_sources: list = None,
    results_per_source: int = 20,
    target_count: int = 100,
    extract_details: bool = False,
    progress_callback=None,
    filter_callback=None
) -> list:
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


def search_free_sources(
    business_type: str,
    location: str,
    enabled_sources: list = None,
    results_per_source: int = 20,
    extract_details: bool = False,
    progress_callback=None,
    stats_tracker: SourceStats = None
) -> list:
    all_results = []
    tracker = stats_tracker or source_stats

    sources_to_search = []
    if enabled_sources:
        for source_key in enabled_sources:
            if source_key in FREE_SOURCES and not tracker.is_disabled(source_key):
                sources_to_search.append((source_key, FREE_SOURCES[source_key]))
    else:
        sources_to_search = [(k, v) for k, v in FREE_SOURCES.items()
                             if v.get('enabled', True) and not tracker.is_disabled(k)]

    total_sources = len(sources_to_search)

    for idx, (source_key, source) in enumerate(sources_to_search):
        tracker.init_source(source_key, source['name'])
        if tracker.is_disabled(source_key):
            continue

        if progress_callback:
            progress_callback(f"Searching {source['name']}... ({idx+1}/{total_sources})")

        try:
            results = search_source(source_key, business_type, location, results_per_source)
            tracker.record_success(source_key, len(results))

            for result in results:
                result['business_type'] = business_type
                result['location'] = location
                all_results.append(result)

        except requests.exceptions.Timeout:
            tracker.record_error(source_key, 'timeout')
        except Exception as e:
            error_str = str(e).lower()
            if '403' in error_str or 'forbidden' in error_str:
                tracker.record_error(source_key, 'blocked')
            elif 'captcha' in error_str:
                tracker.record_error(source_key, 'captcha')
            else:
                tracker.record_error(source_key, 'error')

        time.sleep(random.uniform(0.3, 1.0))

    return all_results
