# Every City, Every Year

5,700 years of urbanization in one scrubbable map, 3700 BC to AD 2026. Open `index.html` in any browser — it's fully self-contained (no network, no dependencies).

2,704 cities with recorded populations ignite, grow, and fall on a dark world map. Play the timeline or scrub it; hover/click any city for its full population history; drag to pan, scroll to zoom.

**The fall rule:** once a city has peaked above 100,000, it goes dark (crimson implosion, "X falls" caption for major cities) the moment it drops back below — Rome falls around AD 500 and Western Europe goes dark until the early modern era. Where a record stops mid-decline, population is estimated by exponential decay (50-year half-life, marked "estimated" on hover). Fallen cities re-ignite if the record recovers.

**The rising bar:** from 1800 the display threshold sweeps up to 1,000,000 (complete by 1830), and from 1900 up to 5,000,000 (complete by 1930) — each era's map shows only its giants. By 1840 there are three lights on Earth (London, Beijing, Paris); through the 1930s–40s only four cities qualify; by 2026 there are 48. Dot size/color renormalize against the current threshold, so a 1M city in 1850 — or a 5M city today — glows exactly like a 100k city did in antiquity. The "people in recorded cities" total and the timeline curve still count every recorded city.

**The modern layer (1950–2026):** UN World Urbanization Prospects 2018 urban *agglomeration* figures — metro areas, the way people actually talk about city size. 831 cities matched to their historical records (everything from 1950 on is replaced with the UN lineage); 1,029 agglomerations absent from the historical sources (Shenzhen, Ho Chi Minh City, …) are added with UN coordinates. The 83 largest cities are then re-anchored to the **UN WUP 2025 revision** estimates (as tabulated on [Wikipedia's List of largest cities](https://en.wikipedia.org/wiki/List_of_largest_cities)) via a geometric ramp from 1950 — the 2025 revision redrew agglomeration boundaries, which is why Jakarta jumps to 41.9M (#1), Dhaka 36.6M, Tokyo 33.4M. The demo's 2026 leaderboard follows that list. Cities not in the UN data extrapolate their last recorded growth rate (0–2%/yr, marked "estimated").

Note: three ×10 data-entry errors in the historical source (Philadelphia 1914, Algiers 1925, Delhi 1375) and one impossible value (Montevideo 2000 = 13.3M, more than all of Uruguay) are repaired in `build_data.py`. WUP↔historical matching uses name aliases plus a deliberately tight 0.2° proximity radius (Shenzhen sits 0.27° from Hong Kong and they are very much not the same city).

## Data

- Antiquity–1950: Tertius Chandler, *Four Thousand Years of Urban Growth* + George Modelski, *World Cities*, as digitized and geocoded by [Reba, Reitsma & Seto (2016), *Scientific Data*](https://www.nature.com/articles/sdata201634) (CC BY 4.0, via FigShare).
- 1950–2026: [UN World Urbanization Prospects 2018](https://population.un.org/wup/), File 22, urban agglomerations ≥300k (CC BY 3.0 IGO) — `wup_annual.csv`.
- Land outlines: Natural Earth 110m (public domain).

## Rebuilding

`index.html` is generated from `template.html` + the processed data:

```sh
python3 build_data.py     # CSVs -> cities.json + land.json
python3 -c "
html = open('template.html').read()
html = html.replace('__CITIES__', open('cities.json').read()).replace('__LAND__', open('land.json').read())
open('index.html','w').write(html)"
```

Processing notes (see `build_data.py`):
- The three source datasets are merged by name + proximity.
- Populations between recorded years are log-linearly interpolated; record gaps longer than 500 years are treated as separate "lives" of a city (so Baghdad's lone 1800 BC data point doesn't glow through Roman times).
- The AD 2000 snapshot counts city-proper while Chandler's 1950–75 figures count metro areas, so series are held flat rather than showing an artifact collapse (Tokyo stays 23M, not 23M→8M).
