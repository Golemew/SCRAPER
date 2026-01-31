import re
import requests
from urllib.parse import urljoin, urlparse
from utils import retry
from proxy_manager import set_proxies, get_proxy, has_proxies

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


def init_proxies(proxy_text: str):
    """Initialize proxies from text (one per line)."""
    if proxy_text and proxy_text.strip():
        set_proxies(proxy_text)


@retry(attempts=2, delay=1)
def fetch_page_content(url: str, timeout: int = 8) -> str:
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
    
    proxy = get_proxy() if has_proxies() else None
    
    if 'facebook.com' in url.lower() and not has_proxies():
        return ""
    
    try:
        response = requests.get(url, headers=headers, timeout=timeout, allow_redirects=True, proxies=proxy)
        response.raise_for_status()
        return response.text
    except Exception as e:
        if '403' not in str(e) and '400' not in str(e):
            print(f"Failed to fetch {url}: {e}")
        return ""


def extract_website_from_facebook(facebook_url: str, proxy_string: str = None) -> tuple[str, str]:
    """Extract website URL and email from a Facebook business page.
    
    Returns (website_url, email) tuple.
    """
    if not facebook_url or 'facebook.com' not in facebook_url.lower():
        return "", ""
    
    if proxy_string:
        init_proxies(proxy_string)
    
    if not has_proxies():
        return "", ""
    
    try:
        content = fetch_page_content(facebook_url)
        if not content:
            return "", ""
        
        website = ""
        email = ""
        
        website_patterns = [
            re.compile(r'href=["\']?(https?://(?!(?:www\.)?facebook\.com)[a-zA-Z0-9.-]+\.[a-zA-Z]{2,}[^"\'>\s]*)["\']?', re.IGNORECASE),
            re.compile(r'"website":\s*"(https?://[^"]+)"', re.IGNORECASE),
            re.compile(r'Website[:\s]+<[^>]*href=["\']?(https?://[^"\'>\s]+)', re.IGNORECASE),
        ]
        
        for pattern in website_patterns:
            matches = pattern.findall(content)
            for match in matches:
                url = match.strip()
                if not any(skip in url.lower() for skip in ['facebook.com', 'instagram.com', 'twitter.com', 'linkedin.com', 'youtube.com', 'tiktok.com']):
                    if len(url) < 200:
                        website = url
                        break
            if website:
                break
        
        emails = extract_emails_from_text(content)
        if emails:
            email = sorted(emails)[0]
        
        return website, email
        
    except Exception as e:
        print(f"Error extracting from Facebook {facebook_url}: {e}")
        return "", ""


def extract_email_from_website(website_url: str, proxy_string: str = None) -> tuple[str, str]:
    if not website_url:
        return "", ""
    
    if 'facebook.com' in website_url.lower() or 'instagram.com' in website_url.lower():
        return "", ""
    
    if not website_url.startswith(('http://', 'https://')):
        website_url = 'https://' + website_url
    
    if proxy_string:
        init_proxies(proxy_string)
    
    all_emails = set()
    fb_links = set()
    
    main_content = fetch_page_content(website_url)
    if main_content:
        all_emails.update(extract_emails_from_text(main_content))
        fb_links.update(find_facebook_links(main_content, website_url))
    
    if not all_emails:
        parsed = urlparse(website_url)
        base_url = f"{parsed.scheme}://{parsed.netloc}"
        
        for path in COMMON_CONTACT_PATHS:
            contact_url = urljoin(base_url, path)
            content = fetch_page_content(contact_url)
            if content:
                all_emails.update(extract_emails_from_text(content))
                fb_links.update(find_facebook_links(content, contact_url))
            
            if all_emails:
                break
    
    best_fb = sorted(fb_links)[0] if fb_links else ""
    if not all_emails and best_fb:
        fb_content = fetch_page_content(best_fb)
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
