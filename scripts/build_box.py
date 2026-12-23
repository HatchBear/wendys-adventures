"""Build the two-piece box that holds the 30 single cards: output/box.pdf

Page 1: base (tray with finger notches)   Page 2: lid   Last page: assembly instructions

If the box settings ever make a piece too big for one letter page, that piece is split into
overlapping pages with alignment marks and a map, and output/box_large_format.pdf is also made
(one piece per 18 x 24 in sheet, for a print shop).

Both pieces are double-walled trays: each outer wall has an inner flap that folds
down inside it, covering the glue tabs and leaving a clean printed interior.
Everything is printed on ONE side; the printed side ends up on the outside of the
walls/lid top and on the inside of the inner flaps.
"""
import math

from reportlab.pdfbase.pdfmetrics import stringWidth
from reportlab.pdfgen import canvas

from common import INCH, ROOT, draw_icon, hexc, load_config, load_data, register_fonts

OUT = ROOT / "output" / "box.pdf"
OUT_LARGE = ROOT / "output" / "box_large_format.pdf"
PAGE_W, PAGE_H = 8.5, 11.0
# printable window on each letter tile page (x0, y0, x1, y1): header above, legend below
WIN = (0.3, 0.75, 8.2, 9.95)
SINGLE_PAD = 0.05  # blank paper around a net that fits on one page

CUT = "#3F3653"
FOLD_UP = "#C2577A"      # dashed: fold walls/tabs up, printed side out
FOLD_IN = "#4F8A74"      # dash-dot: fold inner flaps back over the wall, into the box


def dims(cfg):
    b, card = cfg["box"], cfg["card"]
    t = b["paper_thickness"]
    n_cards = len(load_data()["trips"])
    stack = n_cards * (b["card_thickness"] + b["scratch_layer"])
    inner_w = card["height"] + 2 * b["finger_room"]   # 4.25 side
    inner_l = card["width"] + 2 * b["finger_room"]    # 5.5 side
    base = {
        "floor_w": inner_w + 2 * t, "floor_l": inner_l + 2 * t,  # inner flaps stand on the floor
        "h": b["base_depth"], "t": t, "notch": b["thumb_notch_radius"],
    }
    slack = {k: b[k] for k in ("inner_flap", "flap_end_gap", "flap_chamfer", "tab_gap", "art_bleed")}
    base.update(slack)
    # outside of the base at its thickest point, the corners: wall + glue tab + inner flap on each side
    base_out_w, base_out_l = inner_w + 6 * t, inner_l + 6 * t
    lid_in_w = base_out_w + 2 * b["lid_clearance"]
    lid_in_l = base_out_l + 2 * b["lid_clearance"]
    lid = {"floor_w": lid_in_w + 2 * t, "floor_l": lid_in_l + 2 * t, "h": b["lid_depth"], "t": t, "notch": 0,
           **{**slack, "inner_flap": b["lid_inner_flap"]}}
    return {"stack": stack, "n_cards": n_cards, "inner_w": inner_w, "inner_l": inner_l, "base": base, "lid": lid,
            "base_out": (base_out_w, base_out_l), "lid_in": (lid_in_w, lid_in_l)}


class Net:
    """Geometry of one double-walled tray net on its own virtual sheet (inches, origin bottom-left)."""

    def __init__(self, d, pad):
        self.fw, self.fl, self.h, self.t, self.notch = d["floor_w"], d["floor_l"], d["h"], d["t"], d["notch"]
        self.b = min(d["inner_flap"], self.h - self.t)  # inner flap height (stops short of the floor)
        self.sl, self.ch, self.tg = d["flap_end_gap"], d["flap_chamfer"], d["tab_gap"]
        self.bleed = d["art_bleed"]
        self.W = self.fw + 2 * (self.h + self.b)
        self.L = self.fl + 2 * (self.h + self.b)
        self.pad = pad
        self.sheet_w, self.sheet_h = self.W + 2 * pad, self.L + 2 * pad   # the piece's own "virtual sheet"
        self.x0 = pad + self.h + self.b
        self.y0 = pad + self.h + self.b
        self.x1, self.y1 = self.x0 + self.fw, self.y0 + self.fl
        self.tab_d = self.h - self.tg                  # how far a glue tab reaches along the short wall

    def bbox(self):
        return (self.x0 - self.h - self.b, self.y0 - self.h - self.b,
                self.x1 + self.h + self.b, self.y1 + self.h + self.b)

    def outline(self):
        """Closed cut path around the whole net, as a list of points (clockwise from top-left)."""
        x0, y0, x1, y1, h, b = self.x0, self.y0, self.x1, self.y1, self.h, self.b
        ch, sl = self.ch, self.sl   # chamfer on inner-flap ends; inner flaps shorter than their wall
        P = []
        # top short wall + inner flap
        P += [(x0 + sl, y1 + h), (x0 + sl + ch, y1 + h + b), (x1 - sl - ch, y1 + h + b), (x1 - sl, y1 + h)]
        # down to the top-right floor corner, then the right wall's top glue tab
        T = self.tabs()
        P += [(x1, y1 + h)] + T[0][:4]
        # right long wall inner flap
        P += [(x1 + h, y1 - sl), (x1 + h + b, y1 - sl - ch), (x1 + h + b, y0 + sl + ch), (x1 + h, y0 + sl)]
        # bottom-right glue tab
        P += T[1][3::-1] + [(x1, y0 - h)]
        # bottom short wall + inner flap
        P += [(x1 - sl, y0 - h), (x1 - sl - ch, y0 - h - b), (x0 + sl + ch, y0 - h - b), (x0 + sl, y0 - h)]
        # bottom-left glue tab
        P += [(x0, y0 - h)] + T[2][:4]
        # left long wall inner flap
        P += [(x0 - h, y0 + sl), (x0 - h - b, y0 + sl + ch), (x0 - h - b, y1 - sl - ch), (x0 - h, y1 - sl)]
        # top-left glue tab
        P += T[3][3::-1] + [(x0, y1 + h)]
        return P

    def folds_up(self):
        x0, y0, x1, y1, h = self.x0, self.y0, self.x1, self.y1, self.h
        return [((x0, y0), (x1, y0)), ((x0, y1), (x1, y1)), ((x0, y0), (x0, y1)), ((x1, y0), (x1, y1)),
                # glue-tab folds (tabs hinge off the long walls)
                ((x1, y1), (x1 + h, y1)), ((x1, y0), (x1 + h, y0)),
                ((x0 - h, y1), (x0, y1)), ((x0 - h, y0), (x0, y0))]

    def folds_in(self):
        x0, y0, x1, y1, h = self.x0, self.y0, self.x1, self.y1, self.h
        sl = self.sl
        return [((x0 + sl, y1 + h), (x1 - sl, y1 + h)), ((x0 + sl, y0 - h), (x1 - sl, y0 - h)),
                ((x0 - h, y0 + sl), (x0 - h, y1 - sl)), ((x1 + h, y0 + sl), (x1 + h, y1 - sl))]

    def tabs(self):
        x0, y0, x1, y1, h, td, g = self.x0, self.y0, self.x1, self.y1, self.h, self.tab_d, self.tg
        e = g / 2   # tab stays clear of the next wall's fold
        return [[(x1, y1), (x1 + g, y1 + td), (x1 + h - g, y1 + td), (x1 + h, y1 + e), (x1 + h, y1)],
                [(x1, y0), (x1 + g, y0 - td), (x1 + h - g, y0 - td), (x1 + h, y0 - e), (x1 + h, y0)],
                [(x0, y0), (x0 - g, y0 - td), (x0 - h + g, y0 - td), (x0 - h, y0 - e), (x0 - h, y0)],
                [(x0, y1), (x0 - g, y1 + td), (x0 - h + g, y1 + td), (x0 - h, y1 + e), (x0 - h, y1)]]

    def notches(self):
        if not self.notch:
            return []
        ym = (self.y0 + self.y1) / 2
        return [(self.x0 - self.h, ym), (self.x1 + self.h, ym)]


def poly(c, pts, stroke=None, fill=None, lw=1.0, dash=None):
    p = c.beginPath()
    p.moveTo(pts[0][0] * INCH, pts[0][1] * INCH)
    for x, y in pts[1:]:
        p.lineTo(x * INCH, y * INCH)
    p.close()
    c.saveState()
    if stroke:
        c.setStrokeColor(hexc(stroke))
        c.setLineWidth(lw)
    if fill:
        c.setFillColor(hexc(fill))
    if dash:
        c.setDash(list(dash), 0) if dash != (1, 0) else c.setDash()
    c.drawPath(p, stroke=1 if stroke else 0, fill=1 if fill else 0)
    c.restoreState()


def line(c, a, b, color, lw, dash, gaps=()):
    """Line a->b, skipping any circle (cx, cy, r) in gaps (used where a notch crosses a fold)."""
    (ax, ay), (bx, by) = a, b
    segs = [(0.0, 1.0)]
    for cx, cy, r in gaps:
        # param interval where the segment is inside the circle (axis-aligned lines only)
        if abs(ax - bx) < 1e-9 and abs(ax - cx) < r:
            half = math.sqrt(r * r - (ax - cx) ** 2)
            lo, hi = (cy - half - ay) / (by - ay), (cy + half - ay) / (by - ay)
        elif abs(ay - by) < 1e-9 and abs(ay - cy) < r:
            half = math.sqrt(r * r - (ay - cy) ** 2)
            lo, hi = (cx - half - ax) / (bx - ax), (cx + half - ax) / (bx - ax)
        else:
            continue
        lo, hi = sorted((lo, hi))
        segs = [s for seg in segs for s in ((seg[0], min(seg[1], lo)), (max(seg[0], hi), seg[1])) if s[1] > s[0]]
    c.saveState()
    c.setStrokeColor(hexc(color))
    c.setLineWidth(lw)
    c.setDash(list(dash), 0)
    for s0, s1 in segs:
        c.line((ax + (bx - ax) * s0) * INCH, (ay + (by - ay) * s0) * INCH,
               (ax + (bx - ax) * s1) * INCH, (ay + (by - ay) * s1) * INCH)
    c.restoreState()


def text(c, x, y, s, font, size, color, anchor="left", tracking=0.0, angle=0):
    w = stringWidth(s, font, size) + tracking * max(len(s) - 1, 0)
    c.saveState()
    c.translate(x * INCH, y * INCH)
    c.rotate(angle)
    off = {"left": 0, "center": -w / 2, "right": -w}[anchor]
    t = c.beginText(off, 0)
    t.setFont(font, size)
    t.setCharSpace(tracking)
    t.setFillColor(hexc(color))
    t.textLine(s)
    c.drawText(t)
    c.restoreState()


def dots(c, x0, y0, x1, y1, color, s=0.3, r=0.045):
    c.saveState()
    c.setFillColor(hexc(color))
    j = 0
    y = y0
    while y < y1 + s:
        x = x0 + (s / 2 if j % 2 else 0)
        while x < x1 + s:
            c.circle(x * INCH, y * INCH, r * INCH, stroke=0, fill=1)
            x += s
        y += s
        j += 1
    c.restoreState()


def stripes(c, x0, y0, x1, y1, color, s=0.28, w=0.09):
    c.saveState()
    c.setStrokeColor(hexc(color))
    c.setLineWidth(w * INCH)
    k = x0 - (y1 - y0)
    while k < x1:
        c.line(k * INCH, y0 * INCH, (k + (y1 - y0)) * INCH, y1 * INCH)
        k += s
    c.restoreState()


def decorate(c, net, cfg, fonts, piece):
    col = cfg["colors"]
    pal = col["pastels"]["mint" if piece == "base" else "blush"]
    bx0, by0, bx1, by1 = net.bbox()
    bleed = net.bleed
    # clip all artwork to the net outline grown a little (bleed), so cutting slightly outside the line is safe
    c.saveState()
    p = c.beginPath()
    pts = net.outline()
    cx, cy = (net.x0 + net.x1) / 2, (net.y0 + net.y1) / 2

    def grow(pt):
        dx, dy = pt[0] - cx, pt[1] - cy
        return pt[0] + (bleed if dx > 0 else -bleed), pt[1] + (bleed if dy > 0 else -bleed)
    g = [grow(q) for q in pts]
    p.moveTo(g[0][0] * INCH, g[0][1] * INCH)
    for x, y in g[1:]:
        p.lineTo(x * INCH, y * INCH)
    p.close()
    c.clipPath(p, stroke=0, fill=0)
    c.setFillColor(hexc(pal["bg"]))
    c.rect((bx0 - 0.2) * INCH, (by0 - 0.2) * INCH, (bx1 - bx0 + 0.4) * INCH, (by1 - by0 + 0.4) * INCH,
           stroke=0, fill=1)
    if piece == "base":
        dots(c, bx0 - 0.2, by0 - 0.2, bx1 + 0.2, by1 + 0.2, pal["mid"])
    else:
        stripes(c, bx0 - 0.2, by0 - 0.2, bx1 + 0.2, by1 + 0.2, pal["mid"])
    # floor / top panel: plain cream
    c.setFillColor(hexc(col["paper"]))
    c.rect(net.x0 * INCH, net.y0 * INCH, net.fw * INCH, net.fl * INCH, stroke=0, fill=1)
    c.restoreState()

    fx, fy = (net.x0 + net.x1) / 2, (net.y0 + net.y1) / 2
    k = min(net.fw / 4.5, net.fl / 5.8)   # artwork was designed for a 4.5 x 5.8 in top; scale to fit
    if piece == "lid":
        # the lid top
        ink = col["ink"]
        c.saveState()
        c.setStrokeColor(hexc(pal["mid"]))
        c.setLineWidth(1.4 * k)
        i1, i2 = 0.22 * k, 0.32 * k
        c.roundRect((net.x0 + i1) * INCH, (net.y0 + i1) * INCH, (net.fw - 2 * i1) * INCH, (net.fl - 2 * i1) * INCH,
                    0.18 * k * INCH, stroke=1, fill=0)
        c.setStrokeColor(hexc(pal["deep"]))
        c.setLineWidth(0.8 * k)
        c.setDash(2.2 * k, 2.2 * k)
        c.roundRect((net.x0 + i2) * INCH, (net.y0 + i2) * INCH, (net.fw - 2 * i2) * INCH, (net.fl - 2 * i2) * INCH,
                    0.13 * k * INCH, stroke=1, fill=0)
        c.restoreState()
        draw_icon(c, "holly", col["pine"], fx - 0.3 * k, fy + 1.0 * k, 0.6 * k)
        text(c, fx, fy + 0.45 * k, "Wendy's", fonts["black"], 40 * k, ink, anchor="center")
        text(c, fx, fy - 0.15 * k, "Adventures", fonts["black"], 40 * k, ink, anchor="center")
        text(c, fx, fy - 0.62 * k, "30 LITTLE DAY TRIPS  ·  SCRATCH ONE WHENEVER", fonts["bold"], 7.5 * k,
             pal["deep"], anchor="center", tracking=1.2 * k)
        for i, (nm, clr, sz) in enumerate([("star", pal["deep"], 0.22), ("winter", col["winter"], 0.28),
                                            ("star", col["summer"], 0.22), ("winter", col["winter"], 0.28),
                                            ("star", pal["deep"], 0.22)]):
            draw_icon(c, nm, clr, fx + (-1.05 + i * 0.48) * k, fy - 1.25 * k, sz * k)
        text(c, fx, net.y0 + 0.55 * k, "Merry Christmas  ·  2026", fonts["semibold"], 9 * k, col["ink_soft"],
             anchor="center")
    else:
        # outside bottom of the base (printed side faces down when assembled)
        draw_icon(c, "holly", col["pine"], fx - 0.2 * k, fy + 0.2 * k, 0.4 * k)
        text(c, fx, fy - 0.15 * k, "Made with love for Wendy", fonts["bold"], 11 * k, col["ink"], anchor="center")
        text(c, fx, fy - 0.38 * k, "Christmas 2026", fonts["semibold"], 9 * k, col["ink_soft"], anchor="center")


def draw_net(c, net, cfg, fonts, piece):
    decorate(c, net, cfg, fonts, piece)
    gaps = [(x, y, net.notch) for x, y in net.notches()]
    # glue tabs: hatched
    for tab in net.tabs():
        poly(c, tab, fill="#FFFFFF")
        c.saveState()
        p = c.beginPath()
        p.moveTo(tab[0][0] * INCH, tab[0][1] * INCH)
        for x, y in tab[1:]:
            p.lineTo(x * INCH, y * INCH)
        p.close()
        c.clipPath(p, stroke=0, fill=0)
        c.setStrokeColor(hexc("#B9B2C6"))
        c.setLineWidth(0.6)
        xs = min(q[0] for q in tab) - 1
        ys = min(q[1] for q in tab)
        for k in range(40):
            c.line((xs + k * 0.08) * INCH, ys * INCH, (xs + k * 0.08 + 1) * INCH, (ys + 1) * INCH)
        c.restoreState()
        tx = sum(q[0] for q in tab[:4]) / 4
        ty = sum(q[1] for q in tab[:4]) / 4
        text(c, tx, ty - 0.03, "GLUE", fonts["bold"], 6, CUT, anchor="center", tracking=0.8)
    for a, b in net.folds_up():
        line(c, a, b, FOLD_UP, 0.9, (4, 3), gaps)
    for a, b in net.folds_in():
        line(c, a, b, FOLD_IN, 0.9, (6, 2, 1, 2), gaps)
    # cut lines on top
    poly(c, net.outline(), stroke=CUT, lw=1.3)
    for x, y in net.notches():
        c.saveState()
        c.setFillColor(hexc("#FFFFFF"))
        c.setStrokeColor(hexc(CUT))
        c.setLineWidth(1.0)
        c.circle(x * INCH, y * INCH, net.notch * INCH, stroke=1, fill=1)
        c.restoreState()
        text(c, x, y - 0.03, "cut out", fonts["semibold"], 6.5, CUT, anchor="center")



def legend(c, fonts, cfg, x=0.55, y=0.3):
    items = [("cut", CUT, (1, 0)), ("fold up (printed side out)", FOLD_UP, (4, 3)),
             ("fold inner flap down into the box", FOLD_IN, (6, 2, 1, 2))]
    for label, color, dash in items:
        c.saveState()
        c.setStrokeColor(hexc(color))
        c.setLineWidth(1)
        c.setDash(list(dash), 0) if dash != (1, 0) else c.setDash()
        c.line(x * INCH, (y + 0.035) * INCH, (x + 0.45) * INCH, (y + 0.035) * INCH)
        c.restoreState()
        text(c, x + 0.53, y, label, fonts["semibold"], 8, cfg["colors"]["ink"])
        x += 0.6 + stringWidth(label, fonts["semibold"], 8) / INCH + 0.3
    poly(c, [(x, y - 0.02), (x + 0.3, y - 0.02), (x + 0.3, y + 0.1), (x, y + 0.1)], stroke="#B9B2C6", lw=0.6)
    text(c, x + 0.38, y, "glue", fonts["semibold"], 8, cfg["colors"]["ink"])


def tile_grid(net, ov):
    """How a piece's virtual sheet is split over letter pages (rows counted from the top)."""
    ww, wh = WIN[2] - WIN[0], WIN[3] - WIN[1]
    cols = rows = 1
    while cols * ww - (cols - 1) * ov < net.sheet_w:
        cols += 1
    while rows * wh - (rows - 1) * ov < net.sheet_h:
        rows += 1
    cw, ch = cols * ww - (cols - 1) * ov, rows * wh - (rows - 1) * ov
    g = {"cols": cols, "rows": rows, "ww": ww, "wh": wh, "ov": ov, "cw": cw, "ch": ch,
         "ox": (cw - net.sheet_w) / 2, "oy": (ch - net.sheet_h) / 2}
    # alignment marks (virtual coords) in the blank pad, centred in every overlap strip
    marks = []
    for col in range(cols - 1):
        vx = (col + 1) * (ww - ov) + ov / 2 - g["ox"]
        marks += [(vx, net.pad / 2), (vx, net.sheet_h - net.pad / 2)]
    for row in range(rows - 1):
        vy = ch - (row * (wh - ov) + wh) + ov / 2 - g["oy"]
        marks += [(net.pad / 2, vy), (net.sheet_w - net.pad / 2, vy)]
    g["marks"] = marks
    return g


def reg_mark(c, x, y, r=0.1):
    c.saveState()
    c.setStrokeColor(hexc(CUT))
    c.setLineWidth(0.5)
    c.circle(x * INCH, y * INCH, r * INCH, stroke=1, fill=0)
    c.line((x - 1.6 * r) * INCH, y * INCH, (x + 1.6 * r) * INCH, y * INCH)
    c.line(x * INCH, (y - 1.6 * r) * INCH, x * INCH, (y + 1.6 * r) * INCH)
    c.restoreState()


def edge_line(c, a, b, color, dash):
    c.saveState()
    c.setStrokeColor(hexc(color))
    c.setLineWidth(0.8)
    c.setDash(list(dash), 0)
    c.line(a[0] * INCH, a[1] * INCH, b[0] * INCH, b[1] * INCH)
    c.restoreState()


def one_inch_bar(c, fonts, cfg, x, y):
    c.saveState()
    c.setStrokeColor(hexc(cfg["colors"]["ink"]))
    c.setLineWidth(1.2)
    c.line(x * INCH, y * INCH, (x + 1) * INCH, y * INCH)
    for xx in (x, x + 1):
        c.line(xx * INCH, (y - 0.06) * INCH, xx * INCH, (y + 0.06) * INCH)
    c.restoreState()
    text(c, x + 1.08, y - 0.03, "= 1 inch", fonts["bold"], 7.5, cfg["colors"]["ink"])


def mini_map(c, fonts, cfg, g, here, first_no):
    cw, chh = 0.26, 0.32
    x0 = WIN[2] - g["cols"] * cw
    ytop = PAGE_H - 0.3
    for r in range(g["rows"]):
        for col in range(g["cols"]):
            x, y = x0 + col * cw, ytop - (r + 1) * chh
            on = (col, r) == here
            c.saveState()
            c.setStrokeColor(hexc(cfg["colors"]["ink"]))
            c.setFillColor(hexc(cfg["colors"]["berry"] if on else "#FFFFFF"))
            c.setLineWidth(0.6)
            c.rect(x * INCH, y * INCH, cw * INCH, chh * INCH, stroke=1, fill=1)
            c.restoreState()
            text(c, x + cw / 2, y + chh / 2 - 0.04, str(first_no + r * g["cols"] + col), fonts["black"], 8,
                 "#FFFFFF" if on else cfg["colors"]["ink"], anchor="center")
    text(c, x0 - 0.08, ytop - 0.15, "how the", fonts["semibold"], 6.5, cfg["colors"]["ink_soft"], anchor="right")
    text(c, x0 - 0.08, ytop - 0.27, "pages fit", fonts["semibold"], 6.5, cfg["colors"]["ink_soft"], anchor="right")


def tile_pages(c, net, cfg, fonts, piece, d, first_no):
    """Draw one letter page per tile. Returns the number of pages drawn."""
    g = tile_grid(net, cfg["box"]["tile_overlap"])
    ov, n = g["ov"], g["cols"] * g["rows"]
    name = "BASE" if piece == "base" else "LID"
    ink, soft, faint = cfg["colors"]["ink"], cfg["colors"]["ink_soft"], "#8A8199"
    for r in range(g["rows"]):
        for col in range(g["cols"]):
            no = first_no + r * g["cols"] + col
            cx0 = col * (g["ww"] - ov)
            cy0 = g["ch"] - (r * (g["wh"] - ov) + g["wh"])
            dx, dy = g["ox"] - cx0 + WIN[0], g["oy"] - cy0 + WIN[1]
            c.saveState()
            p = c.beginPath()
            p.rect(WIN[0] * INCH, WIN[1] * INCH, (WIN[2] - WIN[0]) * INCH, (WIN[3] - WIN[1]) * INCH)
            c.clipPath(p, stroke=0, fill=0)
            c.translate(dx * INCH, dy * INCH)
            c.doForm(piece)
            for mx, my in g["marks"]:
                reg_mark(c, mx, my)
            c.restoreState()
            # joining guides
            if col < g["cols"] - 1:
                edge_line(c, (WIN[2] - ov, WIN[1]), (WIN[2] - ov, WIN[3]), faint, (3, 3))
                text(c, WIN[2] + 0.2, (WIN[1] + WIN[3]) / 2, f"OVERLAP  ·  page {no + 1} goes on top of this strip",
                     fonts["bold"], 7, soft, anchor="center", tracking=0.5, angle=90)
            if r < g["rows"] - 1:
                edge_line(c, (WIN[0], WIN[1] + ov), (WIN[2], WIN[1] + ov), faint, (3, 3))
                text(c, WIN[2], WIN[1] - 0.19, f"OVERLAP  ·  page {no + g['cols']} goes on top of this strip",
                     fonts["bold"], 7, soft, anchor="right", tracking=0.5)
            if col > 0:
                edge_line(c, (WIN[0], WIN[1]), (WIN[0], WIN[3]), ink, (1, 2))
                text(c, WIN[0] - 0.13, (WIN[1] + WIN[3]) / 2, f"TRIM on this dotted line, then lay it over page {no - 1}",
                     fonts["bold"], 7, ink, anchor="center", tracking=0.5, angle=90)
            if r > 0:
                edge_line(c, (WIN[0], WIN[3]), (WIN[2], WIN[3]), ink, (1, 2))
                text(c, WIN[0], WIN[3] + 0.07, f"TRIM on this dotted line, then lay it over page {no - g['cols']}",
                     fonts["bold"], 7, ink, tracking=0.5)
            # header + footer
            part = f"  ·  page {no - first_no + 1} of {n}" if n > 1 else ""
            text(c, 0.55, PAGE_H - 0.55, f"Wendy's Adventures box  ·  {name}{part}", fonts["black"], 13, ink)
            text(c, 0.55, PAGE_H - 0.75, "Regular letter paper  ·  print at 100% / Actual size  ·  check:",
                 fonts["semibold"], 8, soft)
            one_inch_bar(c, fonts, cfg, 3.85, PAGE_H - 0.72)
            hint = ("Match the + marks and lines when you glue pages together. Instructions on the last page."
                    if n > 1 else "Instructions on the last page.")
            text(c, 0.55, PAGE_H - 0.92, hint, fonts["semibold"], 8, soft)
            if n > 1:
                mini_map(c, fonts, cfg, g, (col, r), first_no)
            text(c, 8.15, 0.12, f"page {no}", fonts["semibold"], 7, soft, anchor="right")
            legend(c, fonts, cfg, x=0.55, y=0.3)
            c.showPage()
    return n


def define_forms(c, nets, cfg, fonts):
    for piece, net in nets.items():
        c.beginForm(piece, 0, 0, net.sheet_w * INCH, net.sheet_h * INCH)
        draw_net(c, net, cfg, fonts, piece)
        c.endForm()


def frac(x):
    """0.375 -> 3/8 (nearest 1/16), for instructions a person reads with a ruler."""
    n = round(x * 16)
    whole, rest = divmod(n, 16)
    g = math.gcd(rest, 16)
    part = f"{rest // g}/{16 // g}" if rest else ""
    return f"{whole} {part}".strip() if whole else (part or "0")


def instructions(c, cfg, fonts, d, pages):
    col = cfg["colors"]
    ink, soft = col["ink"], col["ink_soft"]
    from reportlab.lib.utils import simpleSplit
    y = PAGE_H - 0.85
    text(c, 0.8, y, "Putting the box together", fonts["black"], 22, ink)
    y -= 0.33
    intro = (f"Holds the {d['n_cards']} cards (5.5 x 4.25 in, about {math.ceil(d['stack'] * 100) / 100:.2f}\" stacked) "
             f"with {frac(cfg['box']['finger_room'])}\" of room on every side. "
             "Made for building by hand: nothing needs to be exact.")
    for k, ln in enumerate(simpleSplit(intro, fonts["semibold"], 9.5, 6.9 * INCH)):
        if k:
            y -= 0.16
        text(c, 0.8, y, ln, fonts["semibold"], 9.5, soft)
    pb, pl = pages["base"], pages["lid"]
    split = pb + pl > 2
    if split:
        print_step = (f"Print pages 1-{pb + pl} on regular letter paper at 100% / Actual size (turn off \"Fit to page\"). "
                      f"The 1-inch bar at the top of each page should measure exactly 1 inch. Pages 1-{pb} are the base, "
                      f"{pb + 1}-{pb + pl} the lid. No-glue option: have a print shop print box_large_format.pdf "
                      f"(18 x 24 in, one sheet per piece) and skip step 2.")
    else:
        print_step = ("Print pages 1 and 2 on regular letter paper at 100% / Actual size (turn off \"Fit to page\"). "
                      "The 1-inch bar at the top of each page should measure exactly 1 inch. Page 1 is the base, "
                      "page 2 the lid.")
    steps = [
        ("Print", print_step),
        ("Join the pages", "Lay each piece's pages out like the little map in the top corner. Where a page says TRIM, "
                           "cut off the white margin on that dotted line, lay it over its neighbour's OVERLAP strip so "
                           "the lines and + marks match, and glue-stick it down flat. Join the top pair and the bottom "
                           "pair first, then join the two halves."),
        ("Cut", "Cut along every solid line, including the two circles on the base (they become finger notches). "
                "The colour runs past the lines, so a wobbly cut still looks fine."),
        ("Score", "Run an empty ballpoint pen along every dashed line against a ruler, so the folds come out crisp."),
        ("Fold the walls", "Fold the four walls up along the pink dashed lines, printed side out. "
                           "Fold the four GLUE tabs inward at the corners."),
        ("Glue the corners", "Glue each tab to the inside of the wall next to it and hold for 30 seconds "
                             "(binder clips help). Use a glue stick or double-sided tape; liquid glue wrinkles paper."),
        ("Fold the inner flaps", "Fold each inner flap down into the box along the green dash-dot line and glue it "
                                 "flat against its wall. The flaps stop short of the floor on purpose, so they never "
                                 "need to fit exactly. Doubling the rim makes a paper box much sturdier."),
        ("Lid, then fill it", "Make the lid the same way. It is cut "
                              f"{frac(cfg['box']['lid_clearance'])}\" bigger than the base on every side, so it drops "
                              "on loosely even if a fold is a little off. Slide the cards in, clue side up. "
                              "Merry Christmas, Wendy!"),
    ]
    if not split:
        steps = [st for st in steps if st[0] != "Join the pages"]
    y -= 0.5
    for i, (head, body) in enumerate(steps, 1):
        c.saveState()
        c.setFillColor(hexc(col["pastels"]["blush"]["bg"]))
        c.setStrokeColor(hexc(col["berry"]))
        c.setLineWidth(1)
        c.circle(1.0 * INCH, (y + 0.05) * INCH, 0.17 * INCH, stroke=1, fill=1)
        c.restoreState()
        text(c, 1.0, y, str(i), fonts["black"], 11, ink, anchor="center")
        text(c, 1.35, y + 0.02, head, fonts["black"], 12, ink)
        yy = y - 0.21
        for ln in simpleSplit(body, fonts["semibold"], 9.5, 6.3 * INCH):
            text(c, 1.35, yy, ln, fonts["semibold"], 9.5, ink)
            yy -= 0.16
        y = yy - 0.2
    # sturdiness tip
    tip = ("Regular paper makes a soft box. For a firmer one, cut two pieces of cereal-box cardboard to the size "
           "of a card (4.25 x 5.5 in) and glue one flat inside the base floor and one inside the lid top. "
           "Heavier 24-32 lb paper also helps.")
    lines = simpleSplit(tip, fonts["semibold"], 9, 6.3 * INCH)
    h = 0.3 + 0.15 * len(lines)
    top = y + 0.05
    assert top - h > 1.25, "instructions overflow the page"
    c.saveState()
    c.setFillColor(hexc(col["pastels"]["mint"]["bg"]))
    c.setStrokeColor(hexc(col["pine"]))
    c.roundRect(0.8 * INCH, (top - h) * INCH, 6.9 * INCH, h * INCH, 0.1 * INCH, stroke=1, fill=1)
    c.restoreState()
    text(c, 1.0, top - 0.22, "Want it sturdier? (optional)", fonts["black"], 10, ink)
    yy = top - 0.4
    for ln in lines:
        text(c, 1.0, yy, ln, fonts["semibold"], 9, ink)
        yy -= 0.15
    # dimensions summary
    b, l = d["base"], d["lid"]
    text(c, 0.8, 1.0, "Sizes used", fonts["black"], 11, ink)
    text(c, 0.8, 0.8, f"Cards 5.5 x 4.25 in  ·  base inside {d['inner_l']:.2f} x {d['inner_w']:.2f} x {b['h']:.2f} in  ·  "
                      f"base outside {d['base_out'][1]:.2f} x {d['base_out'][0]:.2f} in", fonts["semibold"], 9, soft)
    text(c, 0.8, 0.62, f"Lid inside {d['lid_in'][1]:.2f} x {d['lid_in'][0]:.2f} x {l['h']:.2f} in  ·  "
                       f"all set in config.yaml (box section)", fonts["semibold"], 9, soft)


def large_format(cfg, fonts, nets, d):
    lw, lh = cfg["box"]["large_format"]
    c = canvas.Canvas(str(OUT_LARGE), pagesize=(lw * INCH, lh * INCH), initialFontName=fonts["regular"])
    c.setTitle("Wendy's Adventures - box (large format)")
    define_forms(c, nets, cfg, fonts)
    for piece, net in nets.items():
        ox, oy = (lw - net.sheet_w) / 2, (lh - net.sheet_h) / 2 - 0.2
        assert ox >= 0.4 and oy >= 0.7 and oy + net.sheet_h <= lh - 0.9, f"{piece} doesn't fit {lw}x{lh}"
        c.saveState()
        c.translate(ox * INCH, oy * INCH)
        c.doForm(piece)
        c.restoreState()
        name = "BASE" if piece == "base" else "LID"
        text(c, 0.7, lh - 0.7, f"Wendy's Adventures box  ·  {name}", fonts["black"], 18, cfg["colors"]["ink"])
        text(c, 0.7, lh - 0.98, f"Print at 100% / Actual size on {lw} x {lh} in paper  ·  check:",
             fonts["semibold"], 10, cfg["colors"]["ink_soft"])
        one_inch_bar(c, fonts, cfg, 5.0, lh - 0.95)
        text(c, 0.7, lh - 1.22, "Assembly: steps 3-8 in box.pdf (no joining needed).", fonts["semibold"], 10,
             cfg["colors"]["ink_soft"])
        legend(c, fonts, cfg, x=0.7, y=0.45)
        c.showPage()
    c.save()
    print("wrote", OUT_LARGE)


def main():
    cfg, fonts = load_config(), register_fonts()
    d = dims(cfg)
    nets = {}
    for piece in ("base", "lid"):
        net = Net(d[piece], SINGLE_PAD)
        if net.sheet_w > WIN[2] - WIN[0] or net.sheet_h > WIN[3] - WIN[1]:
            net = Net(d[piece], cfg["box"]["piece_pad"])   # needs splitting: room for joining marks
        nets[piece] = net
    c = canvas.Canvas(str(OUT), pagesize=(PAGE_W * INCH, PAGE_H * INCH), initialFontName=fonts["regular"])
    c.setTitle("Wendy's Adventures - box dieline")
    define_forms(c, nets, cfg, fonts)
    pages, first = {}, 1
    for piece, net in nets.items():
        g = tile_grid(net, cfg["box"]["tile_overlap"])
        print(f"{piece}: net {net.W:.2f} x {net.L:.2f} in on {g['cols']} x {g['rows']} letter pages "
              f"(covers {g['cw']:.2f} x {g['ch']:.2f})")
        pages[piece] = tile_pages(c, net, cfg, fonts, piece, d, first)
        first += pages[piece]
    instructions(c, cfg, fonts, d, pages)
    c.showPage()
    c.save()
    print(f"stack estimate {d['stack']:.3f} in for {d['n_cards']} cards; base inside {d['inner_l']:.3f} x "
          f"{d['inner_w']:.3f}; base outside {d['base_out'][1]:.3f} x {d['base_out'][0]:.3f}; "
          f"lid inside {d['lid_in'][1]:.3f} x {d['lid_in'][0]:.3f}")
    print("wrote", OUT)
    if sum(pages.values()) > 2:
        large_format(cfg, fonts, nets, d)
    elif OUT_LARGE.exists():
        OUT_LARGE.unlink()   # everything fits on letter pages; no print-shop version needed
        print("removed", OUT_LARGE)


if __name__ == "__main__":
    main()
