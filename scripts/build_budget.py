"""Budget spreadsheet for all 30 adventures, built from data/trips.yaml.

  python scripts/build_budget.py        -> output/Wendys_Adventures_Budget.xlsx

Sheets:
  Summary   - required total, checked-optional total, sales tax, grand total
  Required  - every cost a trip can't happen without (tickets, admission, rentals, parking...)
  Optional  - meals, snacks and extras, each with a ✓ dropdown that adds it to the optional total

Each cost is the upper end of the researched range for two people (budget on the safe side).
An item is optional when its budget entry in trips.yaml has `optional: true`.
"""
import datetime as dt

from openpyxl import Workbook
from openpyxl.comments import Comment
from openpyxl.formatting.rule import FormulaRule
from openpyxl.styles import Alignment, Border, Font, PatternFill, Side
from openpyxl.worksheet.datavalidation import DataValidation

from common import ROOT, load_data

OUT = ROOT / "output" / "Wendys_Adventures_Budget.xlsx"
TAX_RATE = 0.08  # Georgia sales tax rate as given by the user

FONT = "Arial"
MONEY = '$#,##0.00;($#,##0.00);"-"'
INK, SOFT = "3F3653", "6F6681"
BERRY, BLUSH, BLUSH_MID = "C2577A", "FBE3E4", "F2BCC3"
MINT, MINT_DEEP = "E2F3EA", "4F8A74"
YELLOW = "FFFF00"
CHECK = "✓"

thin = Side(style="thin", color="DCD7E3")
BORDER = Border(top=thin, bottom=thin, left=thin, right=thin)


def f(bold=False, size=10, color=INK, italic=False):
    return Font(name=FONT, bold=bold, size=size, color=color, italic=italic)


def money_range(lo, hi):
    def m(v):
        return f"${v:,.0f}" if float(v).is_integer() else f"${v:,.2f}"
    return m(hi) if lo == hi else f"{m(lo)}–{m(hi)}"


def title_block(ws, title, subtitle, width_cols):
    ws["A1"] = title
    ws["A1"].font = f(True, 16, BERRY)
    ws["A2"] = subtitle
    ws["A2"].font = f(size=10, color=SOFT, italic=True)
    ws.merge_cells(start_row=2, start_column=1, end_row=2, end_column=width_cols)
    ws["A2"].alignment = Alignment(wrap_text=True, vertical="top")
    ws.row_dimensions[2].height = 30


def header_row(ws, row, headers):
    for i, h in enumerate(headers, 1):
        c = ws.cell(row, i, h)
        c.font = f(True, 10, "FFFFFF")
        c.fill = PatternFill("solid", fgColor=BERRY)
        c.alignment = Alignment(horizontal="center", vertical="center", wrap_text=True)
        c.border = BORDER
    ws.row_dimensions[row].height = 28


def body_cell(ws, row, col, value, fmt=None, input_=False, align=None, wrap=False):
    c = ws.cell(row, col, value)
    c.font = f(color="0000FF" if input_ else INK)
    c.border = BORDER
    if fmt:
        c.number_format = fmt
    c.alignment = Alignment(horizontal=align, vertical="center", wrap_text=wrap)
    return c


def collect():
    data = load_data()
    req, opt = [], []
    for t in sorted(data["trips"], key=lambda t: t["card"]):
        for b in t["web"]["budget"]:
            if b["high"] <= 0:
                continue  # free items don't need money
            row = dict(card=t["card"], trip=t["title"], item=b["label"].replace(" (optional)", ""),
                       range=money_range(b["low"], b["high"]), cost=b["high"], note=b.get("note", ""))
            (opt if b.get("optional") else req).append(row)
    free_trips = sorted({t["card"] for t in data["trips"]} - {r["card"] for r in req})
    checked = dt.date.fromisoformat(data["trips"][0]["web"]["checked"]).strftime("%B %-d, %Y")
    return req, opt, free_trips, checked


def build():
    req, opt, free_trips, checked = collect()
    wb = Workbook()
    summ = wb.active
    summ.title = "Summary"
    wr = wb.create_sheet("Required")
    wo = wb.create_sheet("Optional")
    basis = (f"Costs are for two people, using the top of each researched price range so the budget errs high. "
             f"Prices checked {checked}; gas not included.")

    # ---------- Required ----------
    cols = ["Day", "Trip", "What it's for", "Price range", "Est. cost", "Notes"]
    title_block(wr, "Required costs", "Everything a trip can't happen without: tickets, admission, rentals, parking. " + basis, len(cols))
    header_row(wr, 4, cols)
    r = 5
    for it in req:
        body_cell(wr, r, 1, f"Day {it['card']}", align="center")
        body_cell(wr, r, 2, it["trip"], wrap=True)
        body_cell(wr, r, 3, it["item"], wrap=True)
        body_cell(wr, r, 4, it["range"], align="center")
        body_cell(wr, r, 5, it["cost"], MONEY, input_=True)
        body_cell(wr, r, 6, it["note"], wrap=True).font = f(size=9, color=SOFT)
        r += 1
    req_first, req_last = 5, r - 1
    req_total_row = r
    wr.cell(r, 4, "Required total").font = f(True, 11)
    wr.cell(r, 4).alignment = Alignment(horizontal="right")
    c = wr.cell(r, 5, f"=SUM(E{req_first}:E{req_last})")
    c.font, c.number_format = f(True, 11, BERRY), MONEY
    c.border = Border(top=Side(style="double", color=BERRY))
    r += 2
    wr.cell(r, 1, f"Free trips (no required cost): Day {', Day '.join(map(str, free_trips))}. "
                  "They may still have optional costs; see the Optional tab.").font = f(size=9, color=SOFT, italic=True)
    for col, w in zip("ABCDEF", [8, 38, 30, 14, 12, 40]):
        wr.column_dimensions[col].width = w
    wr.freeze_panes = "A5"

    # ---------- Optional ----------
    cols = ["Day", "Trip", "Optional extra", "Price range", "Est. cost", "Add it?", "Added cost", "Notes"]
    title_block(wo, "Optional costs",
                "Meals, snacks and extras. To add one to your budget, click its cell in the yellow 'Add it?' column "
                f"and pick {CHECK} from the dropdown (or type {CHECK}). Clear the cell to take it back out. " + basis, len(cols))
    wo.row_dimensions[2].height = 44
    header_row(wo, 4, cols)
    dv = DataValidation(type="list", formula1=f'"{CHECK}"', allow_blank=True, showDropDown=False,
                        errorTitle="Just a check mark", error=f"Pick {CHECK} from the list, or leave the cell empty.",
                        promptTitle="Add this?", prompt=f"Pick {CHECK} to add this to the optional total.")
    dv.showErrorMessage = True
    dv.showInputMessage = True
    wo.add_data_validation(dv)
    r = 5
    for it in opt:
        body_cell(wo, r, 1, f"Day {it['card']}", align="center")
        body_cell(wo, r, 2, it["trip"], wrap=True)
        body_cell(wo, r, 3, it["item"], wrap=True)
        body_cell(wo, r, 4, it["range"], align="center")
        body_cell(wo, r, 5, it["cost"], MONEY, input_=True)
        box = body_cell(wo, r, 6, None, align="center")
        box.fill = PatternFill("solid", fgColor=YELLOW)
        box.font = f(True, 14, MINT_DEEP)
        dv.add(box)
        body_cell(wo, r, 7, f'=IF(F{r}="{CHECK}",E{r},0)', MONEY)
        body_cell(wo, r, 8, it["note"], wrap=True).font = f(size=9, color=SOFT)
        r += 1
    o_first, o_last = 5, r - 1
    # highlight checked rows
    wo.conditional_formatting.add(f"A{o_first}:E{o_last}",
                                  FormulaRule(formula=[f'$F{o_first}="{CHECK}"'], fill=PatternFill("solid", fgColor=MINT)))
    wo.conditional_formatting.add(f"G{o_first}:H{o_last}",
                                  FormulaRule(formula=[f'$F{o_first}="{CHECK}"'], fill=PatternFill("solid", fgColor=MINT)))

    def total(row, label, formula, color=BERRY, fmt=MONEY):
        wo.merge_cells(start_row=row, start_column=1, end_row=row, end_column=4)
        wo.cell(row, 1, label).font = f(True, 11)
        wo.cell(row, 1).alignment = Alignment(horizontal="right")
        col = 7 if "checked" in label.lower() or "picked" in label.lower() else 5
        c = wo.cell(row, col, formula)
        c.font, c.number_format = f(True, 11, color), fmt
        return c

    opt_all_row, opt_sel_row, opt_count_row = r, r + 1, r + 2
    total(opt_all_row, "Full optional total (every extra)", f"=SUM(E{o_first}:E{o_last})", INK)
    total(opt_sel_row, f"Optional total (only the {CHECK} picked ones)", f"=SUM(G{o_first}:G{o_last})")
    c = total(opt_count_row, f"Extras picked", f'=COUNTIF(F{o_first}:F{o_last},"{CHECK}")&" of {len(opt)}"', SOFT, "@")
    c.alignment = Alignment(horizontal="right")
    wo.cell(opt_sel_row, 7).border = Border(top=Side(style="double", color=BERRY))
    for col, w in zip("ABCDEFGH", [8, 36, 28, 14, 12, 9, 12, 34]):
        wo.column_dimensions[col].width = w
    wo.freeze_panes = "A5"

    # ---------- Summary ----------
    summ["A1"] = "Wendy's Adventures: budget"
    summ["A1"].font = f(True, 18, BERRY)
    summ["A2"] = basis
    summ["A2"].font = f(size=10, color=SOFT, italic=True)
    summ.merge_cells("A2:C2")
    summ["A2"].alignment = Alignment(wrap_text=True, vertical="top")
    summ.row_dimensions[2].height = 42

    lines = [
        ("Required total", f"=Required!E{req_total_row}", "All tickets, admission, rentals and parking (Required tab).", MONEY, False),
        (f"Optional total ({CHECK} picked)", f"=Optional!G{opt_sel_row}", f"Only the extras with a {CHECK} on the Optional tab.", MONEY, False),
        ("Subtotal", "=B5+B6", "Required + picked optional.", MONEY, False),
        ("Georgia sales tax rate", TAX_RATE, "Rate you gave (8%). Change it here and every total updates.", "0.0%", True),
        ("Sales tax", "=ROUND(B7*B8,2)", "Subtotal × tax rate.", MONEY, False),
        ("GRAND TOTAL", "=B7+B9", "Required + picked optional + sales tax.", MONEY, False),
    ]
    summ["A4"], summ["B4"], summ["C4"] = "", "Amount", "What it includes"
    for col in "ABC":
        summ[f"{col}4"].font = f(True, 10, SOFT)
    for i, (label, val, note, fmt, is_input) in enumerate(lines, start=5):
        a, b, c = summ.cell(i, 1, label), summ.cell(i, 2, val), summ.cell(i, 3, note)
        a.font = f(True, 12)
        b.number_format = fmt
        b.font = f(True, 12, "0000FF" if is_input else ("008000" if str(val).startswith("=Required") or str(val).startswith("=Optional") else INK))
        c.font = f(size=9, color=SOFT)
        for cell in (a, b, c):
            cell.border = BORDER
            cell.alignment = Alignment(vertical="center", wrap_text=cell is c)
        summ.row_dimensions[i].height = 24
        if is_input:
            b.fill = PatternFill("solid", fgColor=YELLOW)
            b.comment = Comment("Georgia sales tax rate as given by the user (8%).", "Budget")
    g = 10
    for col in (1, 2, 3):
        summ.cell(g, col).fill = PatternFill("solid", fgColor=BLUSH)
    summ.cell(g, 1).font = f(True, 14, BERRY)
    summ.cell(g, 2).font = f(True, 14, BERRY)
    summ.row_dimensions[g].height = 30

    summ["A12"] = "For reference"
    summ["A12"].font = f(True, 11, SOFT)
    refs = [("Full optional total (every extra)", f"=Optional!E{opt_all_row}"),
            ("Everything, every extra, with tax", "=ROUND((B5+B13)*(1+B8),2)")]
    for i, (label, val) in enumerate(refs, start=13):
        summ.cell(i, 1, label).font = f(size=10)
        c = summ.cell(i, 2, val)
        c.number_format = MONEY
        c.font = f(size=10, color="008000" if val.startswith("=Optional") else INK)
    summ["A16"] = "How to use"
    summ["A16"].font = f(True, 11, SOFT)
    tips = [f"Go to the Optional tab and pick {CHECK} in the yellow 'Add it?' column for any extra you want to budget for.",
            "The Optional total, Sales tax and GRAND TOTAL here update by themselves.",
            "Blue numbers are typed-in prices or settings you can change; black numbers are calculated; green ones pull from another tab.",
            "Sales tax is applied to the whole subtotal, as requested. Some prices (e.g., the spa's 25% service fee) may already include tax."]
    for i, tip in enumerate(tips, start=17):
        summ.cell(i, 1, "• " + tip).font = f(size=10)
        summ.merge_cells(start_row=i, start_column=1, end_row=i, end_column=3)
        summ.cell(i, 1).alignment = Alignment(wrap_text=True, vertical="top")
        summ.row_dimensions[i].height = 28
    summ.column_dimensions["A"].width = 34
    summ.column_dimensions["B"].width = 16
    summ.column_dimensions["C"].width = 52

    for ws in (summ, wr, wo):
        ws.sheet_view.showGridLines = False
        ws.page_setup.orientation = "landscape" if ws is not summ else "portrait"
        ws.page_setup.fitToWidth = 1
        ws.page_setup.fitToHeight = 0
        ws.sheet_properties.pageSetUpPr.fitToPage = True
    wr.print_title_rows = wo.print_title_rows = "4:4"

    OUT.parent.mkdir(exist_ok=True)
    wb.save(OUT)
    print(f"wrote {OUT}: {len(req)} required items, {len(opt)} optional items, free trips {free_trips}")
    return dict(req_total_row=req_total_row, o_first=o_first, o_last=o_last, req=req, opt=opt)


if __name__ == "__main__":
    build()
