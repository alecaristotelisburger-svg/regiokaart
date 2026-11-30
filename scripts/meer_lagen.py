#!/usr/bin/env python3
"""Nog meer kaartlagen (30-11-2026), aanvulling op nieuwe_lagen.py.

Gebruik:  .venv/bin/python scripts/meer_lagen.py [--opnieuw] [onderdeel ...]
Onderdelen: wms woningbouw energie warmte fiets toerisme jeugd werk
Ruwe antwoorden: bron-downloads/meer-2026/<naam>.json.gz. Uitvoer: data/meer.json (DATA.meer).

- wms:        legenda's bodembeweging uit satellietmetingen (EGMS 2019-2023, Provincie Zuid-Holland)
- woningbouw: provinciale bouw- en transformatiegebieden + woningbouwafspraken regioakkoord 2022 per gemeente
- energie:    stroom- en gasverbruik per postcodegebied (Stedin kleinverbruik, peildatum 1-1-2026), op CBS-postcode4-vlakken
- warmte:     warmtenetten (postcodes met warmtenet, geplande leidingen, verkenningen), restwarmte, WKO, aardwarmte (Provincie ZH / RVO)
- fiets:      fietsdrukte NDW 2024, telpunten provincie, knooppuntennetwerk en LF-routes (OpenStreetMap)
- toerisme:   hotels, B&B's, campings, musea en attracties (OpenStreetMap) + toeristenbelasting per gemeente (CBS 83642NED)
- jeugd:      Gezondheidsmonitor Jeugd 2023 per gemeente (GGD/RIVM, CBS 50131NED op dataderden)
- werk:       werkloosheid per gemeente (CBS 86271NED)
"""
import base64, csv, gzip, io, json, os, subprocess, sys, time, urllib.parse
from shapely.geometry import shape, Point, mapping
from shapely.ops import unary_union, transform as shp_transform
from pyproj import Transformer

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
P = lambda *a: os.path.join(ROOT, *a)
RAW = P('bron-downloads', 'meer-2026'); os.makedirs(RAW, exist_ok=True)
OPNIEUW = '--opnieuw' in sys.argv
DELEN = [a for a in sys.argv[1:] if not a.startswith('--')]
GMS = {'GM0513': 'Gouda', 'GM0627': 'Waddinxveen', 'GM1892': 'Zuidplas', 'GM1901': 'Bodegraven-Reeuwijk', 'GM1931': 'Krimpenerwaard'}
RD2LL = Transformer.from_crs(28992, 4326, always_xy=True)
LL2RD = Transformer.from_crs(4326, 28992, always_xy=True)
GEM = json.load(open(P('data', 'gemeenten.json')))
REGIO = unary_union([shape(f['geometry']) for f in GEM['features']])
REGIO_RD = shp_transform(LL2RD.transform, REGIO)
REGIO_RD_B = REGIO_RD.buffer(300)
BB = [int(v) for v in REGIO_RD.bounds]
ZH = 'https://geodata.zuid-holland.nl/geoserver'


def curl(url, data=None, timeout=240, binair=False, ua='regiokaart/1.0'):
    cmd = ['curl', '-s', '-L', '-m', str(timeout), '-A', ua]
    if data is not None:
        cmd += ['--data-urlencode', data]
    out = subprocess.run(cmd + [url], capture_output=True).stdout
    return out if binair else out.decode('utf-8', 'replace')


def bewaard(naam, maak):
    f = os.path.join(RAW, naam + '.json.gz')
    if os.path.exists(f) and not OPNIEUW:
        return json.load(gzip.open(f, 'rt', encoding='utf-8'))
    d = maak()
    json.dump(d, gzip.open(f, 'wt', encoding='utf-8'), ensure_ascii=False)
    return d


def wfs(laag, extra_bbox=0):
    """Alle objecten van een WFS-laag van de provincie binnen de regio (RD), als GeoJSON in RD."""
    ws = laag.split(':')[0]
    b = [BB[0] - extra_bbox, BB[1] - extra_bbox, BB[2] + extra_bbox, BB[3] + extra_bbox]
    feats, start = [], 0
    while True:
        q = {'service': 'WFS', 'version': '2.0.0', 'request': 'GetFeature', 'typeNames': laag, 'outputFormat': 'application/json',
             'srsName': 'EPSG:28992', 'count': 1000, 'startIndex': start, 'bbox': ','.join(map(str, b)) + ',EPSG:28992'}
        t = curl(f'{ZH}/{ws}/wfs?' + urllib.parse.urlencode(q))
        try:
            fs = json.loads(t)['features']
        except Exception:
            print('  WFS-fout', laag, t[:200]); fs = []
        feats += fs
        if len(fs) < 1000:
            break
        start += 1000
    print(f'  {laag}: {len(feats)}')
    return feats


def r5(v):
    return round(v, 5)


def naar_ll(geom_rd, tol=0, knip=True):
    g = shape(geom_rd) if isinstance(geom_rd, dict) else geom_rd
    if knip:
        g = g.intersection(REGIO_RD_B)
    if g.is_empty:
        return None
    if tol:
        g = g.simplify(tol, preserve_topology=True)
    g = shp_transform(RD2LL.transform, g)
    m = mapping(g)
    def rond(c):
        return [rond(x) for x in c] if isinstance(c[0], (list, tuple)) else [r5(c[0]), r5(c[1])]
    if m['type'] == 'GeometryCollection':
        return None
    return {'type': m['type'], 'coordinates': rond(m['coordinates'])}


def fc(items):
    return {'type': 'FeatureCollection', 'features': [{'type': 'Feature', 'properties': p, 'geometry': g} for g, p in items if g]}


def punt_ll(geom_rd):
    g = shape(geom_rd)
    c = g.centroid if g.geom_type != 'Point' else g
    if not REGIO_RD_B.contains(c):
        return None
    lon, lat = RD2LL.transform(c.x, c.y)
    return [r5(lon), r5(lat)]


def legenda(url, laag):
    q = {'service': 'WMS', 'version': '1.3.0', 'request': 'GetLegendGraphic', 'format': 'image/png', 'layer': laag}
    b = curl(url + '?' + urllib.parse.urlencode(q), binair=True, timeout=60)
    return 'data:image/png;base64,' + base64.b64encode(b).decode() if b.startswith(b'\x89PNG') else None


# ---------------------------------------------------------------- bodembeweging (WMS)
def wms():
    url = ZH + '/bodem/wms'
    K = [('ondiep', 'BB_BODEMBEWEGING_ONDIEP', 'Ondiepe bodembeweging', 'Daling of stijging van de bovenste grondlagen in mm per jaar (vooral inklinking van veen en klei), uit satellietmetingen 2019–2023 (EGMS).'),
         ('totaal', 'BB_BODEMBEWEGING_TOTAAL', 'Totale bodembeweging', 'Alle beweging van het maaiveld samen in mm per jaar, uit satellietmetingen 2019–2023 (EGMS).'),
         ('diep', 'BB_BODEMBEWEGING_DIEP', 'Diepe bodembeweging', 'Beweging door diepe oorzaken (zoals gaswinning) in mm per jaar, uit satellietmetingen 2019–2023 (EGMS).')]
    leg = bewaard('wms-legenda', lambda: {l: legenda(url, l) for _, l, _, _ in K})
    return [{'k': 'bodembeweging', 'naam': 'Bodembeweging (satelliet)', 'id': 'lyrBodBew', 'bron': 'Provincie Zuid-Holland (EGMS)', 'url': url,
             'uitleg': 'Gemeten daling van de bodem uit satellietmetingen (European Ground Motion Service, 2019–2023). Elk punt is een meetpunt op een gebouw of in het veld. Kies hieronder één kaart.',
             'kaarten': [{'k': k, 'laag': l, 'naam': n, 'uitleg': u, 'op': .85, 'legenda': leg.get(l)} for k, l, n, u in K]}]


# ---------------------------------------------------------------- woningbouw
def woningbouw():
    raw = bewaard('zh-woningbouw', lambda: {l: wfs(l) for l in ['omgevingsbeleid:GROTE_BUITENSTEDELIJKE_BOUWLOCATIE', 'omgevingsbeleid:TRANSFORMATIEGEBIED',
                                                                 'omgevingsbeleid:STATIONSOMGEVING', 'wonen:WONINGEN_REGIOAKKOORD_2022']})
    items = []
    for laag, soort in [('omgevingsbeleid:GROTE_BUITENSTEDELIJKE_BOUWLOCATIE', 0), ('omgevingsbeleid:TRANSFORMATIEGEBIED', 1), ('omgevingsbeleid:STATIONSOMGEVING', 2)]:
        for f in raw[laag]:
            p = f['properties']
            items.append((naar_ll(f['geometry'], 5), {'s': soort, 'n': p.get('Onderverdeling') or p.get('Werkingsgebied') or ''}))
    akk = {}
    for f in raw['wonen:WONINGEN_REGIOAKKOORD_2022']:
        p = f['properties']
        code = next((c for c, n in GMS.items() if n == p.get('Gemeente')), None)
        if code:
            akk[code] = {'bouw': p.get('Bouwproductie'), 'start': p.get('Beginstand_2021'), 'p2030': p.get('Prognose_2030')}
    if len(akk) < 5:   # punten van de regioakkoord-laag liggen soms buiten de bbox: alles ophalen en filteren
        t = json.loads(curl(f'{ZH}/wonen/wfs?' + urllib.parse.urlencode({'service': 'WFS', 'version': '2.0.0', 'request': 'GetFeature', 'typeNames': 'wonen:WONINGEN_REGIOAKKOORD_2022', 'outputFormat': 'application/json', 'count': 2000})))
        for f in t['features']:
            p = f['properties']
            code = next((c for c, n in GMS.items() if n == p.get('Gemeente')), None)
            if code:
                akk[code] = {'bouw': p.get('Bouwproductie'), 'start': p.get('Beginstand_2021'), 'p2030': p.get('Prognose_2030')}
    return {'gebieden': fc(items), 'soorten': ['Grote buitenstedelijke bouwlocatie', 'Transformatiegebied', 'Stationsomgeving'], 'akkoord': akk}


# ---------------------------------------------------------------- energieverbruik per postcode
def getal(s):
    try:
        return float(str(s).replace(',', '.'))
    except Exception:
        return None


def energie():
    def pc4():
        b = REGIO.bounds
        url = 'https://api.pdok.nl/cbs/postcode4/ogc/v1/collections/postcode4/items?' + urllib.parse.urlencode({'f': 'json', 'limit': 1000, 'bbox': ','.join(map(str, b))})
        fs = []
        while url:
            d = json.loads(curl(url))
            fs += d.get('features', [])
            url = next((l['href'] for l in d.get('links', []) if l['rel'] == 'next'), None)
        return fs
    vlakken = bewaard('pdok-postcode4', pc4)
    print('  postcode4-vlakken in bbox:', len(vlakken))
    keep = {}
    for f in vlakken:
        g = shape(f['geometry'])
        if REGIO.contains(g.representative_point()):
            p = f['properties']
            pc = str(p.get('postcode') or p.get('postcode4') or p.get('pc4') or '')
            keep[pc] = g
    print('  postcodegebieden in de regio:', len(keep), list(vlakken[0]['properties'])[:8])
    tel = {}
    f = os.path.join(RAW, 'stedin-kleinverbruik-2026.csv')
    if not os.path.exists(f):
        b = curl('https://www.stedin.net/-/media/project/online/files/zakelijk/open-data/stedin-kleinverbruikgegevens-2026.csv', binair=True, timeout=900, ua='Mozilla/5.0')
        open(f, 'wb').write(b)
    for r in csv.DictReader(open(f, encoding='utf-8-sig'), delimiter=';'):
        pc = r['POSTCODE_VAN'][:4]
        if pc not in keep:
            continue
        n = getal(r['AANSLUITINGEN_AANTAL']) or 0
        t = tel.setdefault(pc, {'e_n': 0, 'e_sum': 0, 'e_terug': 0, 'g_n': 0, 'g_sum': 0})
        sja = getal(r['SJA_GEMIDDELD']) or 0
        if r['PRODUCTSOORT'] == 'ELK':
            t['e_n'] += n; t['e_sum'] += n * sja
            t['e_terug'] += n * (100 - (getal(r['LEVERINGSRICHTING_PERC']) or 100)) / 100
        elif r['PRODUCTSOORT'] == 'GAS':
            t['g_n'] += n; t['g_sum'] += n * sja
    items = []
    for pc, g in keep.items():
        t = tel.get(pc)
        if not t or t['e_n'] < 10:
            props = {'pc': pc}
        else:
            props = {'pc': pc, 'e': round(t['e_sum'] / t['e_n']), 'g': round(t['g_sum'] / t['g_n']) if t['g_n'] >= 10 else None,
                     'terug': round(100 * t['e_terug'] / t['e_n'], 1), 'gasaans': round(min(100, 100 * t['g_n'] / t['e_n']), 1), 'n': int(t['e_n'])}
        items.append((naar_ll(shp_transform(LL2RD.transform, g), 8, knip=False), props))
    zonder = [pc for pc in keep if pc not in tel]
    print('  zonder Stedin-cijfers:', zonder)
    return {'pc4': fc(items), 'jaar': 2025, 'zonder': zonder,
            'noot': 'Gemiddeld standaardjaarverbruik per aansluiting (Stedin, kleinverbruik, peildatum 1 januari 2026; verbruik over 2025). Per postcodegebied (4 cijfers) gewogen naar aansluitingen.'}


# ---------------------------------------------------------------- warmte
WARMTE_LAGEN = ['bodem:SK_ONDERGRONDSEINFRA_WARMTENETPERPOSTCODE', 'energie:RV_ET_REGIONALE_TRANSPORTLEIDINGEN_WARMTE_PZH_2026_LIJN',
                'energie:RV_ET_REGIONALE_DISTRIBUTIELEIDINGEN_WARMTE_PZH_2026_LIJN', 'energie:RV_ET_PLANNEN_WARMTE_PMIEK2_0_PZH_2025_VLAK',
                'omgevingsbeleid:WARMTENETWERK', 'energie:RV_ET_POTENTIELE_RESTWARMTEBRON_80C_RVO_2024_PUNT', 'energie:AARDWARMTEPROJECTEN',
                'energie:RV_ET_BODEMENERGIESYSTEEM_OPEN_PZH_WKOTOOL_RVO_2026', 'energie:RV_ET_BODEMENERGIESYSTEEM_GESLOTEN_PZH_WKOTOOL_RVO_2026',
                'energie:RV_ET_POTENTIELE_RESTWARMTEBRON_AQUATHERMIE_RWZI_RVO_2024_PUNT']


def warmte():
    raw = bewaard('zh-warmte', lambda: {l: wfs(l) for l in WARMTE_LAGEN})
    pcs = [(naar_ll(f['geometry'], 3), {'pc': f['properties'].get('Postcode'), 'nb': f['properties'].get('Netbeheerder') or ''}) for f in raw[WARMTE_LAGEN[0]]]
    leid = []
    for l, soort in [(WARMTE_LAGEN[1], 'transport'), (WARMTE_LAGEN[2], 'distributie')]:
        for f in raw[l]:
            p = f['properties']
            leid.append((naar_ll(f['geometry'], 10), {'s': soort, 'st': (p.get('Status') or '').strip(), 'n': (p.get('Deelsystee') or p.get('Naam') or '').strip()}))
    plan = [(naar_ll(f['geometry'], 20), {'n': (f['properties'].get('Project') or f['properties'].get('Onderverdeling') or '').strip(), 'l': (f['properties'].get('Legenda') or f['properties'].get('Werkingsgebied') or '').strip()})
            for l in (WARMTE_LAGEN[3], WARMTE_LAGEN[4]) for f in raw[l]]
    punten = []
    for f in raw[WARMTE_LAGEN[5]]:
        p, c = f['properties'], punt_ll(f['geometry'])
        if c: punten.append(c + [0, p.get('BronNaam') or '', p.get('TypeBron') or '', p.get('MWth')])
    for f in raw[WARMTE_LAGEN[9]]:
        p, c = f['properties'], punt_ll(f['geometry'])
        if c: punten.append(c + [0, p.get('BronNaam') or p.get('Naam') or 'Rioolwaterzuivering', 'Aquathermie uit rioolwater', p.get('MWth')])
    for f in raw[WARMTE_LAGEN[6]]:
        p, c = f['properties'], punt_ll(f['geometry'])
        if c: punten.append(c + [1, p.get('NaamGeothermieproject') or '', (p.get('Status') or '') + (f", sinds {p['InWerkingSinds']}" if p.get('InWerkingSinds') else ''), p.get('Vermogen_MWth')])
    wko = {}
    for l, soort in [(WARMTE_LAGEN[7], 'open')]:   # gesloten systemen zijn vooral kleine systemen bij woningen: weggelaten
        for f in raw[l]:
            p, c = f['properties'], punt_ll(f['geometry'])
            if not c or 'gebruik' not in str(p.get('status_ins') or p.get('status') or 'in gebruik').lower():
                continue
            k = (p.get('installati') or p.get('inrichting') or str(c))
            wko.setdefault(k, c + [2, 'Bodemenergie (WKO), ' + soort + ' systeem', '', None])
    punten += list(wko.values())
    return {'postcodes': fc(pcs), 'leidingen': fc(leid), 'plannen': fc(plan), 'punten': punten}


# ---------------------------------------------------------------- fiets
def overpass(q, naam):
    def maak():
        for poging in range(6):
            for s in ['https://overpass-api.de/api/interpreter', 'https://overpass.private.coffee/api/interpreter', 'https://overpass.kumi.systems/api/interpreter']:
                t = curl(s, data='data=' + q, timeout=240)
                if '"elements"' in t:
                    return json.loads(t)
                print('  overpass bezet:', s)
            time.sleep(25)
        raise SystemExit('Overpass gaf geen antwoord')
    return bewaard(naam, maak)


def fiets():
    raw = bewaard('zh-fiets', lambda: {l: wfs(l) for l in ['verkeer:FIETS_NDW_FIETSINTENSITEIT_2024', 'verkeer:FIETS_TELLINGEN_PZH_JAARGEMIDDELDEN_2024']})
    druk = []
    for f in raw['verkeer:FIETS_NDW_FIETSINTENSITEIT_2024']:
        p = f['properties']
        v = (p.get('etm_int_h') or 0) + (p.get('etm_int_t') or 0)
        if v <= 0:
            continue
        druk.append((naar_ll(f['geometry'], 3), {'v': round(v), 't': p.get('fietstype') or '', 'b': p.get('wegbehnaam') or ''}))
    tel = []
    for f in raw['verkeer:FIETS_TELLINGEN_PZH_JAARGEMIDDELDEN_2024']:
        p, c = f['properties'], punt_ll(f['geometry'])
        if c and p.get('etmaal_som'):
            tel.append(c + [p['etmaal_som'], p.get('id') or ''])
    b = REGIO.bounds
    bb = f'{b[1]-0.01},{b[0]-0.01},{b[3]+0.01},{b[2]+0.01}'
    osm = overpass(f'[out:json][timeout:200];(relation["route"="bicycle"]["network"~"^(rcn|ncn|icn)$"]({bb}););out geom;node["rcn_ref"]({bb});out;', 'osm-fiets')
    routes, knoop = [], []
    for e in osm['elements']:
        if e['type'] == 'relation':
            t = e.get('tags', {})
            lijnen = [[(m2['lon'], m2['lat']) for m2 in m['geometry']] for m in e.get('members', []) if m.get('type') == 'way' and m.get('geometry')]
            from shapely.geometry import MultiLineString
            if not lijnen:
                continue
            g = shp_transform(LL2RD.transform, MultiLineString(lijnen))
            routes.append((naar_ll(g, 8), {'net': t.get('network'), 'n': t.get('name') or t.get('ref') or ''}))
        elif e['type'] == 'node':
            lon, lat = e['lon'], e['lat']
            x, y = LL2RD.transform(lon, lat)
            if REGIO_RD_B.contains(Point(x, y)):
                knoop.append([r5(lon), r5(lat), e['tags'].get('rcn_ref')])
    return {'druk': fc(druk), 'telpunten': tel, 'routes': fc(routes), 'knooppunten': knoop}


# ---------------------------------------------------------------- toerisme
TOER = [('hotel', 'Hotel'), ('guest_house', 'B&B / pension'), ('camp_site', 'Camping'), ('caravan_site', 'Camperplaats'), ('hostel', 'Hostel'),
        ('chalet', 'Vakantiehuis'), ('museum', 'Museum'), ('attraction', 'Bezienswaardigheid'), ('viewpoint', 'Uitzichtpunt'), ('information', 'Toeristische informatie')]


def toerisme():
    b = REGIO.bounds
    bb = f'{b[1]},{b[0]},{b[3]},{b[2]}'
    soorten = '|'.join(k for k, _ in TOER if k != 'information')
    osm = overpass(f'[out:json][timeout:200];(nwr["tourism"~"^({soorten})$"]({bb});nwr["tourism"="information"]["information"="office"]({bb}););out center tags;', 'osm-toerisme')
    pts = []
    namen = dict(TOER)
    for e in osm['elements']:
        t = e.get('tags', {})
        lon, lat = (e['lon'], e['lat']) if 'lon' in e else (e['center']['lon'], e['center']['lat'])
        if not REGIO.contains(Point(lon, lat)):
            continue
        s = t.get('tourism')
        if s == 'attraction' and not t.get('name'):
            continue
        pts.append([r5(lon), r5(lat), [k for k, _ in TOER].index(s), (t.get('name') or '')[:60], (t.get('website') or '')[:100]])
    # toeristenbelasting (begroting) per gemeente
    def tb():
        dim = json.loads(curl('https://opendata.cbs.nl/ODataApi/odata/83642NED/GemeentelijkeHeffingenVanaf2017?$format=json'))['value']
        key = next(d['Key'] for d in dim if 'toerist' in d['Title'].lower())
        flt = f"GemeentelijkeHeffingenVanaf2017 eq '{key}' and substringof('JJ',Perioden)"
        url, rows = 'https://opendata.cbs.nl/ODataApi/odata/83642NED/TypedDataSet?' + urllib.parse.urlencode({'$format': 'json', '$filter': flt}), []
        while url:
            d = json.loads(curl(url)); rows += d['value']; url = d.get('odata.nextLink')
        return [r for r in rows if r['RegioS'].strip() in GMS]
    rows = bewaard('cbs-toeristenbelasting', tb)
    jaar = max(r['Perioden'] for r in rows if r['GemeentelijkeHeffingenIn1000Euro_1'] is not None)
    bel = {r['RegioS'].strip(): {'k': r['GemeentelijkeHeffingenIn1000Euro_1'], 'pi': r['GemeentelijkeHeffingenEuroInwoner_2']} for r in rows if r['Perioden'] == jaar}
    return {'punten': pts, 'soorten': [n for _, n in TOER], 'belasting': bel, 'belasting_jaar': int(jaar[:4])}


# ---------------------------------------------------------------- jeugd (GGD)
JEUGD = [('EnigeOfGroteMoeiteMetRondkomen_1', 'Gezin heeft moeite met rondkomen', 0), ('ErvarenGezondheidZeerGoed_3', 'Ervaart (zeer) goede gezondheid', 1),
         ('GelukkigVoelenMeestal_4', 'Voelt zich meestal gelukkig', 1), ('PsychischeKlachten_6', 'Psychische klachten', 0),
         ('EenzaamVaakTotAltijdAfg4Weken_15', 'Vaak tot altijd eenzaam', 0), ('WeinigGeenVertrouwenInToekomst_13', 'Weinig of geen vertrouwen in de toekomst', 0),
         ('PrestatiedrukRegelmatigVaak_35', 'Ervaart regelmatig prestatiedruk', 0), ('GepestOpSchoolEnOfOnline1xPM_45', 'Gepest (school of online, vaker dan 1× per maand)', 0),
         ('WekelijksSportenClubOfSportschool_25', 'Sport wekelijks bij club of sportschool', 1), ('Afg4WekenEenOfMeerGlazenAlcohol_50', 'Dronk alcohol in de afgelopen 4 weken', 0),
         ('RokenVapenWekelijks_61', 'Rookt of vapet wekelijks', 0), ('WietHasjInAfgelopen4WekenGebruikt_63', 'Gebruikte wiet of hasj (4 weken)', 0),
         ('RisicoOpProblemGebruikSocialeMedia_65', 'Risico op problematisch gebruik sociale media', 0), ('KanBijIemandTerechtBijProbleem_64', 'Kan bij iemand terecht met een probleem', 1)]


def jeugd():
    def maak():
        flt = "Persoonskenmerken eq 'T009002' and Marges eq 'MW00000' and (" + ' or '.join(f"RegioS eq '{c}'" for c in list(GMS) + ['NL01  ']) + ')'
        return json.loads(curl('https://dataderden.cbs.nl/ODataApi/odata/50131NED/TypedDataSet?' + urllib.parse.urlencode({'$format': 'json', '$filter': flt})))['value']
    rows = bewaard('cbs-jeugdmonitor-2023', maak)
    gebied = {}
    for r in rows:
        c = r['RegioS'].strip()
        gebied['nl' if c == 'NL01' else c] = {k: r.get(k) for k, _, _ in JEUGD}
    # regio: gewogen naar inwoners van 15 tot 25 jaar (benadering; de GGD publiceert geen regiocijfer voor deze vijf gemeenten samen)
    w = json.load(open(P('data', 'afgeleid', 'gemeenten_kwb.json'))) if os.path.exists(P('data', 'afgeleid', 'gemeenten_kwb.json')) else {}
    gew = {}
    for c in GMS:
        x = w.get(c, {}) if isinstance(w, dict) else {}
        gew[c] = (x.get('aantal_inwoners') or 1) * (x.get('percentage_personen_15_tot_25_jaar') or 12) / 100
    reg = {}
    for k, _, _ in JEUGD:
        s = sum(gew[c] for c in GMS if gebied.get(c, {}).get(k) is not None)
        reg[k] = round(sum(gebied[c][k] * gew[c] for c in GMS if gebied.get(c, {}).get(k) is not None) / s, 1) if s else None
    gebied['regio'] = reg
    return {'indicatoren': [{'k': k, 'n': n, 'goed': g} for k, n, g in JEUGD], 'gebied': gebied, 'jaar': 2023,
            'noot': 'Gezondheidsmonitor Jeugd 2023 van GGD’en en RIVM: scholieren in klas 2 en 4 van het voortgezet onderwijs, naar woongemeente. Regio: gewogen naar inwoners van 15 tot 25 jaar (benadering).'}


# ---------------------------------------------------------------- werkloosheid
def werk():
    def maak():
        flt = "Persoonskenmerken eq 'T009002' and (" + ' or '.join(f"RegioS eq '{c}'" for c in list(GMS) + ['NL01  ', 'PV28  ']) + ')'
        return json.loads(curl('https://opendata.cbs.nl/ODataApi/odata/86271NED/TypedDataSet?' + urllib.parse.urlencode({'$format': 'json', '$filter': flt})))['value']
    rows = bewaard('cbs-werkloosheid-86271', maak)
    jaren = sorted({r['Perioden'] for r in rows if r.get('Werkloosheidspercentage_13') is not None and r['RegioS'].strip() in GMS})
    uit = {}
    for r in rows:
        c = r['RegioS'].strip()
        k = 'nl' if c == 'NL01' else 'zh' if c == 'PV28' else c
        uit.setdefault(k, {})[r['Perioden'][:4]] = r.get('Werkloosheidspercentage_13')
    return {'pct': uit, 'jaar': int(jaren[-1][:4]) if jaren else None,
            'noot': 'Werkloze beroepsbevolking als percentage van de beroepsbevolking, 15 tot 75 jaar (CBS, Enquête Beroepsbevolking; per gemeente een driejaarsgemiddelde).'}


def main():
    f = P('data', 'meer.json')
    uit = json.load(open(f)) if os.path.exists(f) else {}
    stappen = {'wms': wms, 'woningbouw': woningbouw, 'energie': energie, 'warmte': warmte, 'fiets': fiets, 'toerisme': toerisme, 'jeugd': jeugd, 'werk': werk}
    for k in (DELEN or list(stappen)):
        print('==', k)
        uit[k] = stappen[k]()
    import datetime
    uit['opgehaald'] = datetime.date.today().isoformat()
    json.dump(uit, open(f, 'w'), ensure_ascii=False, separators=(',', ':'))
    print('geschreven:', f, os.path.getsize(f) // 1024, 'kB')


if __name__ == '__main__':
    main()
