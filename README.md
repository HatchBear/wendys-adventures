# Wendy's Adventures

A Christmas 2026 gift: 30 scratch-off day-trip cards in a handmade box, plus a small private website.
Each card shows a clue and some icons on the front. Under the scratch-off are the trip name and a QR code
that opens that trip's page.

- **Site:** https://hatchbear.github.io/wendys-adventures/ (the welcome page lists no trips)
- **Trip pages:** `…/t/<token>/`, one per card. These are the URLs printed in the QR codes.
- **"Code won't scan?" backup page:** `…/<backup_token>/`. It has one big button per card number, plus the clue word, and no trip names. If a QR code gets scratched too far to scan, open this page and tap the number from the back of the card. Live link: https://hatchbear.github.io/wendys-adventures/5f9rf8yuas/
- **All trips (hidden):** `…/<all_trips_token>/`. The token is in `data/trips.yaml` under `site:`.

## What's where

| Path | What it is |
|---|---|
| `data/trips.yaml` | **The single source of truth.** Every card, QR code and web page is built from it. |
| `data/CHANGES.md` | Every correction to the original spreadsheet (drive times, regions, locations) |
| `config.yaml` | Card and scratch-zone size/position, QR size, colors, box dimensions |
| `scripts/build_cards.py` | Card fronts, backs, alignment test and proof cards (`output/*.pdf`) |
| `scripts/build_box.py` | Box dieline and instructions (`output/box.pdf`) |
| `scripts/build_site.py` | Website, built into `docs/` (GitHub Pages serves this folder) |
| `scripts/verify.py` | Runs every check: address scan, PDF sizes and fonts, QR decoding, links, live pages |
| `templates/`, `assets/` | Web templates and CSS, line icons, the Nunito font (OFL) |
| `private/` | **Not committed** (gitignored). Holds the home address used only to work out drive times. |

## Printing the cards

You need **Avery 8387** postcards (4¼ × 5½ in, 4 per sheet), an **inkjet** printer, and
**2 × 2 in** scratch-off stickers (or scratch-off paint).

1. **Print settings, every time:** Actual size / 100% / "No scaling". Turn off "Fit to page" and borderless printing.
   Paper type: matte card stock or "Heavyweight matte". Quality: High or Best.
2. **Test on plain paper first.** Print `output/alignment_test.pdf`, both pages, double-sided, using your
   printer's flip setting. Hold it up to a window against an Avery sheet:
   - the crosshairs should sit on the perforations, and the 1-inch square should measure exactly 1 inch;
   - the back's letters should be behind the matching front letters (A behind A, and so on). If they're behind
     the wrong card, your printer flips on the other edge: use the `long-edge` back file instead of `short-edge`.
3. **Fronts:** print `output/cards_front.pdf` (8 sheets) on the Avery sheets. Let them dry for 10 minutes.
4. **Backs:** put the sheets back in the tray the way your test showed, then print `output/cards_back_short-edge.pdf`
   (or `cards_back_long-edge.pdf`). The last sheet has two blank slots; those two cards are spares.
5. **Scan a few QR codes with a phone before scratch-coating.** Then put the 2 × 2 in scratch-off over the
   dashed square on each front. The dashed guide is 0.05 in outside the zone, so a sticker that lands inside it covers everything.
6. Snap the cards apart along the perforations.

To try one card first: `python scripts/build_cards.py --proof 15` writes `output/proof_card_15.pdf`.

## Building the box

Print `output/box.pdf` at **Actual size** on **8½ × 11 cardstock** (65–110 lb). Page 3 has step-by-step instructions. In short:

- **Cut** on the solid lines, including the thumb notches on the base.
- **Score** every dashed line with a ruler and a dry ballpoint pen.
  - Pink dashes fold **up** (toward the printed side).
  - Green dash-dot lines fold **inward** (the base's double walls fold over into the tray).
- **Glue** the hatched tabs inside the corners with a glue stick or double-sided tape, and hold each one for 30 seconds.
- The base holds 30 cards (about 0.35 in stacked) with room to spare. The lid slides over the top.

## Updating the website

Prices and hours change. To update a trip:

1. Edit its `web:` section in `data/trips.yaml`: `intro`, `budget`, `best_time`, `bring`, `booking`, `flags`, `sources`.
   Set `checked:` to today's date (YYYY-MM-DD). That date becomes "Details last checked" on the page.
2. Rebuild and check:
   ```bash
   uv venv && uv pip install -r requirements.lock.txt   # first time only
   .venv/bin/python scripts/build_site.py
   .venv/bin/python scripts/verify.py
   ```
3. Publish. GitHub Pages redeploys from `main /docs` within a minute or two:
   ```bash
   git add -A && git commit -m "Update trip details" && git push
   ```
4. Run `.venv/bin/python scripts/verify.py --live` to confirm every QR URL is live.

**Do not change a trip's `token`, `config.yaml → site.base_url` or `trip_path`, or the repository name.**
Those make up the URLs already printed on the cards, and changing any of them breaks the QR codes.
Card-face fields (`front_clue`, `clue_word`, `drive_time`, `seasons`, `expense`, `mobility`) only change the
printed cards if you reprint. Edit them, then run `build_cards.py` and `verify.py`.

### About the link check

`verify.py` checks every outside link. A few sites (Explore Georgia, the City of Montgomery, Callaway and others)
refuse automated requests. Those links are listed as **"check by hand"**, not counted as broken. Each one was
opened in a normal browser on Dec 18, 2026.

## Privacy

- Every page has `noindex, nofollow` and the site has a `robots.txt`. Trip URLs use random tokens, so no one
  will stumble onto them, but anyone with a link can open that page.
- The home address lives only in `private/home.txt` (gitignored). `verify.py` scans every committed file
  and the built site to make sure it never appears. Google Maps links carry only the destination;
  the phone fills in the starting point.
