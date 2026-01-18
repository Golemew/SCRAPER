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
    '/contactus',
    '/about',
    '/about-us',
    '/aboutus',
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
    return valid_emails


@retry(max_attempts=2, delay=0.5)
def fetch_page_content(url: str, timeout: int = 10) -> str:
    headers = {
        'User-Agent': 'Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/120.0.0.0 Safari/537.36',
        'Accept': 'text/html,application/xhtml+xml,application/xml;q=0.9,*/*;q=0.8',
        'Accept-Language': 'en-US,en;q=0.5',
    }
    
    try:
        response = requests.get(url, headers=headers, timeout=timeout, allow_redirects=True)
        response.raise_for_status()
        return response.text
    except Exception as e:
        print(f"Failed to fetch {url}: {e}")
        return ""


def extract_email_from_website(website_url: str) -> str:
    if not website_url:
        return ""
    
    if 'facebook.com' in website_url.lower() or 'instagram.com' in website_url.lower():
        return ""
    
    if not website_url.startswith(('http://', 'https://')):
        website_url = 'https://' + website_url
    
    all_emails = set()
    
    main_content = fetch_page_content(website_url)
    if main_content:
        all_emails.update(extract_emails_from_text(main_content))
    
    if not all_emails:
        parsed = urlparse(website_url)
        base_url = f"{parsed.scheme}://{parsed.netloc}"
        
        for path in COMMON_CONTACT_PATHS:
            contact_url = urljoin(base_url, path)
            content = fetch_page_content(contact_url)
            if content:
                all_emails.update(extract_emails_from_text(content))
            
            if all_emails:
                break
    
    if all_emails:
        priority_prefixes = ['info@', 'contact@', 'hello@', 'office@', 'admin@', 'sales@']
        for prefix in priority_prefixes:
            for email in all_emails:
                if email.startswith(prefix):
                    return email
        
        return sorted(all_emails)[0]
    
    return ""
