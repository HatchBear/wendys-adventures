"""Build the adventure cards.

  python scripts/build_cards.py --proof 1     # one card, front + back, actual size
  python scripts/build_cards.py               # all cards on Avery 8387 sheets + alignment test

Everything comes from data/trips.yaml and config.yaml.
"""
import argparse
import math
import random

from reportlab.lib.utils import simpleSplit
from reportlab.pdfbase.pdfmetrics import stringWidth
from reportlab.pdfgen import canvas

from common import (INCH, ROOT, draw_icon, draw_qr, hexc, load_config, load_data, make_qr,
                    register_fonts, trip_url)

OUT = ROOT / "output"
PATTERN_SEED = 20261225  # fixed seed: every rebuild assigns the same pattern/color to each card
PATTERNS = ["dots", "stripes", "stars", "snowflakes", "gingham", "waves"]


def card_style(cfg, card_no):
    """Pattern and pastel family for a card, picked at random but repeatably."""
    families = list(cfg["colors"]["pastels"])
    rng = random.Random(PATTERN_SEED)
    # shuffle full cycles so all patterns/colors get used about evenly across the deck
    pats, fams = [], []
    while len(pats) < 40:
        p = PATTERNS[:]; rng.shuffle(p); pats += p
        f = families[:]; rng.shuffle(f); fams += f
    # offset colors against patterns so the same pattern doesn't always get the same color
    return pats[card_no - 1], fams[(card_no * 5 + 2) % len(fams)]


def drive_label(minutes):
    h, m = divmod(int(minutes), 60)
    if not h:
        return f"{m} min"
    return f"{h} hr {m} min" if m else f"{h} hr"


class Card:
    """Draws one card with its top-left corner at (ox, oy_top) in page inches."""

    def __init__(self, c, cfg, fonts, ox, oy_top):
        self.c, self.cfg, self.f = c, cfg, fonts
        self.ox, self.oy_top = ox, oy_top
        self.W, self.H = cfg["card"]["width"], cfg["card"]["height"]
        self.col = cfg["colors"]

    # card coords (inches from card top-left) -> PDF points
    def X(self, x):
        return (self.ox + x) * INCH

    def Y(self, y):
        return (self.oy_top - y) * INCH

    def text(self, x, y, s, font, size, color, anchor="left", tracking=0):
        c = self.c
        c.setFillColor(hexc(color))
        w = stringWidth(s, font, size) + tracking * max(len(s) - 1, 0)
        if anchor == "center":
            x -= w / 2 / INCH
        elif anchor == "right":
            x -= w / INCH
        t = c.beginText(self.X(x), self.Y(y))
        t.setFont(font, size)
        t.setCharSpace(tracking)
        t.textLine(s)
        c.drawText(t)
        return w / INCH

    def icon(self, name, color, x, y_center, size):
        draw_icon(self.c, name, color, self.ox + x, self.oy_top - y_center - size / 2, size)

    def rrect(self, x, y, w, h, r, fill=None, stroke=None, lw=1, dash=None):
        c = self.c
        c.saveState()
        if fill:
            c.setFillColor(hexc(fill))
        if stroke:
            c.setStrokeColor(hexc(stroke))
            c.setLineWidth(lw)
        if dash:
            c.setDash(*dash)
        c.roundRect(self.X(x), self.Y(y + h), w * INCH, h * INCH, r * INCH,
                    stroke=1 if stroke else 0, fill=1 if fill else 0)
        c.restoreState()

    def clip_to_card(self):
        p = self.c.beginPath()
        p.rect(self.X(0), self.Y(self.H), self.W * INCH, self.H * INCH)
        self.c.clipPath(p, stroke=0, fill=0)

    # ------------------------------------------------------------------ front
    def front(self, trip):
        cfg, col, f = self.cfg, self.col, self.f
        pattern, fam = card_style(cfg, trip["card"])
        pal = col["pastels"][fam]
        sm = cfg["card"]["safe_margin"]
        ink, soft, faint = col["ink"], col["ink_soft"], col["ink_faint"]

        # framed cream panel, kept inside the printable area
        self.rrect(sm - 0.04, sm - 0.04, self.W - 2 * (sm - 0.04), self.H - 2 * (sm - 0.04), 0.16,
                   fill=col["paper"], stroke=pal["mid"], lw=1.4)

        L = 0.46  # left text column x
        # header
        self.icon("holly", col["pine"], L - 0.02, 0.50, 0.26)
        self.text(L + 0.30, 0.545, "WENDY'S ADVENTURES", f["bold"], 7.2, soft, tracking=1.6)
        for i, (nm, cl) in enumerate([("star", pal["deep"]), ("winter", col["winter"]), ("star", pal["deep"])]):
            self.icon(nm, cl, self.W - 0.62 - i * 0.24, 0.50 + (0.04 if i == 1 else 0), 0.17 if i != 1 else 0.2)

        # clue
        self.text(L, 0.98, "YOUR CLUE", f["bold"], 7, pal["deep"], tracking=1.4)
        word = trip["clue_word"]
        max_w = (cfg["scratch_zone"]["x"] - cfg["scratch_zone"]["guide_offset"] - 0.2 - L) * INCH
        size = min(34.0, max_w / stringWidth(word, f["black"], 1))
        self.text(L - 0.02, 1.47, word, f["black"], size, ink)

        # little dotted divider
        c = self.c
        c.saveState()
        c.setStrokeColor(hexc(pal["mid"]))
        c.setLineWidth(1.6)
        c.setLineCap(1)
        c.setDash(0.1, 4.2)
        c.line(self.X(L), self.Y(1.72), self.X(2.85), self.Y(1.72))
        c.restoreState()

        # icon rows
        rows_y = [2.06, 2.53, 3.00, 3.47]
        ix, isz, gap = 1.22, 0.27, 0.085
        labels = ["DRIVE", "SEASON", "COST", "EFFORT"]
        for lab, y in zip(labels, rows_y):
            self.text(L, y + 0.035, lab, f["bold"], 6.6, soft, tracking=1.3)

        for i in range(trip["clocks"]):
            self.icon("clock", ink, ix + i * (isz + gap), rows_y[0], isz)
        tx = ix + trip["clocks"] * (isz + gap) + 0.04
        label = drive_label(trip["drive_minutes"])
        room = cfg["scratch_zone"]["x"] - cfg["scratch_zone"]["guide_offset"] - 0.1 - tx
        tsize = min(7.6, room * INCH / stringWidth(label, f["semibold"], 1))
        self.text(tx, rows_y[0] + 0.04, label, f["semibold"], tsize, soft)

        for i, s in enumerate(trip["seasons"]):
            self.icon(s, col[s], ix + i * (isz + gap), rows_y[1], isz)

        for i in range(4):
            self.icon("coin", ink if i < trip["expense"] else faint, ix + i * (isz + gap), rows_y[2], isz)

        for i in range(trip["mobility"]):
            self.icon("shoe", ink, ix + i * (isz + gap), rows_y[3], isz)
        pace = {1: "easy pace", 2: "a little more walking"}[trip["mobility"]]
        self.text(ix + trip["mobility"] * (isz + gap) + 0.04, rows_y[3] + 0.04, pace, f["semibold"], 7.6, soft)

        # scratch zone: guide, white window, QR, title
        z = cfg["scratch_zone"]
        zx, zy, zw, zh, zr = z["x"], z["y"], z["width"], z["height"], z["corner_radius"]
        g = z["guide_offset"]
        self.rrect(zx - g, zy - g, zw + 2 * g, zh + 2 * g, zr + g, stroke=pal["deep"], lw=0.8, dash=(2.2, 2.2))
        self.rrect(zx, zy, zw, zh, zr, fill="#FFFFFF")
        self.text(zx + zw / 2, zy + zh + g + 0.2, "scratch to reveal", f["bold"], 8, pal["deep"],
                  anchor="center", tracking=0.6)

        url = trip_url(cfg, trip)
        qr = make_qr(url, cfg["qr"]["error"])
        qs = cfg["qr"]["size"]
        assert qs >= cfg["qr"]["module_size_min"]
        n = len(list(qr.matrix))
        quiet = 4 * qs / n
        pad = z["inner_padding"]
        qx = zx + (zw - qs) / 2
        qy_top = zy + pad + quiet
        draw_qr(self.c, qr, self.ox + qx, self.oy_top - qy_top - qs, qs, col["qr"])

        # title fills the space under the QR's quiet zone
        t_top = qy_top + qs + quiet
        t_bottom = zy + zh - pad
        avail_w = (zw - 2 * pad) * INCH
        for size in (9.5, 9, 8.5, 8, 7.5, 7):
            lead = size * 1.18
            lines = simpleSplit(trip["title"], f["bold"], size, avail_w)
            if len(lines) * lead <= (t_bottom - t_top) * INCH:
                break
        block = len(lines) * lead / INCH
        y = t_top + ((t_bottom - t_top) - block) / 2 + size * 0.95 / INCH
        for ln in lines:
            self.text(zx + zw / 2, y, ln, f["bold"], size, ink, anchor="center")
            y += lead / INCH
        return {"url": url, "qr_version": qr.version, "qr_error": qr.error, "qr_modules": n,
                "module_in": qs / n, "title_size": size, "title_lines": len(lines)}

    # ------------------------------------------------------------------ back
    def back(self, card_no):
        cfg, col, f = self.cfg, self.col, self.f
        pattern, fam = card_style(cfg, card_no)
        pal = col["pastels"][fam]
        c = self.c
        # Pattern sits inside the same inset rounded panel as the front: inkjets leave the
        # sheet edge unprinted, so a full bleed would show uneven white strips.
        ins = cfg["card"]["safe_margin"] - 0.04
        c.saveState()
        p = c.beginPath()
        p.roundRect(self.X(ins), self.Y(self.H - ins), (self.W - 2 * ins) * INCH,
                    (self.H - 2 * ins) * INCH, 0.16 * INCH)
        c.clipPath(p, stroke=0, fill=0)
        c.setFillColor(hexc(pal["bg"]))
        c.rect(self.X(0), self.Y(self.H), self.W * INCH, self.H * INCH, stroke=0, fill=1)
        getattr(self, f"_pat_{pattern}")(pal)
        c.restoreState()

        # center medallion with the number
        cx, cy, r = self.W / 2, self.H / 2, 0.78
        c.setFillColor(hexc(col["paper"]))
        c.setStrokeColor(hexc(pal["deep"]))
        c.setLineWidth(1.4)
        c.circle(self.X(cx), self.Y(cy), r * INCH, stroke=1, fill=1)
        c.setDash(0.1, 3.6)
        c.setLineCap(1)
        c.setStrokeColor(hexc(pal["mid"]))
        c.setLineWidth(1.6)
        c.circle(self.X(cx), self.Y(cy), (r - 0.09) * INCH, stroke=1, fill=0)
        c.setDash()
        self.text(cx, cy - 0.30, "ADVENTURE", f["bold"], 7, pal["deep"], anchor="center", tracking=1.5)
        self.text(cx, cy + 0.22, f"{card_no:02d}", f["black"], 38, col["ink"], anchor="center")
        self.icon("holly", col["pine"], cx - 0.13, cy + 0.47, 0.26)

    # patterns: all drawn in the family's mid tone over its bg tone
    def _pat_dots(self, pal):
        c = self.c
        c.setFillColor(hexc(pal["mid"]))
        s = 0.34
        for j in range(int(self.H / s) + 2):
            for i in range(int(self.W / s) + 2):
                x = i * s + (s / 2 if j % 2 else 0)
                c.circle(self.X(x), self.Y(j * s), 0.055 * INCH, stroke=0, fill=1)

    def _pat_stripes(self, pal):
        c = self.c
        c.setStrokeColor(hexc(pal["mid"]))
        c.setLineWidth(0.11 * INCH)
        s = 0.34
        k = -self.H
        while k < self.W + self.H:
            c.line(self.X(k), self.Y(0), self.X(k + self.H), self.Y(self.H))
            k += s

    def _scatter(self, pal, name, size, color):
        rng = random.Random(7)
        s = 0.62
        for j in range(int(self.H / s) + 2):
            for i in range(int(self.W / s) + 2):
                x = i * s + (s / 2 if j % 2 else 0) + rng.uniform(-0.06, 0.06)
                y = j * s + rng.uniform(-0.06, 0.06)
                self.icon(name, color, x - size / 2, y, size)

    def _pat_stars(self, pal):
        self._scatter(pal, "star", 0.2, pal["mid"])

    def _pat_snowflakes(self, pal):
        self._scatter(pal, "winter", 0.24, pal["mid"])

    def _pat_gingham(self, pal):
        c = self.c
        c.saveState()
        c.setFillColor(hexc(pal["mid"]))
        c.setFillAlpha(0.55)
        s = 0.3
        for i in range(int(self.W / s) + 2):
            if i % 2 == 0:
                c.rect(self.X(i * s), self.Y(self.H + 0.1), s * INCH, (self.H + 0.2) * INCH, stroke=0, fill=1)
        for j in range(int(self.H / s) + 2):
            if j % 2 == 0:
                c.rect(self.X(-0.1), self.Y(j * s + s), (self.W + 0.2) * INCH, s * INCH, stroke=0, fill=1)
        c.restoreState()

    def _pat_waves(self, pal):
        c = self.c
        c.setStrokeColor(hexc(pal["mid"]))
        c.setLineWidth(1.8)
        c.setLineCap(1)
        s, amp, wl = 0.3, 0.06, 0.5
        y = 0.1
        while y < self.H + 0.2:
            p = c.beginPath()
            x = -0.1
            p.moveTo(self.X(x), self.Y(y))
            while x < self.W + 0.2:
                x += 0.05
                p.lineTo(self.X(x), self.Y(y + amp * math.sin(2 * math.pi * x / wl)))
            c.drawPath(p, stroke=1, fill=0)
            y += s


def proof(card_no):
    cfg, data, fonts = load_config(), load_data(), register_fonts()
    trip = next(t for t in data["trips"] if t["card"] == card_no)
    W, H = cfg["card"]["width"], cfg["card"]["height"]
    path = OUT / f"proof_card_{card_no:02d}.pdf"
    c = canvas.Canvas(str(path), pagesize=(W * INCH, H * INCH), initialFontName=fonts["regular"])
    c.setTitle(f"Proof card {card_no}")
    info = Card(c, cfg, fonts, 0, H).front(trip)
    c.showPage()
    Card(c, cfg, fonts, 0, H).back(card_no)
    c.showPage()
    c.save()
    print(path, info)
    return path, info


# ---------------------------------------------------------------------- sheets
def sheet_order():
    """Card number for every slot on every sheet, in reading order; None = spare slot."""
    cfg, data = load_config(), load_data()
    per = cfg["sheet"]["rows"] * cfg["sheet"]["cols"]
    nums = [t["card"] for t in sorted(data["trips"], key=lambda t: t["card"])]
    nums += [None] * (-len(nums) % per)
    return nums


def slot_origin(cfg, col, row):
    """Top-left of a slot, in page inches measured from the page's bottom-left (PDF space)."""
    return col * cfg["card"]["width"], cfg["sheet"]["height"] - row * cfg["card"]["height"]


def back_slot(cfg, col, row, flip):
    """Where a card's back must print so it lands behind its front after flipping the sheet.

    short: flip over the short (8.5") edge, left<->right; backs stay upright.
    long:  flip over the long (11") edge, top<->bottom; backs print rotated 180 so they read upright.
    """
    if flip == "short":
        return cfg["sheet"]["cols"] - 1 - col, row, False
    return col, cfg["sheet"]["rows"] - 1 - row, True


def new_sheet_canvas(path, cfg, fonts, title):
    c = canvas.Canvas(str(path), pagesize=(cfg["sheet"]["width"] * INCH, cfg["sheet"]["height"] * INCH),
                      initialFontName=fonts["regular"])
    c.setTitle(title)
    c.setAuthor("Wendy's Adventures")
    return c


def draw_rotated_card(c, cfg, fonts, ox, oy_top, rotate, fn):
    W, H = cfg["card"]["width"], cfg["card"]["height"]
    c.saveState()
    if rotate:
        cx, cy = (ox + W / 2) * INCH, (oy_top - H / 2) * INCH
        c.translate(cx, cy)
        c.rotate(180)
        c.translate(-cx, -cy)
    fn(Card(c, cfg, fonts, ox, oy_top))
    c.restoreState()


def build_all():
    cfg, data, fonts = load_config(), load_data(), register_fonts()
    trips = {t["card"]: t for t in data["trips"]}
    order = sheet_order()
    cols, rows = cfg["sheet"]["cols"], cfg["sheet"]["rows"]
    per = cols * rows
    sheets = [order[i:i + per] for i in range(0, len(order), per)]
    report = []

    c = new_sheet_canvas(OUT / "cards_front.pdf", cfg, fonts, "Wendy's Adventures - card fronts (Avery 8387)")
    for sheet in sheets:
        for i, num in enumerate(sheet):
            if num is None:
                continue
            col, row = i % cols, i // cols
            ox, oy = slot_origin(cfg, col, row)
            report.append((num, Card(c, cfg, fonts, ox, oy).front(trips[num])))
        c.showPage()
    c.save()

    for flip in ("short", "long"):
        c = new_sheet_canvas(OUT / f"cards_back_{flip}-edge.pdf", cfg, fonts,
                             f"Wendy's Adventures - card backs, flip on {flip} edge (Avery 8387)")
        for sheet in sheets:
            for i, num in enumerate(sheet):
                if num is None:
                    continue
                bc, br, rot = back_slot(cfg, i % cols, i // cols, flip)
                ox, oy = slot_origin(cfg, bc, br)
                draw_rotated_card(c, cfg, fonts, ox, oy, rot, lambda card, n=num: card.back(n))
            c.showPage()
        c.save()

    alignment_test(cfg, fonts)
    for num, info in report:
        print(f"card {num:>2}: QR v{info['qr_version']}-{info['qr_error']} {info['qr_modules']} modules "
              f"({info['module_in'] * 25.4:.2f} mm), title {info['title_size']}pt x{info['title_lines']}")
    print("wrote cards_front.pdf, cards_back_short-edge.pdf, cards_back_long-edge.pdf, alignment_test.pdf")


def alignment_test(cfg, fonts):
    """Page 1 = front test, page 2 = back test. Print on plain paper first."""
    W, H = cfg["card"]["width"], cfg["card"]["height"]
    cols, rows = cfg["sheet"]["cols"], cfg["sheet"]["rows"]
    col = cfg["colors"]
    sm = cfg["card"]["safe_margin"]
    z = cfg["scratch_zone"]
    letters = "ABCD"
    c = new_sheet_canvas(OUT / "alignment_test.pdf", cfg, fonts, "Wendy's Adventures - alignment test")

    def card_guides(card, label, sub):
        cc = card.c
        # card edge (where the perforation should be) as short corner ticks
        cc.saveState()
        cc.setStrokeColor(hexc(col["ink"]))
        cc.setLineWidth(0.6)
        for (x, y, dx, dy) in [(0, 0, 1, 1), (W, 0, -1, 1), (0, H, 1, -1), (W, H, -1, -1)]:
            cc.line(card.X(x + dx * 0.25), card.Y(y), card.X(x + dx * 0.6), card.Y(y))
            cc.line(card.X(x), card.Y(y + dy * 0.25), card.X(x), card.Y(y + dy * 0.6))
        # safe area
        card.rrect(sm - 0.04, sm - 0.04, W - 2 * (sm - 0.04), H - 2 * (sm - 0.04), 0.16,
                   stroke=col["ink_soft"], lw=0.6, dash=(3, 3))
        # center crosshair
        cc.setStrokeColor(hexc(col["berry"]))
        cc.setLineWidth(0.8)
        cc.line(card.X(W / 2 - 0.3), card.Y(H / 2), card.X(W / 2 + 0.3), card.Y(H / 2))
        cc.line(card.X(W / 2), card.Y(H / 2 - 0.3), card.X(W / 2), card.Y(H / 2 + 0.3))
        cc.circle(card.X(W / 2), card.Y(H / 2), 0.12 * INCH, stroke=1, fill=0)
        cc.restoreState()
        card.text(1.55, 2.95, label, fonts["black"], 40, col["ink"], anchor="center")
        card.text(0.45, 3.55, sub, fonts["semibold"], 7.5, col["ink_soft"])

    # page 1: front test
    for i in range(cols * rows):
        cl, rw = i % cols, i // cols
        ox, oy = slot_origin(cfg, cl, rw)
        card = Card(c, cfg, fonts, ox, oy)

        def front_guides(card=card, i=i):
            card_guides(card, letters[i], "FRONT - safe area (dashed), card corners (ticks)")
            card.rrect(z["x"], z["y"], z["width"], z["height"], z["corner_radius"],
                       stroke=col["pine"], lw=0.8)
            card.text(z["x"] + z["width"] / 2, z["y"] + z["height"] / 2 + 0.04, "scratch zone",
                      fonts["bold"], 8, col["pine"], anchor="center")
        front_guides()
    # 1-inch scale square, inside card A's safe area, away from everything else
    a = Card(c, cfg, fonts, *slot_origin(cfg, 0, 0))
    a.rrect(0.45, 0.42, 1.0, 1.0, 0, stroke=col["ink"], lw=0.8)
    a.text(0.95, 0.98, "1 inch", fonts["bold"], 8, col["ink"], anchor="center")
    a.text(0.45, 1.62, "Measure: this square must be exactly 1\" x 1\".", fonts["semibold"], 7.5, col["ink"])
    a.text(0.45, 1.76, "Print at 100% / Actual size (no 'fit to page').", fonts["semibold"], 7.5, col["ink"])
    b = Card(c, cfg, fonts, *slot_origin(cfg, 1, 0))
    b.text(W - 0.45, 0.62, "TOP EDGE ^  mark this edge with a pencil arrow", fonts["bold"], 7.5, col["berry"],
           anchor="right")
    c.showPage()

    # page 2: back test, laid out for a short-edge flip (left<->right, upright)
    for i in range(cols * rows):
        bc, br, rot = back_slot(cfg, i % cols, i // cols, "short")
        ox, oy = slot_origin(cfg, bc, br)
        draw_rotated_card(c, cfg, fonts, ox, oy, rot,
                          lambda card, i=i: card_guides(card, letters[i], "BACK - must land on the back of the same-letter card, upright; crosshairs should line up"))
    c.showPage()
    c.save()


if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("--proof", type=int, help="build a single proof card")
    a = ap.parse_args()
    if a.proof:
        proof(a.proof)
    else:
        build_all()
