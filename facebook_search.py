import re
import requests
from bs4 import BeautifulSoup
from urllib.parse import quote_plus, unquote
from utils import retry

FACEBOOK_URL_PATTERN = re.compile(
    r'https?://(?:www\.)?facebook\.com/[a-zA-Z0-9._-]+/?',
    re.IGNORECASE
)


@retry(max_attempts=3, delay=1)
def search_facebook_pages(business_type: str, location: str, num_results: int = 10) -> list:
    query = f'"{business_type}" "{location}" site:facebook.com'
    
    headers = {
        'User-Agent': 'Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/120.0.0.0 Safari/537.36',
        'Accept': 'text/html,application/xhtml+xml,application/xml;q=0.9,image/webp,*/*;q=0.8',
        'Accept-Language': 'en-US,en;q=0.5',
        'Accept-Encoding': 'gzip, deflate',
        'DNT': '1',
        'Connection': 'keep-alive',
        'Upgrade-Insecure-Requests': '1',
    }
    
    search_url = f"https://www.google.com/search?q={quote_plus(query)}&num={num_results}"
    
    try:
        response = requests.get(search_url, headers=headers, timeout=15)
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
            
            if 'facebook.com' in actual_url.lower():
                fb_match = FACEBOOK_URL_PATTERN.search(actual_url)
                if fb_match:
                    fb_url = fb_match.group(0).rstrip('/')
                    
                    if any(skip in fb_url.lower() for skip in [
                        '/sharer', '/share', '/login', '/help', 
                        '/policies', '/settings', '/events', '/groups'
                    ]):
                        continue
                    
                    if fb_url not in seen_urls:
                        seen_urls.add(fb_url)
                        
                        page_name = extract_page_name(fb_url)
                        
                        results.append({
                            'facebook_url': fb_url,
                            'page_name': page_name,
                            'business_type': business_type,
                            'location': location,
                        })
        
        return results[:num_results]
        
    except Exception as e:
        print(f"Facebook search error for '{business_type}' in '{location}': {e}")
        return []


def extract_page_name(facebook_url: str) -> str:
    try:
        path = facebook_url.rstrip('/').split('facebook.com/')[-1]
        
        path = path.split('/')[0].split('?')[0]
        
        name = path.replace('-', ' ').replace('.', ' ').replace('_', ' ')
        name = ' '.join(word.capitalize() for word in name.split())
        
        return name
    except:
        return ""


def get_facebook_page_details(facebook_url: str) -> dict:
    headers = {
        'User-Agent': 'Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/120.0.0.0 Safari/537.36',
        'Accept': 'text/html,application/xhtml+xml,application/xml;q=0.9,*/*;q=0.8',
        'Accept-Language': 'en-US,en;q=0.5',
    }
    
    try:
        response = requests.get(facebook_url, headers=headers, timeout=10)
        
        details = {
            'url': facebook_url,
            'name': extract_page_name(facebook_url),
            'about': '',
            'phone': '',
            'email': '',
        }
        
        if response.status_code == 200:
            text = response.text
            
            phone_pattern = r'\+?1?[-.\s]?\(?[0-9]{3}\)?[-.\s]?[0-9]{3}[-.\s]?[0-9]{4}'
            phones = re.findall(phone_pattern, text)
            if phones:
                details['phone'] = phones[0]
            
            email_pattern = r'[a-zA-Z0-9._%+-]+@[a-zA-Z0-9.-]+\.[a-zA-Z]{2,}'
            emails = re.findall(email_pattern, text)
            valid_emails = [e for e in emails if 'facebook.com' not in e.lower()]
            if valid_emails:
                details['email'] = valid_emails[0]
        
        return details
        
    except Exception as e:
        print(f"Error fetching Facebook page details: {e}")
        return {
            'url': facebook_url,
            'name': extract_page_name(facebook_url),
            'about': '',
            'phone': '',
            'email': '',
        }
