#!/usr/bin/env python3
"""OV-reistijd per buurt (30-11-2026).

Voor elke buurt: hoeveel minuten voor 9:00 je moet vertrekken (lopend naar de halte, met bus, tram of trein,
inclusief overstappen) om om 9:00 op station Gouda, Rotterdam Centraal of Utrecht Centraal te zijn, op een
gewone dinsdag. Rekenmethode: Connection Scan Algorithm, achterwaarts vanaf het doel.

Gebruik: GTFS_ZIP=/pad/naar/gtfs-nl.zip .venv/bin/python scripts/ov_reistijd.py [--opnieuw]
De GTFS komt van https://gtfs.ovapi.nl/nl/gtfs-nl.zip (ca. 300 MB, niet bewaard). De gefilterde
verbindingen worden bewaard in bron-downloads/meer-2026/gtfs-verbindingen.json.gz.
Uitvoer: data/ovreis.json
"""
import csv, datetime, gzip, io, json, math, os, sys, zipfile
from shapely.geometry import shape

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
P = lambda *a: os.path.join(ROOT, *a)
CACHE = P('bron-downloads', 'meer-2026', 'gtfs-verbindingen.json.gz')
GTFS = os.environ.get('GTFS_ZIP') or P('bron-downloads', 'nieuw-2026', 'gtfs-nl.zip')
BBOX = (4.30, 51.84, 5.22, 52.17)          # lon/lat: regio + Rotterdam + Utrecht
VAN, TOT = 5 * 3600 + 30 * 60, 9 * 3600     # verbindingen tussen 5:30 en 9:00
DEADLINE = 9 * 3600
DOELEN = [('gouda', 'station Gouda', 52.0175, 4.7046), ('rotterdam', 'Rotterdam Centraal', 51.9249, 4.4690), ('utrecht', 'Utrecht Centraal', 52.0894, 5.1101)]
LOOP = 1.25 / 1.3            # m/s hemelsbreed (5 km/u, 30% omweg)
OVERSTAP = 120               # s marge bij overstappen
MAX_LOOP_HALTE = 1200        # m van buurt naar halte
MAX_VOET = 300               # m tussen haltes (overstappen te voet)


def afst(a, b):
    dy = (a[1] - b[1]) * 111320
    dx = (a[0] - b[0]) * 111320 * math.cos(math.radians((a[1] + b[1]) / 2))
    return math.hypot(dx, dy)


def tijd(s):
    h, m, x = s.split(':')
    return int(h) * 3600 + int(m) * 60 + int(x)


def lees():
    if os.path.exists(CACHE) and '--opnieuw' not in sys.argv:
        return json.load(gzip.open(CACHE, 'rt'))
    z = zipfile.ZipFile(GTFS)
    rd = lambda n: csv.DictReader(io.TextIOWrapper(z.open(n), encoding='utf-8-sig'))
    feed = next(rd('feed_info.txt'))
    d0 = datetime.datetime.strptime(feed['feed_start_date'], '%Y%m%d')
    datum = (d0 + datetime.timedelta(days=(1 - d0.weekday()) % 7 + 7)).strftime('%Y%m%d')
    actief = {r['service_id'] for r in rd('calendar_dates.txt') if r['date'] == datum and r['exception_type'] == '1'}
    stops = {}
    for r in rd('stops.txt'):
        if r['location_type'] not in ('0', ''):
            continue
        lon, lat = float(r['stop_lon']), float(r['stop_lat'])
        if BBOX[0] <= lon <= BBOX[2] and BBOX[1] <= lat <= BBOX[3]:
            stops[r['stop_id']] = [round(lon, 6), round(lat, 6), r['stop_name']]
    trips = {r['trip_id'] for r in rd('trips.txt') if r['service_id'] in actief}
    per_trip = {}
    for r in rd('stop_times.txt'):
        if r['stop_id'] in stops and r['trip_id'] in trips:
            a, d = tijd(r['arrival_time']), tijd(r['departure_time'])
            if VAN - 3600 <= d <= TOT + 600:
                per_trip.setdefault(r['trip_id'], []).append((int(r['stop_sequence']), r['stop_id'], a, d, r['pickup_type'] != '1', r['drop_off_type'] != '1'))
    conns, gebruikt = [], set()
    for t, lst in per_trip.items():
        lst.sort()
        for (s1, a1, ar1, d1, op1, af1), (s2, a2, ar2, d2, op2, af2) in zip(lst, lst[1:]):
            if VAN <= d1 <= TOT and ar2 <= TOT:
                conns.append([a1, d1, a2, ar2, t, int(op1), int(af2)])
                gebruikt.update((a1, a2))
    stops = {k: v for k, v in stops.items() if k in gebruikt}
    data = {'datum': datum, 'stops': stops, 'conns': conns}
    json.dump(data, gzip.open(CACHE, 'wt'))
    return data


def main():
    D = lees()
    stops, conns = D['stops'], D['conns']
    print('datum', D['datum'], 'haltes', len(stops), 'verbindingen', len(conns))
    ids = list(stops)
    # haltes in een raster voor snel zoeken
    raster = {}
    for s in ids:
        raster.setdefault((int(stops[s][0] * 200), int(stops[s][1] * 300)), []).append(s)
    def buren(pt, maxd):
        gx, gy = int(pt[0] * 200), int(pt[1] * 300)
        for dx in (-2, -1, 0, 1, 2):
            for dy in (-2, -1, 0, 1, 2):
                for s in raster.get((gx + dx, gy + dy), []):
                    d = afst(pt, stops[s])
                    if d <= maxd:
                        yield s, d
    voet = {s: [(n, d / LOOP + 60) for n, d in buren(stops[s], MAX_VOET) if n != s] for s in ids}
    conns.sort(key=lambda c: -c[1])
    buurten = json.load(open(P('data', 'buurten.json')))['features']
    punten = {f['properties']['buurtcode']: shape(f['geometry']).representative_point() for f in buurten}
    uit = {c: {} for c in punten}
    for k, naam, lat, lon in DOELEN:
        doel = {s for s, d in buren((lon, lat), 350)}
        L = {s: DEADLINE for s in doel}
        for s in list(doel):
            for n, w in voet[s]:
                L[n] = max(L.get(n, -1), DEADLINE - w)
        ok_trip = set()
        for a1, d1, a2, ar2, t, op, af in conns:
            haal = (t in ok_trip) or (af and ar2 <= (L.get(a2, -1e9) if a2 in doel else L.get(a2, -1e9) - OVERSTAP))
            if not haal:
                continue
            ok_trip.add(t)
            if op and d1 > L.get(a1, -1e9):
                L[a1] = d1
                for n, w in voet[a1]:
                    if d1 - w > L.get(n, -1e9):
                        L[n] = d1 - w
        for c, pt in punten.items():
            o = (pt.x, pt.y)
            best = -1e9
            for s, d in buren(o, MAX_LOOP_HALTE):
                if s in L:
                    best = max(best, L[s] - d / LOOP)
            dd = afst(o, (lon, lat))
            if dd <= 2500:
                best = max(best, DEADLINE - dd / LOOP)
            m = (DEADLINE - best) / 60
            uit[c][k] = round(m) if best > -1e8 and m <= 150 else None
        vals = [v[k] for v in uit.values() if v.get(k) is not None]
        print(f'  {naam}: {len(vals)} buurten, mediaan {sorted(vals)[len(vals) // 2] if vals else None} min')
    json.dump({'datum': D['datum'], 'doelen': [[k, n] for k, n, _, _ in DOELEN], 'buurt': uit,
               'noot': 'Minuten voor 9:00 dat je moet vertrekken (lopen naar de halte en OV, met overstappen) om om 9:00 op het station te zijn, op een gewone dinsdag. Berekend uit de dienstregeling van OVapi (GTFS).'},
              open(P('data', 'ovreis.json'), 'w'), separators=(',', ':'), ensure_ascii=False)
    print('geschreven: data/ovreis.json')


if __name__ == '__main__':
    main()
