# Data change log

Changes made to the original CSV (`bespoke_adventure_cards_avery.csv`) when importing it into
`data/trips.yaml`. `trips.yaml` is now the only source of truth; the CSV is not kept in the repo.

## How drive times were checked (2026-12-18)

- Origin: the home address, stored only in `private/home.txt` (gitignored). The geocoder matched it at street level.
- Router: Valhalla on the FOSSGIS public server (OpenStreetMap data), `auto` costing, free-flow (no traffic).
  OSRM's public server was run as a second opinion; it came out 10–25% slower on every route
  (e.g. 47 mph average to Birmingham), so Valhalla is used. Raw results: `private/drive_report.json`.
- Rule: a listed time is corrected only when it is off by **10 minutes or more**; smaller differences keep the
  original wording. Corrected times are rounded to the nearest 5 minutes.
- Atlanta-area trips (14–17, 19, 20) can run 20–40 min longer in weekday traffic; the website says so.
- Clock icons = drive minutes rounded to the nearest hour (half rounds up), minimum 1.
- Region: under 60 min = Local & Under 1 Hour; 60–119 = 1 to 2 Hours Away; 120–179 = 2 to 3 Hours Away.

## Drive-time corrections

| Card | Trip | Was | Checked (Valhalla) | Now |
|---|---|---|---|---|
| 1 | Columbus RiverWalk Stroll & Coffee | ~25 mins away | 38 min | ~40 mins away |
| 7 | Springer Opera House Live Theatre Show | ~30 mins away | 41 min | ~40 mins away |
| 8 | Sunset Dinner Cruise on Lake Harding | ~30 mins away | 107 min | ~1 hr 45 mins away |
| 10 | Jimmy Carter National Historical Park & Plains Town Walk | ~1 hr 15 mins away | 87 min | ~1 hr 25 mins away |
| 21 | Lane Southern Orchards Peach Tour & Café | ~1 hr 45 mins away | 91 min | ~1 hr 30 mins away |
| 23 | Birmingham Botanical Gardens | ~2 hrs 15 mins away | 170 min | ~2 hrs 50 mins away |

## Region corrections

| Card | Trip | Was | Now | Why |
|---|---|---|---|---|
| 8 | Sunset Dinner Cruise on Lake Harding | Local & Under 1 Hour | 1 to 2 Hours Away | ~1 hr 45 mins drive |
| 21 | Lane Southern Orchards Peach Tour & Café | 2 to 3 Hours Away | 1 to 2 Hours Away | ~1 hr 30 mins drive |
| 22 | Alabama Shakespeare Festival Grounds & Blount Cultural Park | 2 to 3 Hours Away | 1 to 2 Hours Away | ~1 hr 35 mins drive |

## Location and title corrections

| Card | Was | Now | Why |
|---|---|---|---|
| 8 | Sunset Dinner Cruise on Lake Harding (Harris County, GA / Valley, AL) | Harriott II Riverboat Sunset Dinner Cruise (Montgomery, AL) | No dinner cruise operates on Lake Harding (only a small private pontoon guide was found). The nearest real sunset dinner cruise is the City of Montgomery's Harriott II paddle-wheel riverboat on the Alabama River. Drive time, region, setting, clue text and practical notes updated to match. |
| 9 | Spa Day & Thermal Mineral Soak at Callaway Gardens | Spa Day at The Spa at Callaway Gardens | The spa is real (lower level of The Lodge, Pine Mountain) and includes saunas and steam rooms, but it has no thermal mineral soak. Georgia's famous warm springs are in the town of Warm Springs, not at Callaway. Clue text updated. |
| 28 | Dahlonega Winery Tasting Tour (Wolf Mountain or Montaluce) | Wolf Mountain Vineyards Tasting & Terrace Views | A card needs one place to book. Wolf Mountain has the mountain-view terrace the clue describes and takes reservations. |
| 29 | Blue Ridge Scenic Railway (First-Class Climate-Controlled Car) | Blue Ridge Scenic Railway (Climate-Controlled Coach) | The railway has no "first class". Its closed coaches are climate controlled; the Premier Car (18+) runs only on 4-hour rides, which are paused through the end of 2026 after flooding. |

## Other import decisions

- Seasons: `Year-Round` = all four; `A/B` = just those two; `A–B` = every season in the range (Spring–Fall = spring, summer, fall).
- Each trip got a random 8-character URL token (letters/digits with look-alikes removed). Tokens are locked once cards are printed.
- `Original_List_ID` was dropped (not used anywhere).
