import requests
import time
from config import GOOGLE_PLACES_API_KEY
from utils import retry

BASE_URL = "https://maps.googleapis.com/maps/api/place/textsearch/json"
DETAILS_URL = "https://maps.googleapis.com/maps/api/place/details/json"


@retry()
def search_places(category, area):
    """Search Places API text search for category+area."""
    query = f"{category} in {area}"

    params = {
        "query": query,
        "key": GOOGLE_PLACES_API_KEY
    }

    all_results = []
    next_page_token = None

    while True:
        if next_page_token:
            params["pagetoken"] = next_page_token
            time.sleep(2)

        response = requests.get(BASE_URL, params=params)
        response.raise_for_status()
        res = response.json()
        
        if res.get("status") not in ["OK", "ZERO_RESULTS"]:
            error_msg = res.get("error_message", "Unknown error")
            print(f"API Error: {res.get('status')} - {error_msg}")
            break

        all_results.extend(res.get("results", []))
        next_page_token = res.get("next_page_token")

        if not next_page_token:
            break

    return all_results


@retry()
def get_place_details(place_id):
    """Fetch phone number & website from Details API."""
    params = {
        "key": GOOGLE_PLACES_API_KEY,
        "place_id": place_id,
        "fields": "formatted_phone_number,website,url"
    }
    response = requests.get(DETAILS_URL, params=params)
    response.raise_for_status()
    res = response.json()
    
    if res.get("status") not in ["OK", "ZERO_RESULTS"]:
        error_msg = res.get("error_message", "Unknown error")
        print(f"Details API Error: {res.get('status')} - {error_msg}")
        return {
            "phone": None,
            "website": None,
            "maps_url": None
        }
    
    details = res.get("result", {})

    return {
        "phone": details.get("formatted_phone_number"),
        "website": details.get("website"),
        "maps_url": details.get("url")
    }
