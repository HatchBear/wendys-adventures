"""Run every pre-print / pre-launch check.

  python scripts/verify.py           # local checks
  python scripts/verify.py --live    # + every QR URL and page fetched from the live site

1. Home address appears nowhere in the repo (tracked files) or the built site.
2. Card and box PDFs are the right size (Avery 8387 sheets / letter) with embedded fonts.
3. Every QR code in cards_front.pdf decodes to its trip URL (clean + scuffed).
4. All site links resolve (and, with --live, every page is served by GitHub Pages).
"""
import re
import subprocess
import sys

import pymupdf

from common import ROOT, load_config, load_data, trip_url
import check_links
import verify_qr
from build_cards import sheet_order


def address_scan():
    home = (ROOT / "private" / "home.txt").read_text().strip()
    parts = [p.strip() for p in home.split(",")]
    street = parts[0]                                   # e.g. "123 Some Road"
    needles = {street.lower(), " ".join(street.split()[1:]).lower()}  # with and without the number
    tracked = subprocess.run(["git", "ls-files", "-co", "--exclude-standard"], cwd=ROOT, capture_output=True, text=True).stdout.split()
    files = [ROOT / f for f in tracked] + list((ROOT / "docs").rglob("*"))
    hits = []
    for f in files:
        if not f.is_file() or "private" in f.parts:
            continue
        try:
            text = f.read_bytes().decode("utf-8", "ignore").lower()
        except OSError:
            continue
        if f.suffix == ".pdf":
            text += " ".join(pg.get_text().lower() for pg in pymupdf.open(f))
        for n in needles:
            if n and n in text:
                hits.append(str(f.relative_to(ROOT)))
    leaked_private = [f for f in tracked if f.startswith("private/")]
    ok = not hits and not leaked_private
    print(f"[address] scanned {len(files)} files: {'OK, not found' if ok else 'FOUND in ' + ', '.join(sorted(set(hits + leaked_private)))}")
    return ok


def pdf_checks():
    cfg = load_config()
    want = {"cards_front.pdf": (11, 8.5), "cards_back_short-edge.pdf": (11, 8.5), "cards_back_long-edge.pdf": (11, 8.5),
            "alignment_test.pdf": (11, 8.5), "box.pdf": (8.5, 11), "box_large_format.pdf": (18, 24)}
    ok = True
    for name, (w, h) in want.items():
        if name == "box_large_format.pdf" and not (ROOT / "output" / name).exists():
            continue  # only made when a box piece is too big for one letter page
        doc = pymupdf.open(ROOT / "output" / name)
        sizes = {(round(p.rect.width / 72, 3), round(p.rect.height / 72, 3)) for p in doc}
        fonts = {f[3]: f for p in doc for f in p.get_fonts()}
        unembedded = [n for n, f in fonts.items() if not f[1]]  # ext empty => not embedded
        good = sizes == {(w, h)} and not unembedded
        ok &= good
        print(f"[pdf] {name}: {len(doc)} pages, {sizes}, fonts {sorted(fonts)}{'' if good else '  <-- PROBLEM'}")
    # card grid matches Avery 8387: 2 x 2 cards of 5.5 x 4.25 filling the sheet
    c = cfg["card"]
    grid_ok = c["width"] * cfg["sheet"]["cols"] == cfg["sheet"]["width"] and c["height"] * cfg["sheet"]["rows"] == cfg["sheet"]["height"]
    print(f"[pdf] Avery 8387 grid 2x2 of {c['width']}x{c['height']} on {cfg['sheet']['width']}x{cfg['sheet']['height']}: {'OK' if grid_ok else 'MISMATCH'}")
    return ok and grid_ok


def live_qr_targets():
    import requests
    cfg, data = load_config(), load_data()
    bad = 0
    for t in data["trips"]:
        u = trip_url(cfg, t)
        r = requests.get(u, timeout=25)
        title_ok = f"<title>{t['title']}</title>".replace("&", "&amp;").replace("'", "&#39;") in r.text or t["title"] in r.text
        good = r.status_code == 200 and title_ok
        bad += not good
        print(f"[live-qr] card {t['card']:>2} {r.status_code} {'OK ' if good else 'BAD'} {u}")
    return bad == 0


if __name__ == "__main__":
    live = "--live" in sys.argv
    results = {"address": address_scan(), "pdfs": pdf_checks(),
               "qr": verify_qr.main(str(ROOT / "output" / "cards_front.pdf"), sheet_order()),
               "links": check_links.main(live)}
    if live:
        results["live_qr"] = live_qr_targets()
    print("\nSUMMARY:", ", ".join(f"{k}={'PASS' if v else 'FAIL'}" for k, v in results.items()))
    sys.exit(0 if all(results.values()) else 1)
