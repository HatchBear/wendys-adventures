"""Build the static website into docs/ (served by GitHub Pages from main /docs).

  python scripts/build_site.py

Every page comes from data/trips.yaml + config.yaml. Trip pages live at
<base_url>t/<token>/ and are what the printed QR codes point to.
"""
import datetime as dt
import shutil
from urllib.parse import quote_plus, urlparse

from jinja2 import Environment, FileSystemLoader, select_autoescape

from build_cards import drive_label
from common import ROOT, icon_svg_inline, load_config, load_data, trip_url

DOCS = ROOT / "docs"
SEASON_NAMES = {"spring": "Spring", "summer": "Summer", "fall": "Fall", "winter": "Winter"}
PACE = {1: ("Easy pace", "Mostly flat and short distances, with places to sit."),
        2: ("A little more walking", "Some gentle slopes or uneven paths; take it slow and rest often.")}


def money(v):
    return f"${v:,.0f}" if float(v).is_integer() else f"${v:,.2f}"


def money_range(lo, hi):
    if lo == hi:
        return "Free" if lo == 0 else money(lo)
    return f"{money(lo)}–{money(hi)}"


def nice_date(iso):
    d = dt.date.fromisoformat(iso)
    return d.strftime("%B %-d, %Y")


def maps_url(query):
    # destination only: Google Maps starts from wherever the phone is
    return "https://www.google.com/maps/dir/?api=1&destination=" + quote_plus(query)


def build():
    cfg, data = load_config(), load_data()
    base_path = urlparse(cfg["site"]["base_url"]).path  # /wendys-adventures/
    env = Environment(loader=FileSystemLoader(ROOT / "templates"), autoescape=select_autoescape(["html"]),
                      trim_blocks=True, lstrip_blocks=True)
    env.globals.update(icon=icon_svg_inline, base=base_path, money=money, money_range=money_range,
                       season_names=SEASON_NAMES, year=2026)

    if DOCS.exists():
        shutil.rmtree(DOCS)
    (DOCS / "assets").mkdir(parents=True)
    shutil.copy(ROOT / "assets" / "site" / "site.css", DOCS / "assets" / "site.css")
    shutil.copy(ROOT / "assets" / "fonts" / "Nunito-VF.ttf", DOCS / "assets" / "Nunito-VF.ttf")
    (DOCS / ".nojekyll").write_text("")
    # Note: crawlers only read robots.txt at the domain root, so on a project site the
    # per-page noindex meta tag is what actually keeps pages out of search results.
    (DOCS / "robots.txt").write_text("User-agent: *\nDisallow: /\n")

    def write(rel, html):
        p = DOCS / rel
        p.parent.mkdir(parents=True, exist_ok=True)
        p.write_text(html)

    trips = sorted(data["trips"], key=lambda t: t["card"])
    for t in trips:
        w = t["web"]
        lo = sum(b["low"] for b in w["budget"])
        hi = sum(b["high"] for b in w["budget"])
        ctx = dict(t=t, w=w, url=trip_url(cfg, t), maps=maps_url(w["maps_query"]), drive=drive_label(t["drive_minutes"]),
                   pace=PACE[t["mobility"]], total=money_range(lo, hi), checked=nice_date(w["checked"]),
                   book_url=next((s["url"] for s in w["booking"] if s.get("url")), None))
        write(f"t/{t['token']}/index.html", env.get_template("trip.html").render(**ctx, title=t["title"]))

    write("index.html", env.get_template("index.html").render(title="Wendy's Adventures"))
    write("404.html", env.get_template("404.html").render(title="Oops"))
    write(f"{data['site']['all_trips_token']}/index.html",
          env.get_template("all.html").render(title="All adventures", trips=trips,
                                              link=lambda t: f"{base_path}{cfg['site']['trip_path']}{t['token']}/"))
    # Backup page: no trip names, just card numbers + clue words, for when a QR code won't scan.
    write(f"{data['site']['backup_token']}/index.html",
          env.get_template("backup.html").render(title="Code won't scan?", trips=trips,
                                                 link=lambda t: f"{base_path}{cfg['site']['trip_path']}{t['token']}/"))
    print(f"built {len(trips)} trip pages + home, 404, all-trips, backup into {DOCS}")


if __name__ == "__main__":
    build()
