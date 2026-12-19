"""Decode every QR code in a card PDF and check it matches the expected trip URL.

  python scripts/verify_qr.py output/proof_card_15.pdf
  python scripts/verify_qr.py output/cards_front.pdf

Each page is rendered at 300 dpi. Every card's scratch zone must decode clean, and in at least 8 of 10
"scuffed" variants (blurred, low contrast, with grey residue specks) to
approximate a code read through leftover scratch-off film.
"""
import random
import sys

import pymupdf as fitz
from PIL import Image, ImageDraw, ImageEnhance, ImageFilter
from pyzbar.pyzbar import ZBarSymbol, decode

from common import load_config, load_data, trip_url

DPI = 300
SCUFF_TRIES = 10   # random residue patterns per card
SCUFF_PASS = 8     # must decode at least this many


def scuff(img, seed):
    rng = random.Random(seed)
    im = img.convert("L").filter(ImageFilter.GaussianBlur(1.2))
    im = ImageEnhance.Contrast(im).enhance(0.55)
    d = ImageDraw.Draw(im)
    w, h = im.size
    for _ in range(int(w * h / 900)):
        x, y = rng.randrange(w), rng.randrange(h)
        r = rng.randint(1, 3)
        d.ellipse((x - r, y - r, x + r, y + r), fill=rng.randint(150, 200))
    return im


def zone_crops(page_img, cfg, n_cards_on_page, sheet_mode):
    """Yield (slot_index, crop) for each scratch zone on the page."""
    z, card = cfg["scratch_zone"], cfg["card"]
    s = DPI
    pad = 0.15
    slots = []
    if sheet_mode:
        for r in range(cfg["sheet"]["rows"]):
            for col in range(cfg["sheet"]["cols"]):
                slots.append((col * card["width"], r * card["height"]))
    else:
        slots = [(0, 0)]
    for i, (ox, oy) in enumerate(slots[:n_cards_on_page]):
        box = ((ox + z["x"] - pad) * s, (oy + z["y"] - pad) * s,
               (ox + z["x"] + z["width"] + pad) * s, (oy + z["y"] + z["height"] + pad) * s)
        yield i, page_img.crop(tuple(int(v) for v in box))


def main(pdf_path, expected_order=None):
    cfg, data = load_config(), load_data()
    trips = {t["card"]: t for t in data["trips"]}
    doc = fitz.open(pdf_path)
    sheet_mode = abs(doc[0].rect.width / 72 - cfg["sheet"]["width"]) < 0.01
    results, failures = [], 0
    for pno, page in enumerate(doc):
        pix = page.get_pixmap(dpi=DPI)
        img = Image.frombytes("RGB", (pix.width, pix.height), pix.samples)
        # which cards are on this page?
        if sheet_mode:
            per = cfg["sheet"]["rows"] * cfg["sheet"]["cols"]
            cards = expected_order[pno * per:(pno + 1) * per]
        else:
            cards = expected_order[pno:pno + 1] if expected_order else []
        for i, crop in zone_crops(img, cfg, len(cards), sheet_mode):
            card_no = cards[i]
            if card_no is None:
                continue
            want = trip_url(cfg, trips[card_no])
            got = [d.data.decode() for d in decode(crop, symbols=[ZBarSymbol.QRCODE])]
            scuffed_ok = sum(
                [d.data.decode() for d in decode(scuff(crop, 1000 * k + card_no), symbols=[ZBarSymbol.QRCODE])] == [want]
                for k in range(SCUFF_TRIES))
            ok = got == [want] and scuffed_ok >= SCUFF_PASS
            failures += not ok
            results.append((card_no, ok, want, got, scuffed_ok))
            print(f"card {card_no:>2}: {'OK ' if ok else 'FAIL'} clean={got == [want]} "
                  f"scuffed={scuffed_ok}/{SCUFF_TRIES} -> {want}")
    print(f"\n{len(results) - failures}/{len(results)} QR codes pass: clean decode to the right URL, "
          f"and at least {SCUFF_PASS}/{SCUFF_TRIES} scuffed variants")
    return failures == 0


if __name__ == "__main__":
    path = sys.argv[1]
    if "proof_card_" in path:
        n = int(path.rsplit("_", 1)[1].split(".")[0])
        order = [n]
    else:
        from build_cards import sheet_order
        order = sheet_order()
    sys.exit(0 if main(path, order) else 1)
