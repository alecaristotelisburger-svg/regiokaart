"""Voorzieningen per categorie (laag 'Voorzieningen', tabel per gemeente en gemeenteprofiel).

Sinds 7-11-2026 afgeleid uit data/locaties.json (scripts/locaties.py), zodat de laag, de tabel,
het profiel en de vinkjes 'Toon ... op de kaart' dezelfde, opgeschoonde OpenStreetMap-gegevens
gebruiken. Alleen locaties binnen de regio (r = 1).

Controle 21-12-2026 (elk punt nagelopen, zie CONTROLE hieronder en CLAUDE.md):
- huisartsen en apotheken komen niet meer uit OpenStreetMap (daar ontbrak ongeveer de helft), maar uit
  ZorgkaartNederland, met een paar correcties na controle op het web:
  bron-downloads/voorzieningen-check-2026/zorg-huisartsen-apotheken.json (één punt per adres);
- scholen komen uit de DUO-vestigingen (data/nieuw.json, onderdeel 'school'), niet uit OpenStreetMap;
- ziekenhuis, klinieken, gemeentehuizen, bibliotheken, buurthuizen en sport: OpenStreetMap met de
  correcties in CONTROLE (weg, andere soort, andere naam, erbij).
Elk punt krijgt een veld b (bron) voor de pop-up.

Uitvoer data/voorz.json: properties c (categorie), t (soort), n (naam), a (adres), gm (gemeente), b (bron).
Gebruik (vanuit de projectmap): .venv/bin/python scripts/voorz.py
"""
import json, os, collections
from shapely.geometry import shape, Point

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
P = lambda *a: os.path.join(ROOT, *a)
CAT = {'basisschool': ('onderwijs', 'Basisschool'), 'middelbaar': ('onderwijs', 'Middelbare school'),
       'huisarts': ('zorg', 'Huisarts'), 'huisartsenpost': ('zorg', 'Huisartsenpost'), 'apotheek': ('zorg', 'Apotheek'),
       'ziekenhuis': ('zorg', 'Ziekenhuis'), 'kliniek': ('zorg', 'Kliniek / polikliniek'),
       'sport': ('sport', 'Sportaccommodatie'),
       'buurthuis': ('maatsch', 'Buurt- of dorpshuis'), 'bibliotheek': ('maatsch', 'Bibliotheek'),
       'gemeentehuis': ('maatsch', 'Gemeentehuis')}

gms = [(f['properties']['gemeentenaam'], shape(f['geometry']).buffer(0))
       for f in json.load(open(P('data', 'gemeenten.json')))['features']]
gm_of = lambda x, y: next((n for n, g in gms if g.contains(Point(x, y))), None)

out, idx = [], {}
for f in json.load(open(P('data', 'locaties.json')))['features']:
    p = f['properties']
    if not p['r'] or p['k'] not in CAT:
        continue
    c, t = CAT[p['k']]
    x, y = f['geometry']['coordinates']
    key = (c, p['n'].lower(), round(x, 3), round(y, 3))
    if key in idx:  # school met basis- én middelbaar onderwijs: één punt
        idx[key]['properties']['t'] = 'Basis- en middelbare school'
        continue
    g = gm_of(x, y)
    if not g:
        continue
    q = {'c': c, 't': t, 'n': p['n'], 'gm': g}
    if p.get('a'):
        q['a'] = p['a']
    idx[key] = {'type': 'Feature', 'properties': q, 'geometry': f['geometry']}
    out.append(idx[key])

# ---------- controle 21-12-2026 ----------
OSM = 'OpenStreetMap'
for f in out:
    f['properties']['b'] = OSM
WEG = {  # (soort, naam): reden
    ('Gemeentehuis', "'t Raedthuys Haastrecht"): 'voormalig raadhuis, geen gemeentehuis meer',
    ('Gemeentehuis', 'Stadhuis van Gouda'): 'historisch stadhuis; het gemeentehuis is het Huis van de Stad',
    ('Kliniek / polikliniek', 'Gezondheidscentrum De Stuurman'): 'gezondheidscentrum met huisartsen, geen kliniek',
    ('Bibliotheek', ''): 'punt zonder naam, geen bibliotheek gevonden op die plek',
    ('Sportaccommodatie', 'FysioVisiq - Praktijk'): 'fysiotherapiepraktijk',
    ('Sportaccommodatie', 'Dorpshuis Swanla'): 'dorpshuis (staat al bij buurt- en dorpshuizen)',
    ('Sportaccommodatie', 'Waterscouting Cornelis de Houtman & Kastanujo'): 'scouting',
}
NAAR_SPORT = {'VV ASW', 'Hockey Club Reeuwijk - Bodegraven', 'Tennisvereniging Slagwaardig', 'T.P.C. Botesa',
              'Voetbalvereniging Bodegraven', 'JBV', 'RV Siegfried', 'Haastrechtse IJsclub', 'V.V. Moerkapelle',
              'Jeu de Boulesvereniging O.S.B.', 'WDS', 'VV Moordrecht'}
GEEN_BUURTHUIS = {'Scouting Klimopgroep', 'Scouting Moordrecht', "Scouting Die Kantanky's", 'Waterscouting De IJssel',
                  'De Stormvliegers', 'Soos 92', 'De Pokerakkers', 'Kostershuis', 'Hervormd Centrum Rehoboth'}
NAAM = {('Ziekenhuis', 'Groene Hart Ziekenhuis', 'Bodegraven'): ('Kliniek / polikliniek', 'Groene Hart Ziekenhuis, locatie Bodegraven'),
        ('Kliniek / polikliniek', 'Groene Hart Ziekenhuis Zuidplas', ''): ('Kliniek / polikliniek', 'Groene Hart Ziekenhuis, locatie Zuidplas'),
        ('Ziekenhuis', 'Groene Hart Ziekenhuis', 'Gouda'): ('Ziekenhuis', 'Groene Hart Ziekenhuis, locatie Gouda'),
        ('Bibliotheek', 'Uitleenpunt Goverwelle', ''): ('Bibliotheek', 'Bibliotheek Goverwelle')}
ADRES = {'Bibliotheek Goverwelle': 'Middenmolenplein 264, Gouda'}
ERBIJ = [  # c, t, n, a, lon, lat, bron
    ('zorg', 'Kliniek / polikliniek', 'Groene Hart Ziekenhuis, locatie Schoonhoven', 'Oranjeplaats 21G, Schoonhoven',
     4.84675, 51.94583, 'Groene Hart Ziekenhuis (ghz.nl)'),
    ('maatsch', 'Bibliotheek', 'Bibliotheek Schoonhoven', 'Spoorstraat 3a, Schoonhoven', 4.84923, 51.94924,
     'Bibliotheek Krimpenerwaard; verhuist later naar Doelenplein 12'),
]
nieuw = []
for f in out:
    p = f['properties']
    t, n = p['t'], p['n']
    if p['c'] == 'onderwijs' or t in ('Huisarts', 'Apotheek'):
        continue  # komen hieronder uit DUO en Zorgkaart
    if (t, n) in WEG:
        continue
    if t == 'Buurt- of dorpshuis' and n in GEEN_BUURTHUIS:
        continue
    if t == 'Buurt- of dorpshuis' and n in NAAR_SPORT:
        p['c'], p['t'] = 'sport', 'Sportaccommodatie'
        t = p['t']
    for (t0, n0, a0), (t1, n1) in NAAM.items():
        if t == t0 and n == n0 and a0 in (p.get('a') or ''):
            p['t'], p['n'] = t1, n1
            p['c'] = 'zorg' if t1 in ('Ziekenhuis', 'Kliniek / polikliniek') else p['c']
            break
    if p['n'] in ADRES:
        p['a'] = ADRES[p['n']]
    if p['t'] == 'Sportaccommodatie' and not p['n']:
        p['n'] = 'Sportaccommodatie (naam onbekend)'
    nieuw.append(f)
# zelfde naam en soort binnen 400 m = één plek
from shapely.geometry import Point as _P
from pyproj import Transformer
_rd = Transformer.from_crs(4326, 28992, always_xy=True).transform
uniek = []
for f in nieuw:
    p, q = f['properties'], _P(*_rd(*f['geometry']['coordinates']))
    if any(g['properties']['t'] == p['t'] and g['properties']['n'].lower() == p['n'].lower() and
           q.distance(_P(*_rd(*g['geometry']['coordinates']))) < 400 for g in uniek):
        continue
    uniek.append(f)
out = uniek
for c, t, n, a, x, y, b in ERBIJ:
    out.append({'type': 'Feature', 'properties': {'c': c, 't': t, 'n': n, 'a': a, 'gm': gm_of(x, y), 'b': b},
                'geometry': {'type': 'Point', 'coordinates': [x, y]}})
# scholen: DUO
PLAATS = {'Nieuwerkerk Ad Ijssel': 'Nieuwerkerk aan den IJssel', 'Ouderkerk Ad Ijssel': 'Ouderkerk aan den IJssel',
          'Krimpen Ad Lek': 'Krimpen aan de Lek', 'Nieuwerbrug Ad Rijn': 'Nieuwerbrug aan den Rijn'}
sch = {}
for x, y, typ, n, plaats, *_ in json.load(open(P('data', 'nieuw.json')))['school']:
    g = gm_of(x, y)
    if not g:
        continue
    k = (n.lower(), round(x, 4), round(y, 4))
    t = 'Basisschool' if typ == 0 else 'Middelbare school'
    if k in sch:
        sch[k]['properties']['t'] = 'Basis- en middelbare school'
        continue
    plaats = PLAATS.get(plaats, plaats.title().replace(' Aan Den ', ' aan den ').replace(' Aan De ', ' aan de ').replace('Ijssel', 'IJssel'))
    sch[k] = {'type': 'Feature', 'properties': {'c': 'onderwijs', 't': t, 'n': n, 'a': plaats, 'gm': g,
                                                'b': 'DUO, schoolvestigingen'}, 'geometry': {'type': 'Point', 'coordinates': [x, y]}}
out += list(sch.values())
# huisartsen en apotheken: Zorgkaart, één punt per adres en soort
zk = json.load(open(P('bron-downloads', 'voorzieningen-check-2026', 'zorg-huisartsen-apotheken.json')))['locaties']
plek = {}
for z in zk:
    k = (z['soort'], round(z['lon'], 4), round(z['lat'], 4))
    plek.setdefault(k, []).append(z)
for (soort, *_), zs in plek.items():
    namen = []
    for z in zs:
        if z['naam'] not in namen:
            namen.append(z['naam'])
    z = zs[0]
    bron = 'ZorgkaartNederland' if all(q['bron'] == 'ZorgkaartNederland' for q in zs) else 'ZorgkaartNederland, adres nagekeken op het web'
    g = gm_of(z['lon'], z['lat'])
    if not g:
        continue
    out.append({'type': 'Feature', 'properties': {'c': 'zorg', 't': 'Huisarts' if soort == 'huisarts' else 'Apotheek',
                'n': ' · '.join(namen), 'a': f"{z['adres']}, {z['plaats']}", 'gm': g, 'b': bron},
                'geometry': {'type': 'Point', 'coordinates': [z['lon'], z['lat']]}})

json.dump({'type': 'FeatureCollection', 'features': out}, open(P('data', 'voorz.json'), 'w'),
          ensure_ascii=False, separators=(',', ':'))
print(len(out), collections.Counter(f['properties']['c'] for f in out))
tab = collections.defaultdict(collections.Counter)
for f in out:
    tab[f['properties']['gm']][f['properties']['c']] += 1
for g in sorted(tab):
    print(' ', g, dict(tab[g]))
