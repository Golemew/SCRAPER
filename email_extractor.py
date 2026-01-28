import re
import requests
from urllib.parse import urljoin, urlparse
from utils import retry

EMAIL_REGEX = re.compile(
    r'[a-zA-Z0-9._%+-]+@[a-zA-Z0-9.-]+\.[a-zA-Z]{2,}',
    re.IGNORECASE
)

COMMON_CONTACT_PATHS = [
    '/contact',
    '/contact-us',
    '/about',
    '/about-us',
]

EXCLUDED_EMAILS = {
    'example@example.com',
    'email@example.com',
    'your@email.com',
    'info@example.com',
    'test@test.com',
    'name@domain.com',
}

EXCLUDED_DOMAINS = {
    'sentry.io',
    'wixpress.com',
    'w3.org',
    'schema.org',
    'googleapis.com',
    'gstatic.com',
    'facebook.com',
    'twitter.com',
    'instagram.com',
    'linkedin.com',
}


def is_valid_email(email: str) -> bool:
    if not email or len(email) > 100:
        return False
    
    email_lower = email.lower()
    
    if email_lower in EXCLUDED_EMAILS:
        return False
    
    domain = email_lower.split('@')[-1] if '@' in email_lower else ''
    for excluded in EXCLUDED_DOMAINS:
        if excluded in domain:
            return False
    
    if any(x in email_lower for x in ['.png', '.jpg', '.gif', '.css', '.js']):
        return False
    
    return True


def extract_emails_from_text(text: str) -> set:
    if not text:
        return set()
    
    found = EMAIL_REGEX.findall(text)
    valid_emails = {e.lower() for e in found if is_valid_email(e)}
    
    # Also look for mailto: links which are more reliable
    mailto_pattern = re.compile(r'mailto:([a-zA-Z0-9._%+-]+@[a-zA-Z0-9.-]+\.[a-zA-Z]{2,})', re.IGNORECASE)
    mailto_emails = mailto_pattern.findall(text)
    for email in mailto_emails:
        if is_valid_email(email):
            valid_emails.add(email.lower())
    
    return valid_emails


def find_facebook_links(text: str, base_url: str) -> set:
    if not text:
        return set()
    fb_links = set()
    # Simple regex for facebook links
    pattern = re.compile(r'https?://(?:www\.)?facebook\.com/[a-zA-Z0-9._-]+')
    links = pattern.findall(text)
    for link in links:
        # Avoid common sharing links
        if any(x in link.lower() for x in ['share.php', 'sharer.php', 'plugins']):
            continue
        fb_links.add(link)
    return fb_links


def parse_proxy_string(proxy_string: str) -> dict:
    """Parse proxy string in format IP:PORT:USERNAME:PASSWORD"""
    if not proxy_string or not proxy_string.strip():
        return None
    
    parts = proxy_string.strip().split(':')
    if len(parts) >= 4:
        ip = parts[0]
        port = parts[1]
        username = parts[2]
        password = ':'.join(parts[3:])  # Password might contain colons
        proxy_url = f"http://{username}:{password}@{ip}:{port}"
        return {
            'http': proxy_url,
            'https': proxy_url
        }
    elif len(parts) == 2:
        ip, port = parts
        proxy_url = f"http://{ip}:{port}"
        return {
            'http': proxy_url,
            'https': proxy_url
        }
    return None


# Global proxy setting
_current_proxy = None

def set_proxy(proxy_string: str):
    """Set the proxy to use for all requests."""
    global _current_proxy
    _current_proxy = parse_proxy_string(proxy_string)

def get_proxy():
    """Get the current proxy setting."""
    global _current_proxy
    return _current_proxy


@retry(attempts=2, delay=1)
def fetch_page_content(url: str, timeout: int = 8, proxy: dict = None) -> str:
    headers = {
        'User-Agent': 'Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/120.0.0.0 Safari/537.36',
        'Accept': 'text/html,application/xhtml+xml,application/xml;q=0.9,image/webp,*/*;q=0.8',
        'Accept-Language': 'en-US,en;q=0.5',
        'Accept-Encoding': 'gzip, deflate, br',
        'Connection': 'keep-alive',
        'Upgrade-Insecure-Requests': '1',
        'Sec-Fetch-Dest': 'document',
        'Sec-Fetch-Mode': 'navigate',
        'Sec-Fetch-Site': 'none',
        'Cache-Control': 'max-age=0',
    }
    
    # Use global proxy if not specified
    if proxy is None:
        proxy = get_proxy()
    
    # Skip Facebook only if no proxy (they block server IPs but proxy might work)
    if 'facebook.com' in url.lower() and proxy is None:
        return ""
    
    try:
        response = requests.get(url, headers=headers, timeout=timeout, allow_redirects=True, proxies=proxy)
        response.raise_for_status()
        return response.text
    except Exception as e:
        # Don't print errors for common blocks
        if '403' not in str(e) and '400' not in str(e):
            print(f"Failed to fetch {url}: {e}")
        return ""


def extract_email_from_website(website_url: str, proxy_string: str = None) -> tuple[str, str]:
    if not website_url:
        return "", ""
    
    if 'facebook.com' in website_url.lower() or 'instagram.com' in website_url.lower():
        return "", ""
    
    if not website_url.startswith(('http://', 'https://')):
        website_url = 'https://' + website_url
    
    # Set proxy if provided
    if proxy_string:
        set_proxy(proxy_string)
    
    proxy = get_proxy()
    
    all_emails = set()
    fb_links = set()
    
    main_content = fetch_page_content(website_url, proxy=proxy)
    if main_content:
        all_emails.update(extract_emails_from_text(main_content))
        fb_links.update(find_facebook_links(main_content, website_url))
    
    if not all_emails:
        parsed = urlparse(website_url)
        base_url = f"{parsed.scheme}://{parsed.netloc}"
        
        for path in COMMON_CONTACT_PATHS:
            contact_url = urljoin(base_url, path)
            content = fetch_page_content(contact_url, proxy=proxy)
            if content:
                all_emails.update(extract_emails_from_text(content))
                fb_links.update(find_facebook_links(content, contact_url))
            
            if all_emails:
                break
    
    # If still no email, try checking the facebook page's about section if we found one
    best_fb = sorted(fb_links)[0] if fb_links else ""
    if not all_emails and best_fb:
        # Try to fetch the FB page content with proxy (might work if proxy is set)
        fb_content = fetch_page_content(best_fb, proxy=proxy)
        if fb_content:
            all_emails.update(extract_emails_from_text(fb_content))

    email = ""
    if all_emails:
        priority_prefixes = ['info@', 'contact@', 'hello@', 'office@', 'admin@', 'sales@']
        found_priority = False
        for prefix in priority_prefixes:
            for e in all_emails:
                if e.startswith(prefix):
                    email = e
                    found_priority = True
                    break
            if found_priority:
                break
        
        if not email:
            email = sorted(all_emails)[0]
    
    return email, best_fb
