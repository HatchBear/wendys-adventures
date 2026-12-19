"""One-time import: turn the original CSV into data/trips.yaml (the single source of truth).

Kept for provenance only. After the import, edit data/trips.yaml directly and
never re-run this over it (it refuses if trips.yaml already exists).
"""
import csv, secrets, sys
from pathlib import Path
import yaml

ROOT = Path(__file__).resolve().parent.parent
OUT = ROOT / "data" / "trips.yaml"
SEASONS = ["spring", "summer", "fall", "winter"]
ALPHABET = "abcdefghjkmnpqrstuvwxyz23456789"  # no 0/o/1/l/i


def seasons(text):
    t = text.strip().lower().replace("–", "-").replace("—", "-")
    if t == "year-round":
        return list(SEASONS)
    if "-" in t:  # inclusive range, e.g. Spring–Fall
        a, b = (s.strip() for s in t.split("-"))
        i, j = SEASONS.index(a), SEASONS.index(b)
        return SEASONS[i:j + 1] if i <= j else SEASONS[i:] + SEASONS[:j + 1]
    return [s.strip() for s in t.split("/")]


def token():
    return "".join(secrets.choice(ALPHABET) for _ in range(8))


def main(csv_path):
    if OUT.exists():
        sys.exit("data/trips.yaml already exists; edit it directly.")
    trips, used = [], set()
    with open(csv_path, newline="", encoding="utf-8-sig") as f:
        for r in csv.DictReader(f):
            t = token()
            while t in used:
                t = token()
            used.add(t)
            trips.append({
                "card": int(r["Card_Number"]),
                "token": t,
                "title": r["Back_Title"].strip(),
                "location": r["Location"].strip(),
                "region": r["Region"].strip(),
                "drive_time": r["Drive_Time"].strip(),
                "mobility": int(r["Mobility_Level"].split()[-1]),
                "expense": r["Expense_Level"].count("$"),
                "best_season_label": r["Best_Season"].strip(),
                "seasons": seasons(r["Best_Season"]),
                "setting": r["Setting"].strip(),
                "front_clue": r["Front_Clue"].strip(),
                "clue_word": "",
                "why_it_fits": r["Back_Why_It_Fits"].strip(),
                "practical_details": r["Back_Practical_Details"].strip(),
            })
    doc = {"site": {"all_trips_token": token()}, "trips": trips}
    OUT.write_text(yaml.safe_dump(doc, sort_keys=False, allow_unicode=True, width=100))
    print(f"wrote {len(trips)} trips to {OUT}")


if __name__ == "__main__":
    main(sys.argv[1])
