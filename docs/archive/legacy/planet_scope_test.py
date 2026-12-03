"""
Queries the Planet Basemaps API to verify the availability and temporal bounds of the most recently published quarterly mosaics.
"""
import os
import requests

PLANET_API_KEY = os.getenv("PLANET_API_KEY")
BASEMAPS_URL = "https://api.planet.com/basemaps/v1/mosaics"
REQ_TIMEOUT = 30

def check_q3_release():
    if not PLANET_API_KEY:
        raise ValueError("PLANET_API_KEY environment variable is not set")
        
    session = requests.Session()
    session.auth = (PLANET_API_KEY, "")
    
    resp = session.get(
        BASEMAPS_URL, 
        params={"name__contains": "2026", "_page_size": 20}, 
        timeout=REQ_TIMEOUT
    )
    resp.raise_for_status()
    
    mosaics = resp.json().get("mosaics", [])
    
    for m in mosaics:
        if "quarter" in m.get("name", "").lower():
            print(f"{m.get('name')}: {m.get('first_acquired')} to {m.get('last_acquired')}")

if __name__ == "__main__":
    check_q3_release()