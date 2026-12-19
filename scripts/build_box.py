"""Build the two-piece box dieline: output/box.pdf

Page 1: base (tray with thumb notches)   Page 2: lid   Page 3: assembly instructions

Both pieces are double-walled trays: each outer wall has an inner flap that folds
down inside it, covering the glue tabs and leaving a clean printed interior.
Everything is printed on ONE side; the printed side ends up on the outside of the
walls/lid top and on the inside of the inner flaps.
"""
import math

from reportlab.pdfbase.pdfmetrics import stringWidth
from reportlab.pdfgen import canvas

from common import INCH, ROOT, draw_icon, hexc, load_config, register_fonts

OUT = ROOT / "output" / "box.pdf"
PAGE_W, PAGE_H = 8.5, 11.0

CUT = "#3F3653"
FOLD_UP = "#C2577A"      # dashed: fold walls/tabs up, printed side out
FOLD_IN = "#4F8A74"      # dash-dot: fold inner flaps back over the wall, into the box


def dims(cfg):
    b, card = cfg["box"], cfg["card"]
    t = b["board_thickness"]
    stack = b["card_count"] * (b["card_thickness"] + b["scratch_layer"])
    inner_w = card["height"] + 2 * b["clearance"]   # 4.25 side
    inner_l = card["width"] + 2 * b["clearance"]    # 5.5 side
    base = {
        "floor_w": inner_w + 2 * t, "floor_l": inner_l + 2 * t,  # inner flaps stand on the floor
        "h": b["base_depth"], "t": t, "notch": b["thumb_notch_radius"],
    }
    base_out_w, base_out_l = inner_w + 4 * t, inner_l + 4 * t
    lid_in_w = base_out_w + 2 * b["lid_clearance"]
    lid_in_l = base_out_l + 2 * b["lid_clearance"]
    lid = {"floor_w": lid_in_w + 2 * t, "floor_l": lid_in_l + 2 * t, "h": b["lid_depth"], "t": t, "notch": 0}
    return {"stack": stack, "inner_w": inner_w, "inner_l": inner_l, "base": base, "lid": lid,
            "base_out": (base_out_w, base_out_l), "lid_in": (lid_in_w, lid_in_l)}


class Net:
    """Geometry of one double-walled tray net, centered on the page (inches, origin bottom-left)."""

    def __init__(self, d):
        self.fw, self.fl, self.h, self.t, self.notch = d["floor_w"], d["floor_l"], d["h"], d["t"], d["notch"]
        self.b = self.h - self.t                      # inner flap height
        self.W = self.fw + 2 * (self.h + self.b)
        self.L = self.fl + 2 * (self.h + self.b)
        self.x0 = (PAGE_W - self.fw) / 2
        self.y0 = (PAGE_H - self.fl) / 2 - 0.25        # nudge down to leave room for the heading
        self.x1, self.y1 = self.x0 + self.fw, self.y0 + self.fl
        self.tab_d = self.h - 0.08                     # how far a glue tab reaches along the short wall

    def bbox(self):
        return (self.x0 - self.h - self.b, self.y0 - self.h - self.b,
                self.x1 + self.h + self.b, self.y1 + self.h + self.b)

    def outline(self):
        """Closed cut path around the whole net, as a list of points (clockwise from top-left)."""
        x0, y0, x1, y1, h, b, td = self.x0, self.y0, self.x1, self.y1, self.h, self.b, self.tab_d
        ch = 0.12  # chamfer on inner-flap ends so they fold past each other
        sl = 0.03  # inner flaps are slightly shorter than their wall
        P = []
        # top short wall + inner flap
        P += [(x0 + sl, y1 + h), (x0 + sl + ch, y1 + h + b), (x1 - sl - ch, y1 + h + b), (x1 - sl, y1 + h)]
        # down to the top-right floor corner, then the right wall's top glue tab
        P += [(x1, y1 + h), (x1, y1), (x1 + 0.1, y1 + td), (x1 + h - 0.06, y1 + td), (x1 + h, y1 + 0.04)]
        # right long wall inner flap
        P += [(x1 + h, y1 - sl), (x1 + h + b, y1 - sl - ch), (x1 + h + b, y0 + sl + ch), (x1 + h, y0 + sl)]
        # bottom-right glue tab
        P += [(x1 + h, y0 - 0.04), (x1 + h - 0.06, y0 - td), (x1 + 0.1, y0 - td), (x1, y0), (x1, y0 - h)]
        # bottom short wall + inner flap
        P += [(x1 - sl, y0 - h), (x1 - sl - ch, y0 - h - b), (x0 + sl + ch, y0 - h - b), (x0 + sl, y0 - h)]
        # bottom-left glue tab
        P += [(x0, y0 - h), (x0, y0), (x0 - 0.1, y0 - td), (x0 - h + 0.06, y0 - td), (x0 - h, y0 - 0.04)]
        # left long wall inner flap
        P += [(x0 - h, y0 + sl), (x0 - h - b, y0 + sl + ch), (x0 - h - b, y1 - sl - ch), (x0 - h, y1 - sl)]
        # top-left glue tab
        P += [(x0 - h, y1 + 0.04), (x0 - h + 0.06, y1 + td), (x0 - 0.1, y1 + td), (x0, y1), (x0, y1 + h)]
        return P

    def folds_up(self):
        x0, y0, x1, y1, h = self.x0, self.y0, self.x1, self.y1, self.h
        return [((x0, y0), (x1, y0)), ((x0, y1), (x1, y1)), ((x0, y0), (x0, y1)), ((x1, y0), (x1, y1)),
                # glue-tab folds (tabs hinge off the long walls)
                ((x1, y1), (x1 + h, y1)), ((x1, y0), (x1 + h, y0)),
                ((x0 - h, y1), (x0, y1)), ((x0 - h, y0), (x0, y0))]

    def folds_in(self):
        x0, y0, x1, y1, h = self.x0, self.y0, self.x1, self.y1, self.h
        sl = 0.03
        return [((x0 + sl, y1 + h), (x1 - sl, y1 + h)), ((x0 + sl, y0 - h), (x1 - sl, y0 - h)),
                ((x0 - h, y0 + sl), (x0 - h, y1 - sl)), ((x1 + h, y0 + sl), (x1 + h, y1 - sl))]

    def tabs(self):
        x0, y0, x1, y1, h, td = self.x0, self.y0, self.x1, self.y1, self.h, self.tab_d
        return [[(x1, y1), (x1 + 0.1, y1 + td), (x1 + h - 0.06, y1 + td), (x1 + h, y1 + 0.04), (x1 + h, y1)],
                [(x1, y0), (x1 + 0.1, y0 - td), (x1 + h - 0.06, y0 - td), (x1 + h, y0 - 0.04), (x1 + h, y0)],
                [(x0, y0), (x0 - 0.1, y0 - td), (x0 - h + 0.06, y0 - td), (x0 - h, y0 - 0.04), (x0 - h, y0)],
                [(x0, y1), (x0 - 0.1, y1 + td), (x0 - h + 0.06, y1 + td), (x0 - h, y1 + 0.04), (x0 - h, y1)]]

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
    bleed = 0.06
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
    if piece == "lid":
        # the lid top
        ink = col["ink"]
        c.saveState()
        c.setStrokeColor(hexc(pal["mid"]))
        c.setLineWidth(1.4)
        c.roundRect((net.x0 + 0.22) * INCH, (net.y0 + 0.22) * INCH, (net.fw - 0.44) * INCH, (net.fl - 0.44) * INCH,
                    0.18 * INCH, stroke=1, fill=0)
        c.setStrokeColor(hexc(pal["deep"]))
        c.setLineWidth(0.8)
        c.setDash(2.2, 2.2)
        c.roundRect((net.x0 + 0.32) * INCH, (net.y0 + 0.32) * INCH, (net.fw - 0.64) * INCH, (net.fl - 0.64) * INCH,
                    0.13 * INCH, stroke=1, fill=0)
        c.restoreState()
        draw_icon(c, "holly", col["pine"], fx - 0.3, fy + 1.0, 0.6)
        text(c, fx, fy + 0.45, "Wendy's", fonts["black"], 40, ink, anchor="center")
        text(c, fx, fy - 0.15, "Adventures", fonts["black"], 40, ink, anchor="center")
        text(c, fx, fy - 0.62, "30 LITTLE DAY TRIPS  ·  SCRATCH ONE WHENEVER", fonts["bold"], 7.5,
             pal["deep"], anchor="center", tracking=1.2)
        for i, (nm, clr, sz) in enumerate([("star", pal["deep"], 0.22), ("winter", col["winter"], 0.28),
                                            ("star", col["summer"], 0.22), ("winter", col["winter"], 0.28),
                                            ("star", pal["deep"], 0.22)]):
            draw_icon(c, nm, clr, fx - 1.05 + i * 0.48, fy - 1.25, sz)
        text(c, fx, net.y0 + 0.55, "Merry Christmas  ·  2026", fonts["semibold"], 9, col["ink_soft"], anchor="center")
    else:
        # outside bottom of the base (printed side faces down when assembled)
        draw_icon(c, "holly", col["pine"], fx - 0.2, fy + 0.2, 0.4)
        text(c, fx, fy - 0.15, "Made with love for Wendy", fonts["bold"], 11, col["ink"], anchor="center")
        text(c, fx, fy - 0.38, "Christmas 2026", fonts["semibold"], 9, col["ink_soft"], anchor="center")


def draw_net(c, net, cfg, fonts, piece, d):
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
    poly(c, net.outline(), stroke=CUT, lw=1.0)
    for x, y in net.notches():
        c.saveState()
        c.setFillColor(hexc("#FFFFFF"))
        c.setStrokeColor(hexc(CUT))
        c.setLineWidth(1.0)
        c.circle(x * INCH, y * INCH, net.notch * INCH, stroke=1, fill=1)
        c.restoreState()
        text(c, x, y - 0.03, "cut out", fonts["semibold"], 6.5, CUT, anchor="center")

    # heading + legend
    bx0, by0, bx1, by1 = net.bbox()
    name = "BASE" if piece == "base" else "LID"
    text(c, 0.55, PAGE_H - 0.6, f"Wendy's Adventures box  ·  {name}", fonts["black"], 14, cfg["colors"]["ink"])
    inner = (d["inner_w"], d["inner_l"]) if piece == "base" else d["lid_in"]
    text(c, 0.55, PAGE_H - 0.82,
         f"Inside: {inner[0]:.2f} x {inner[1]:.2f} x {net.h:.2f} in  ·  print at 100% on cardstock  ·  instructions on page 3",
         fonts["semibold"], 8.5, cfg["colors"]["ink_soft"])
    legend(c, fonts, cfg, by0)


def legend(c, fonts, cfg, net_bottom):
    y = min(net_bottom - 0.35, 0.75)
    x = 0.55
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


def instructions(c, cfg, fonts, d):
    col = cfg["colors"]
    ink, soft = col["ink"], col["ink_soft"]
    y = PAGE_H - 0.9
    text(c, 0.8, y, "Putting the box together", fonts["black"], 22, ink)
    y -= 0.35
    text(c, 0.8, y, f"About 20 minutes per piece. The cards stack to about {math.ceil(d['stack'] * 100) / 100:.2f}\" "
                    f"(30 x {cfg['box']['card_thickness']}\" stock + scratch film, estimated).", fonts["semibold"], 9.5, soft)
    steps = [
        ("Print", "Print pages 1 and 2 on letter cardstock (65-110 lb cover / 175-300 gsm) at 100% / Actual size. "
                  "Check that the base is about 7.4\" wide; if it's smaller, scaling is on."),
        ("Cut", "Cut along every solid line, and cut out the two circles on the base (they become thumb notches). "
                "A craft knife and ruler give the cleanest edges."),
        ("Score", "Run an empty ballpoint pen or a butter knife along every dashed line, against a ruler, "
                  "so the folds come out crisp and straight."),
        ("Fold the walls", "Fold the four walls up along the pink dashed lines, printed side out. "
                           "Fold the four grey GLUE tabs inward at the corners."),
        ("Glue the corners", "Glue each tab to the inside of the short wall next to it. Hold for 30 seconds "
                             "(binder clips help). A glue stick or double-sided tape works; liquid glue can warp."),
        ("Fold the inner flaps", "Fold each inner flap down into the box along the green dash-dot line, so it covers "
                                 "the inside of its wall and the tabs. Glue it flat against the wall."),
        ("Repeat for the lid", "Same steps. The lid has no notches and should slide over the base with a little room."),
        ("Fill it", "Put the cards in, scratch side up, and pop the lid on. Merry Christmas, Wendy!"),
    ]
    y -= 0.55
    for i, (head, body) in enumerate(steps, 1):
        c.saveState()
        c.setFillColor(hexc(col["pastels"]["blush"]["bg"]))
        c.setStrokeColor(hexc(col["berry"]))
        c.setLineWidth(1)
        c.circle(1.0 * INCH, (y + 0.05) * INCH, 0.17 * INCH, stroke=1, fill=1)
        c.restoreState()
        text(c, 1.0, y - 0.0, str(i), fonts["black"], 11, ink, anchor="center")
        text(c, 1.35, y + 0.02, head, fonts["black"], 12, ink)
        # wrap body
        from reportlab.lib.utils import simpleSplit
        lines = simpleSplit(body, fonts["semibold"], 10, 6.0 * INCH)
        yy = y - 0.22
        for ln in lines:
            text(c, 1.35, yy, ln, fonts["semibold"], 10, ink)
            yy -= 0.17
        y = yy - 0.22
    # dimensions summary
    b, l = d["base"], d["lid"]
    text(c, 0.8, 1.15, "Sizes used", fonts["black"], 11, ink)
    text(c, 0.8, 0.93, f"Cards 4.25 x 5.5 in  ·  base inside {d['inner_w']:.2f} x {d['inner_l']:.2f} x {b['h']:.2f} in  ·  "
                       f"base outside {d['base_out'][0]:.2f} x {d['base_out'][1]:.2f} in", fonts["semibold"], 9, soft)
    text(c, 0.8, 0.75, f"Lid inside {d['lid_in'][0]:.2f} x {d['lid_in'][1]:.2f} x {l['h']:.2f} in  ·  "
                       f"all set in config.yaml (box section)", fonts["semibold"], 9, soft)


def main():
    cfg, fonts = load_config(), register_fonts()
    d = dims(cfg)
    m = cfg["box"]["page_margin"]
    c = canvas.Canvas(str(OUT), pagesize=(PAGE_W * INCH, PAGE_H * INCH), initialFontName=fonts["regular"])
    c.setTitle("Wendy's Adventures - box dieline")
    for piece in ("base", "lid"):
        net = Net(d[piece])
        bx0, by0, bx1, by1 = net.bbox()
        assert bx0 >= m and by0 >= m and bx1 <= PAGE_W - m and by1 <= PAGE_H - m, f"{piece} net doesn't fit"
        print(f"{piece}: net {bx1 - bx0:.2f} x {by1 - by0:.2f} in, margins "
              f"L{bx0:.2f} R{PAGE_W - bx1:.2f} B{by0:.2f} T{PAGE_H - by1:.2f}")
        draw_net(c, net, cfg, fonts, piece, d)
        c.showPage()
    instructions(c, cfg, fonts, d)
    c.showPage()
    c.save()
    print(f"stack estimate {d['stack']:.3f} in; base inside {d['inner_w']:.3f} x {d['inner_l']:.3f}; "
          f"base outside {d['base_out'][0]:.3f} x {d['base_out'][1]:.3f}; lid inside {d['lid_in'][0]:.3f} x {d['lid_in'][1]:.3f}")
    print("wrote", OUT)


if __name__ == "__main__":
    main()
