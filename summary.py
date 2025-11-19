def generate_summary(results, area, categories):
    total = len(results)

    no_site = sum(1 for r in results if not r["Website"])
    fb = sum(1 for r in results if r["Website"] and "facebook" in r["Website"].lower())
    ig = sum(1 for r in results if r["Website"] and "instagram" in r["Website"].lower())

    return f"""
Scraping Summary
==========================
Area: {area}
Categories: {", ".join(categories)}

Total businesses matched: {total}
 - No website: {no_site}
 - Facebook: {fb}
 - Instagram: {ig}

Saved to Google Sheets successfully.
"""
