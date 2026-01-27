def categorize_website(website):
    """
    Categorize a website into: 'none', 'social', or 'website'.
    """
    if not website:
        return 'none'
    
    website_lower = website.lower()
    if "facebook.com" in website_lower or "instagram.com" in website_lower:
        return 'social'
    
    return 'website'


def should_keep_business(website, website_filter='all'):
    """
    Return True if business should be kept based on website filter.
    
    Args:
        website: The website URL of the business
        website_filter: One of:
            - 'all': Keep all businesses regardless of website
            - 'has_website': Keep only businesses with a real website (not social)
            - 'no_website': Keep only businesses with no website at all
            - 'social_only': Keep only businesses with FB/IG as their website
            - 'no_real_website': Keep businesses with no website OR social only (no real site)
            - 'has_any': Keep businesses that have any web presence (website or social)
    
    Returns:
        True if business passes the filter criteria
    """
    category = categorize_website(website)
    
    if website_filter == 'all':
        return True
    elif website_filter == 'has_website':
        return category == 'website'
    elif website_filter == 'no_website':
        return category == 'none'
    elif website_filter == 'social_only':
        return category == 'social'
    elif website_filter == 'no_real_website':
        return category in ['none', 'social']
    elif website_filter == 'has_any':
        return category in ['website', 'social']
    
    return True


def check_phone_required(phone, require_phone=True):
    """
    Check if phone number requirement is met.
    
    Args:
        phone: The phone number string
        require_phone: If True, phone is required
    
    Returns:
        True if requirement is met
    """
    if not require_phone:
        return True
    return bool(phone and phone.strip())


def is_chain_or_franchise(business_name, chain_list):
    """
    Check if a business name matches a known chain or franchise.
    
    Args:
        business_name: The name of the business
        chain_list: List of known chain/franchise names (lowercase)
    
    Returns:
        True if the business appears to be a chain/franchise
    """
    if not business_name:
        return False
    
    name_lower = business_name.lower().strip()
    
    for chain in chain_list:
        if chain in name_lower or name_lower.startswith(chain):
            return True
    
    return False
