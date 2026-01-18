def should_keep_business(website, filter_no_website=False, filter_social_only=False):
    """
    Return True if business should be kept based on configurable filter settings.
    
    Args:
        website: The website URL of the business
        filter_no_website: If True, only keep businesses with NO website
        filter_social_only: If True, only keep businesses with FB/IG as website
    
    Returns:
        True if business passes the filter criteria
    """
    if not filter_no_website and not filter_social_only:
        return True
    
    has_website = bool(website)
    
    if not has_website:
        return filter_no_website
    
    website_lower = website.lower()
    is_social_only = (
        "facebook.com" in website_lower or
        "instagram.com" in website_lower
    )
    
    if is_social_only:
        return filter_social_only
    
    return False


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
