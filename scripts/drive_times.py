"""Check drive times from home to every trip.

Reads the home address from private/home.txt (gitignored) and caches its
coordinates in private/home_geo.json. Routes with the public OSRM server.
Prints a report; it never writes the address or home coordinates anywhere
inside the committed tree. Results go to private/drive_report.json.
"""
import json, sys, time
from pathlib import Path
import requests, yaml

ROOT = Path(__file__).resolve().parent.parent
PRIV = ROOT / "private"
UA = {"User-Agent": "adventure-cards-script/1.0"}


def home_coords():
    cache = PRIV / "home_geo.json"
    if cache.exists():
        return json.loads(cache.read_text())
    addr = (PRIV / "home.txt").read_text().strip()
    r = requests.get("https://nominatim.openstreetmap.org/search",
                     params={"q": addr, "format": "jsonv2", "limit": 1}, headers=UA, timeout=30).json()
    if not r:
        sys.exit("Could not geocode the home address; put lat/lon in private/home_geo.json by hand.")
    geo = {"lat": float(r[0]["lat"]), "lon": float(r[0]["lon"]), "matched": r[0]["display_name"]}
    cache.write_text(json.dumps(geo))
    return geo


def route_minutes(a, b):
    url = f"https://router.project-osrm.org/route/v1/driving/{a['lon']},{a['lat']};{b['lon']},{b['lat']}"
    r = requests.get(url, params={"overview": "false"}, headers=UA, timeout=30).json()
    rt = r["routes"][0]
    return rt["duration"] / 60, rt["distance"] / 1609.344


def main():
    home = home_coords()
    print("home matched:", home.get("matched", "(manual)").split(",")[1:3])
    trips = yaml.safe_load((ROOT / "data" / "trips.yaml").read_text())["trips"]
    out = {}
    for t in trips:
        mins, miles = route_minutes(home, t["geo"])
        out[t["card"]] = {"osrm_min": round(mins), "miles": round(miles)}
        print(f"{t['card']:>2} {t['title'][:48]:<48} listed {t['drive_time']:<20} osrm {mins:5.0f} min {miles:5.0f} mi")
        time.sleep(1)
    (PRIV / "drive_report.json").write_text(json.dumps(out, indent=1))


if __name__ == "__main__":
    main()
