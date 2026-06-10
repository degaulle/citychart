#!/usr/bin/env python3
"""Merge Reba/Reitsma/Seto historical city population CSVs into compact JSON,
plus simplified Natural Earth land polygons, for the single-file demo."""
import csv, json, math, re

def parse_year(col):
    m = re.match(r'(BC|AD)_(\d+)$', col)
    if not m: return None
    y = int(m.group(2))
    return -y if m.group(1) == 'BC' else y

def load(path):
    rows = []
    with open(path, encoding='latin-1') as f:
        r = csv.reader(f)
        header = next(r)
        years = [(i, parse_year(c)) for i, c in enumerate(header)]
        years = [(i, y) for i, y in years if y is not None]
        for row in r:
            if len(row) < 6 or not row[0].strip(): continue
            try:
                lat, lon = float(row[3]), float(row[4])
            except ValueError:
                continue
            series = []
            for i, y in years:
                if i < len(row) and row[i].strip():
                    try:
                        p = float(row[i].replace(',', ''))
                    except ValueError:
                        continue
                    if p > 0: series.append((y, int(p)))
            if series:
                other = row[1].strip().strip(',').strip()
                # drop mojibake from the latin-1 source
                if any(ord(ch) > 127 for ch in other): other = ''
                rows.append({'name': row[0].strip(), 'other': other, 'country': row[2].strip(),
                             'lat': lat, 'lon': lon, 'series': series})
    return rows

chandler = load('chandlerV2.csv')
ancient  = load('modelskiAncientV2.csv')
modern   = load('modelskiModernV2.csv')
print(f"chandler={len(chandler)} ancient={len(ancient)} modern={len(modern)}")

def norm(s):
    return re.sub(r'[^a-z]', '', s.lower())

# Merge: start with chandler, fold in ancient + modern by name match or proximity
cities = {}
def key_candidates(c):
    return norm(c['name'])

for c in chandler:
    k = key_candidates(c)
    if k in cities:  # duplicate name; disambiguate by country
        k = k + '|' + norm(c['country'])
    cities[k] = c

def find_match(c):
    k = norm(c['name'])
    if k in cities:
        m = cities[k]
        if abs(m['lat']-c['lat']) < 1.5 and abs(m['lon']-c['lon']) < 1.5:
            return m
    # proximity search
    best, bd = None, 0.35
    for m in cities.values():
        d = max(abs(m['lat']-c['lat']), abs(m['lon']-c['lon']))
        if d < bd: best, bd = m, d
    return best

added = 0
for src in (ancient, modern):
    for c in src:
        m = find_match(c)
        # The modern AD2000 snapshot may only extend cities that were still
        # recorded in the modern era — gluing it onto a Bronze Age site (Ao,
        # Kish) fabricates a city that "survived" 3,000 years.
        if src is modern and m and max(y for y, _ in m['series']) < 1700:
            m = None
        if m:
            have = {y for y, _ in m['series']}
            for y, p in c['series']:
                if y not in have:
                    m['series'].append((y, p))
        else:
            k = norm(c['name']) + '#' + norm(c['country'])
            cities[k] = c
            added += 1
print(f"added new from ancient/modern: {added}, total {len(cities)}")

# Explicit source errata. modelskiModernV2 lists Montevideo AD 2000 as
# 13,303,000 — all of Uruguay was 3.3M people; the city was ~1.33M.
ERRATA = {('montevideo', 2000, 13303000): 1330300}

# ---- modern layer: UN World Urbanization Prospects 2018 (File 22) ----
# Urban agglomeration populations, 1950-2035, consistent UN lineage.
# For matched cities this replaces everything from 1950 on (fixing the
# city-proper vs metro mismatch of the Modelski AD 2000 snapshot).
WUP_YEARS = {1950, 1955, 1960, 1965, 1970, 1975, 1980, 1985, 1990, 1995,
             2000, 2005, 2010, 2015, 2020, 2025, 2030}

def load_wup(path):
    rows = list(csv.reader(open(path, encoding='utf-8', errors='replace')))
    hi = next(i for i, r in enumerate(rows) if 'Urban Agglomeration' in r)
    hdr = rows[hi]
    iName, iCtry = hdr.index('Urban Agglomeration'), hdr.index('Country or area')
    iLat, iLon = hdr.index('Latitude'), hdr.index('Longitude')
    ycols = [(j, int(h.strip())) for j, h in enumerate(hdr)
             if h.strip().isdigit() and int(h.strip()) in WUP_YEARS]
    out = []
    for r in rows[hi + 1:]:
        if len(r) <= iLon or not r[iName].strip(): continue
        try:
            lat, lon = float(r[iLat]), float(r[iLon])
        except ValueError:
            continue
        ser = []
        for j, y in ycols:
            if j < len(r):
                v = r[j].replace(' ', '').replace(',', '')
                if v:
                    try: ser.append((y, int(round(float(v) * 1000))))
                    except ValueError: pass
        if ser:
            out.append({'name': r[iName].strip(), 'country': r[iCtry].strip(),
                        'lat': lat, 'lon': lon, 'series': ser})
    return out

def merge_wup(cities, wup):
    wup.sort(key=lambda w: -w['series'][-1][1])     # biggest claims its match first
    matched = added = 0
    for w in wup:
        aliases = {norm(p) for p in re.split(r'[()]', w['name']) if norm(p)}
        best, bd = None, 1e9
        for c in cities.values():
            if c.get('wup'): continue               # already claimed
            d = max(abs(c['lat'] - w['lat']), abs(c['lon'] - w['lon']))
            cnames = {norm(c['name'])} | ({norm(c.get('other', ''))} - {''})
            if cnames & aliases and d < 1.5: best, bd = c, 0; break
            if d < bd: best, bd = c, d
        # proximity-only matches need a tight radius — Shenzhen sits 0.27 deg
        # from Hong Kong and they are very much not the same city — and must
        # be modern-era cities (the Ao lesson: never revive a Bronze Age site
        # as a modern agglomeration)
        if best is not None and bd >= 0.2:
            best = None
        if best is not None and bd > 0 and max(y for y, _ in best['series']) < 1800:
            best = None
        wname = w['name'].split('(')[0].strip()
        if best is not None:
            best['series'] = [p for p in best['series'] if p[0] < 1950] + list(w['series'])
            best['country'] = w['country']
            if norm(wname) != norm(best['name']) and not best.get('other'):
                best['other'] = wname
            best['wup'] = True
            matched += 1
        else:
            cities['wup#' + norm(w['name']) + '#' + norm(w['country'])] = {
                'name': wname, 'other': '', 'country': w['country'],
                'lat': w['lat'], 'lon': w['lon'], 'series': list(w['series']), 'wup': True}
            added += 1
    print(f"WUP: matched {matched}, added {added} new agglomerations")

def fix_decimal_typos(s):
    """Repair x10 data-entry errors (e.g. Philadelphia AD_1914 = 17,600,000).
    Only interior points >= 1M that are >4x BOTH neighbors and whose /10
    value lies between the neighbors — Cordoba's real 450k spike at AD 1000
    and Rome's 800k at AD 400 don't qualify."""
    s = [list(p) for p in s]
    for j in range(1, len(s) - 1):
        p0, p, p1 = s[j-1][1], s[j][1], s[j+1][1]
        lo, hi = min(p0, p1) * 0.8, max(p0, p1) * 1.2
        if p >= 1e6 and p > 4*p0 and p > 4*p1 and lo <= p/10 <= hi:
            print(f"  fixed x10 typo: {s[j][0]}: {p:,} -> {p//10:,}")
            s[j][1] = p // 10
    return [tuple(p) for p in s]

merge_wup(cities, load_wup('wup_annual.csv'))

# ---- 2025 anchor: UN WUP 2025 estimates (via Wikipedia, List of largest cities) ----
# The 2025 revision redrew agglomeration boundaries (degree-of-urbanisation
# method), so its values differ from the WUP2018 lineages — Jakarta jumps from
# 11.6M to 41.9M. For each listed city, scale its 1950-2030 series with a
# geometric ramp: anchored to the old lineage at 1950, landing exactly on the
# WUP2025 figure at 2025. The ramp approximates gradual boundary growth
# (e.g. Jakarta 2000 comes out ~20M — close to Jabodetabek estimates).
WIKI_ALIASES = {'newyorkcity': 'newyork', 'washingtondc': 'washington',
                'bengaluru': 'bangalore', 'hochiminhcity': 'hochiminh',
                'dallas': 'fortworth',    # row carrying WUP's Dallas-Fort Worth series
                'foshan': 'nanhai'}       # Foshan's urban core; holds WUP's Foshan series

def apply_wup2025(cities):
    wiki = json.load(open('wiki2025.json'))
    idx = {}
    for c in cities.values():
        idx.setdefault(norm(c['name']), c)
        if c.get('other'): idx.setdefault(norm(c['other']), c)
    misses = []
    for name, country, pop in wiki:
        k = norm(name)
        c = idx.get(WIKI_ALIASES.get(k, k))
        d = dict(c['series']) if c else {}
        if not c or 2025 not in d:
            misses.append(name); continue
        ratio = pop / d[2025]
        c['series'] = [(y, p if y < 1950 else int(p * ratio ** (min(y - 1950, 75) / 75.0)))
                       for y, p in c['series']]
    print(f"WUP2025 anchored {len(wiki) - len(misses)} cities" +
          (f"; unmatched: {misses}" if misses else ""))

apply_wup2025(cities)

out = []
for c in cities.values():
    s = sorted(set(c['series']))
    # collapse duplicate years (keep max)
    dedup = {}
    for y, p in s: dedup[y] = max(p, dedup.get(y, 0))
    for (nm, yy, bad), good in ERRATA.items():
        if norm(c['name']) == nm and dedup.get(yy) == bad:
            print(f"  erratum: {c['name']} {yy}: {bad:,} -> {good:,}")
            dedup[yy] = good
    s = fix_decimal_typos(sorted(dedup.items()))
    # Harmonize the modern tail: Modelski AD2000 counts city-proper while
    # Chandler 1950-75 counts metro area, which fakes a collapse (Tokyo 23M->8M).
    # Hold the series flat instead of showing an artifact decline.
    if len(s) >= 2 and s[-1][0] == 2000 and s[-2][0] >= 1940 and s[-2][1] > s[-1][1]:
        s[-1] = (2000, s[-2][1])
    # Cities still recorded in the 20th century but missing an AD2000 point:
    # hold their last value so they don't vanish before the timeline ends.
    if s[-1][0] < 2000 and s[-1][0] >= 1900:
        s.append((2000, s[-1][1]))
    other = c.get('other', '')
    if other.lower() == c['name'].lower(): other = ''
    out.append([c['name'], c['country'], round(c['lat'], 3), round(c['lon'], 3),
                [[y, p] for y, p in s], other])
out.sort(key=lambda c: c[4][0][0])  # by first appearance

peak = max(max(p for _, p in c[4]) for c in out)
print(f"cities={len(out)} peak_pop={peak}")
first = min(c[4][0][0] for c in out)
print(f"earliest year={first}")

with open('cities.json', 'w') as f:
    json.dump(out, f, separators=(',', ':'))

# Land polygons: round to 2 decimals, drop tiny rings
gj = json.load(open('ne_110m_land.geojson'))
polys = []
for feat in gj['features']:
    g = feat['geometry']
    rings = []
    if g['type'] == 'Polygon': rings = [g['coordinates'][0]]
    elif g['type'] == 'MultiPolygon': rings = [p[0] for p in g['coordinates']]
    for ring in rings:
        if len(ring) < 8: continue
        pts = [[round(x, 2), round(y, 2)] for x, y in ring]
        # drop consecutive duplicates after rounding
        slim = [pts[0]]
        for p in pts[1:]:
            if p != slim[-1]: slim.append(p)
        if len(slim) >= 8: polys.append(slim)
with open('land.json', 'w') as f:
    json.dump(polys, f, separators=(',', ':'))

import os
print(f"cities.json={os.path.getsize('cities.json')//1024}KB land.json={os.path.getsize('land.json')//1024}KB rings={len(polys)}")
