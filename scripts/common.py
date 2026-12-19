"""Shared helpers: data/config loading, fonts, colors, icons, QR drawing."""
from functools import lru_cache
from io import StringIO
from pathlib import Path
import re

import segno
import yaml
from reportlab.graphics import renderPDF
from reportlab.graphics.shapes import STATE_DEFAULTS
from reportlab.lib.colors import HexColor
from reportlab.pdfbase import pdfmetrics
from reportlab.pdfbase.ttfonts import TTFont
from svglib.svglib import svg2rlg

ROOT = Path(__file__).resolve().parent.parent
INCH = 72.0

FONTS = {
    "regular": ("Nunito", "Nunito-Regular.ttf"),
    "semibold": ("Nunito-SemiBold", "Nunito-SemiBold.ttf"),
    "bold": ("Nunito-Bold", "Nunito-Bold.ttf"),
    "black": ("Nunito-ExtraBold", "Nunito-ExtraBold.ttf"),
}


def register_fonts():
    for name, file in FONTS.values():
        if name not in pdfmetrics.getRegisteredFontNames():
            pdfmetrics.registerFont(TTFont(name, str(ROOT / "assets" / "fonts" / file)))
    # svglib/renderPDF otherwise sets Helvetica (not embedded) as the drawing's default font
    STATE_DEFAULTS["fontName"] = FONTS["regular"][0]
    return {k: v[0] for k, v in FONTS.items()}


def load_config():
    return yaml.safe_load((ROOT / "config.yaml").read_text())


def load_data():
    return yaml.safe_load((ROOT / "data" / "trips.yaml").read_text())


def trip_url(cfg, trip):
    s = cfg["site"]
    return f"{s['base_url']}{s['trip_path']}{trip['token']}/"


def hexc(value):
    return HexColor(value)


# ---------- icons ----------
ICON_DIR = ROOT / "assets" / "icons"
BASE_STROKE = "#3F3653"


@lru_cache(maxsize=None)
def _icon_svg(name):
    return (ICON_DIR / f"{name}.svg").read_text()


def icon_drawing(name, color, size_in):
    """Return an svglib Drawing of the icon, recolored and scaled to size_in inches square."""
    svg = _icon_svg(name).replace(BASE_STROKE, color)
    d = svg2rlg(StringIO(svg))
    s = size_in * INCH / 24.0
    d.scale(s, s)
    d.width *= s
    d.height *= s
    return d


def draw_icon(c, name, color, x_in, y_in, size_in):
    """Draw icon with its bottom-left at (x_in, y_in) in PDF inches (origin bottom-left)."""
    renderPDF.draw(icon_drawing(name, color, size_in), c, x_in * INCH, y_in * INCH)


def icon_svg_inline(name, css_class=""):
    """SVG markup for the website: same file, stroke follows CSS currentColor."""
    svg = _icon_svg(name).replace(BASE_STROKE, "currentColor")
    svg = re.sub(r'\s(width|height)="24"', "", svg, count=2)
    cls = f"icon {css_class}".strip()
    return svg.replace("<svg ", f'<svg class="{cls}" aria-hidden="true" focusable="false" ', 1)


# ---------- QR ----------
def make_qr(url, error="q"):
    # boost_error=False keeps exactly the level asked for (Q), so the symbol size is predictable.
    return segno.make(url, error=error, micro=False, boost_error=False)


def draw_qr(c, qr, x_in, y_in, size_in, color):
    """Draw the QR symbol (no quiet zone) as vector squares, bottom-left at (x_in, y_in)."""
    matrix = [list(row) for row in qr.matrix]
    n = len(matrix)
    m = size_in * INCH / n
    c.saveState()
    c.setFillColor(hexc(color))
    c.setStrokeColor(hexc(color))
    c.setLineWidth(0)
    top = y_in * INCH + size_in * INCH
    for r, row in enumerate(matrix):
        col = 0
        while col < n:
            if row[col]:
                start = col
                while col < n and row[col]:
                    col += 1
                # merge horizontal runs; tiny overlap avoids hairline gaps in some viewers
                c.rect(x_in * INCH + start * m, top - (r + 1) * m, (col - start) * m + 0.01, m + 0.01,
                       stroke=0, fill=1)
            else:
                col += 1
    c.restoreState()
    return n
