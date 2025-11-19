def should_keep_business(website):
    """Return True if business should be kept (missing website OR only FB/IG)."""
    if not website:
        return True

    website = website.lower()

    return (
        "facebook.com" in website or
        "instagram.com" in website
    )
