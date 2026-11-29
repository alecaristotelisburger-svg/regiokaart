#!/usr/bin/env python3
"""Nieuwe kaartlagen en thema's (29-11-2026).

Gebruik:  .venv/bin/python scripts/nieuwe_lagen.py [--opnieuw] [onderdeel ...]
Onderdelen: wms bouw laad school kdv vierkant pbl banen ov

Ruwe antwoorden worden bewaard in bron-downloads/nieuw-2026/<onderdeel>.json.gz,
zodat een volgende keer zonder internet kan (behalve met --opnieuw).
Uitvoer: data/nieuw.json (in de pagina als DATA.nieuw).

Bronnen
- wms:      legenda's van live kaartlagen (Klimaateffectatlas: fundering en droogte; RIVM Atlas
            Leefomgeving: lucht, geluid, groen; PDOK ruimtelijke plannen: bestemmingen)
- bouw:     BAG-panden met status 'Bouw gestart' of 'Bouwvergunning verleend' (PDOK BAG-WFS)
- laad:     laadpunten voor elektrische auto's (OpenStreetMap, Overpass)
- school:   scholen basis-, speciaal en voortgezet onderwijs (DUO), adres -> punt via PDOK Locatieserver
- kdv:      kinderdagverblijven en BSO (Landelijk Register Kinderopvang; geen gastouders: woonadressen)
- vierkant: CBS-vierkanten 100 m, 2024 (PDOK)
- pbl:      PBL Startanalyse aardgasvrije buurten 2026 (buurt) + energielabels van woningen
- banen:    CBS 83582NED banen van werknemers naar sector per gemeente (december)
- ov:       vertrekken per halte op een gewone werkdag (GTFS van OVapi, ca. 300 MB, niet bewaard)
"""
import base64, csv, gzip, io, json, os, re, subprocess, sys, time, urllib.parse, zipfile
from concurrent.futures import ThreadPoolExecutor

from shapely.geometry import shape, Point
from shapely.ops import unary_union
from pyproj import Transformer

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
P = lambda *a: os.path.join(ROOT, *a)
RAW = P('bron-downloads', 'nieuw-2026')
os.makedirs(RAW, exist_ok=True)
OPNIEUW = '--opnieuw' in sys.argv
DELEN = [a for a in sys.argv[1:] if not a.startswith('--')]
GMS = {'GM0513': 'Gouda', 'GM0627': 'Waddinxveen', 'GM1892': 'Zuidplas', 'GM1901': 'Bodegraven-Reeuwijk', 'GM1931': 'Krimpenerwaard'}
UA = 'regiokaart/1.0'
RD2LL = Transformer.from_crs(28992, 4326, always_xy=True)

GEM = json.load(open(P('data', 'gemeenten.json')))
REGIO = unary_union([shape(f['geometry']) for f in GEM['features']])
REGIO_P = REGIO.buffer(0.0005)
GM_SHAPES = [(f['properties']['gemeentecode'], shape(f['geometry'])) for f in GEM['features']]


def gm_van(x, y):
    p = Point(x, y)
    for c, s in GM_SHAPES:
        if s.contains(p):
            return c
    return None


def curl(url, data=None, timeout=180, binair=False):
    cmd = ['curl', '-s', '-L', '-m', str(timeout), '-A', UA, '--fail']
    if data is not None:
        cmd += ['--data-urlencode', data]
    cmd.append(url)
    out = subprocess.run(cmd, capture_output=True).stdout
    return out if binair else out.decode('utf-8', 'replace')


def bewaard(naam, maak):
    f = os.path.join(RAW, naam + '.json.gz')
    if os.path.exists(f) and not OPNIEUW:
        return json.load(gzip.open(f, 'rt', encoding='utf-8'))
    d = maak()
    json.dump(d, gzip.open(f, 'wt', encoding='utf-8'), ensure_ascii=False)
    return d


def r5(v):
    return round(v, 5)


# ------------------------------------------------------------------ WMS-lagen
KEA = json.load(open(P('data', 'klimaat.json')))['wms']
RIVM = 'https://data.rivm.nl/geo/alo/wms'
PLU = 'https://service.pdok.nl/kadaster/ruimtelijke-plannen/wms/v1_0'
WMS = [
  {'k': 'fundering', 'naam': 'Fundering en droogte', 'id': 'lyrFund', 'bron': 'Klimaateffectatlas', 'url': KEA,
   'uitleg': 'Kans op schade aan funderingen en droogtestress uit de Klimaateffectatlas. Kies hieronder één kaart.',
   'kaarten': [
     ('paalrot', 'risicopaalrot_huidig', 'Paalrot (nu)', 'Aandeel panden op houten palen met kans op paalrot door een lage grondwaterstand, nu.', .7),
     ('paalrot2050', 'risicopaalrot_2050hoog', 'Paalrot (2050)', 'Idem in 2050, bij het snelle klimaatscenario (hoog).', .7),
     ('verschilzetting', 'risicoverschilzetting_2050hoog', 'Verschilzetting (2050)', 'Aandeel panden op staal (zonder palen) met kans op schade door ongelijke zakking van de bodem, 2050 (scenario hoog).', .7),
     ('droogte', 'droogtestress_huidig', 'Droogtestress (nu)', 'Hoeveel last planten en gewassen hebben van droogte, nu.', .65),
     ('droogte2050', 'droogtestress_2050hoog', 'Droogtestress (2050)', 'Idem in 2050, scenario hoog.', .65)]},
  {'k': 'leefomgeving', 'naam': 'Lucht, geluid en groen', 'id': 'lyrLeef', 'bron': 'RIVM Atlas Leefomgeving', 'url': RIVM,
   'uitleg': 'Luchtkwaliteit, geluid en groen van het RIVM (Atlas Leefomgeving). Kies hieronder één kaart.',
   'kaarten': [
     ('no2', 'rivm_nsl_20260401_gm_NO22024', 'Stikstofdioxide (NO₂) 2024', 'Jaargemiddelde concentratie stikstofdioxide in de buitenlucht (µg/m³), vooral van verkeer. WHO-advies: 10 µg/m³.', .6),
     ('pm25', 'rivm_nsl_20260401_gm_PM252024', 'Fijnstof (PM2,5) 2024', 'Jaargemiddelde concentratie fijnstof PM2,5 (µg/m³). WHO-advies: 5 µg/m³.', .6),
     ('geluid', 'rivm_20220601_Geluid_lden_allebronnen_2020', 'Geluid, alle bronnen (2020)', 'Geluidbelasting van weg-, trein- en vliegverkeer, industrie en windturbines samen (Lden, dB).', .6),
     ('wegverkeer', 'rivm_20250101_Geluid_lden_wegverkeer_2022', 'Geluid van wegverkeer (2022)', 'Geluidbelasting door wegverkeer (Lden, dB).', .6),
     ('groen', 'rivm_20240101_groenkaart_2022', 'Groen (2022)', 'Aandeel groen per 10 bij 10 meter (bomen, struiken en gras), uit luchtfoto’s.', .65),
     ('bomen', 'rivm_20240101_boomhoogte_2022', 'Boomhoogte (2022)', 'Hoogte van bomen en struiken, uit hoogtemetingen (AHN).', .7)]},
  {'k': 'plannen', 'naam': 'Bestemmingsplannen', 'id': 'lyrPlan', 'bron': 'Ruimtelijkeplannen.nl (PDOK)', 'url': PLU, 'minzoom': 14,
   'uitleg': 'Bestemmingen uit de bestemmingsplannen (ruimtelijkeplannen.nl). Sinds de Omgevingswet (2024) zijn dit de bestemmingen in het tijdelijke deel van het omgevingsplan; nieuwe regels staan in het Omgevingsloket. Pas zichtbaar vanaf ingezoomd niveau.',
   'kaarten': [
     ('enkel', 'enkelbestemming', 'Enkelbestemming', 'Waarvoor de grond bestemd is: wonen, bedrijf, groen, verkeer, agrarisch enzovoort.', .55),
     ('dubbel', 'dubbelbestemming', 'Dubbelbestemming', 'Extra laag met beperkingen, zoals waterstaat, leidingen of archeologie.', .55)]},
]


def legenda(url, laag):
    q = {'service': 'WMS', 'version': '1.3.0', 'request': 'GetLegendGraphic', 'format': 'image/png', 'layer': laag, 'sld_version': '1.1.0'}
    b = curl(url + ('&' if '?' in url else '?') + urllib.parse.urlencode(q), binair=True, timeout=60)
    if not b.startswith(b'\x89PNG'):
        b = curl(f'{url}/legend/{laag}/{laag}.png', binair=True, timeout=60)
    if not b.startswith(b'\x89PNG'):
        print('  geen legenda voor', laag)
        return None
    return 'data:image/png;base64,' + base64.b64encode(b).decode()


def wms():
    def maak():
        uit = {}
        for g in WMS:
            for k, laag, *_ in g['kaarten']:
                uit[laag] = legenda(g['url'], laag)
        return uit
    leg = bewaard('wms-legenda', maak)
    groepen = []
    for g in WMS:
        groepen.append({**{x: g[x] for x in g if x != 'kaarten'},
                        'kaarten': [{'k': k, 'laag': laag, 'naam': n, 'uitleg': u, 'op': op, 'legenda': leg.get(laag)} for k, laag, n, u, op in g['kaarten']]})
    return groepen


# ------------------------------------------------------------------ BAG: bouw in uitvoering
BAG = 'https://service.pdok.nl/lv/bag/wfs/v2_0'
BBOX_RD = (95000, 425000, 128000, 458000)


def bouw():
    def maak():
        uit = {}
        for st in ['Bouw gestart', 'Bouwvergunning verleend']:
            flt = ('<fes:Filter xmlns:fes="http://www.opengis.net/fes/2.0" xmlns:gml="http://www.opengis.net/gml/3.2"><fes:And>'
                   f'<fes:PropertyIsEqualTo><fes:ValueReference>status</fes:ValueReference><fes:Literal>{st}</fes:Literal></fes:PropertyIsEqualTo>'
                   '<fes:BBOX><fes:ValueReference>geom</fes:ValueReference><gml:Envelope srsName="urn:ogc:def:crs:EPSG::28992">'
                   f'<gml:lowerCorner>{BBOX_RD[0]} {BBOX_RD[1]}</gml:lowerCorner><gml:upperCorner>{BBOX_RD[2]} {BBOX_RD[3]}</gml:upperCorner></gml:Envelope></fes:BBOX></fes:And></fes:Filter>')
            rijen, start = [], 0
            while True:
                q = {'service': 'WFS', 'version': '2.0.0', 'request': 'GetFeature', 'typeNames': 'bag:pand', 'outputFormat': 'application/json',
                     'srsName': 'EPSG:28992', 'count': 1000, 'startIndex': start, 'filter': flt}
                d = json.loads(curl(BAG + '?' + urllib.parse.urlencode(q), timeout=240))
                fs = d.get('features', [])
                for f in fs:
                    c = shape(f['geometry']).centroid
                    p = f['properties']
                    rijen.append([round(c.x, 1), round(c.y, 1), p.get('bouwjaar'), p.get('identificatie'), round(shape(f['geometry']).area)])
                print(f'  BAG {st}: {len(rijen)}')
                if len(fs) < 1000:
                    break
                start += 1000
            uit[st] = rijen
        return uit
    raw = bewaard('bag-bouw', maak)
    punten = []
    for i, st in enumerate(['Bouw gestart', 'Bouwvergunning verleend']):
        for x, y, bj, idf, opp in raw[st]:
            lon, lat = RD2LL.transform(x, y)
            gm = gm_van(lon, lat)
            if gm:
                punten.append([r5(lon), r5(lat), i, bj, idf, opp, gm])
    return {'punten': punten, 'status': ['Bouw gestart', 'Bouwvergunning verleend']}


# ------------------------------------------------------------------ laadpunten (OSM)
def laad():
    q = '[out:json][timeout:150];(node["amenity"="charging_station"](51.81,4.44,52.20,4.98);way["amenity"="charging_station"](51.81,4.44,52.20,4.98););out center tags;'
    def maak():
        for poging in range(6):
            for s in ['https://overpass-api.de/api/interpreter', 'https://overpass.private.coffee/api/interpreter', 'https://overpass.kumi.systems/api/interpreter']:
                t = curl(s, data='data=' + q, timeout=200)
                if '"elements"' in t:
                    return json.loads(t)
                print('  overpass bezet:', s)
            time.sleep(20)
        raise SystemExit('Overpass gaf geen antwoord; probeer later opnieuw')
    d = bewaard('osm-laadpunten', maak)
    uit = []
    for e in d['elements']:
        lon, lat = (e['lon'], e['lat']) if 'lon' in e else (e['center']['lon'], e['center']['lat'])
        if not REGIO_P.contains(Point(lon, lat)):
            continue
        t = e.get('tags', {})
        n = t.get('capacity') or t.get('socket:type2') or t.get('socket:type2_combo')
        try:
            n = int(str(n).split(';')[0])
        except Exception:
            n = None
        snel = any(k in t for k in ('socket:type2_combo', 'socket:chademo', 'socket:tesla_supercharger')) or 'snel' in (t.get('name', '') + t.get('description', '')).lower()
        uit.append([r5(lon), r5(lat), n, 1 if snel else 0, (t.get('operator') or t.get('network') or '')[:40]])
    return uit


# ------------------------------------------------------------------ geocoderen
LOC = 'https://api.pdok.nl/bzk/locatieserver/search/v3_1/free'


def geocode(adressen):
    def een(a):
        pc, nr = a
        q = {'q': f'{pc} {nr}', 'fq': 'type:adres', 'rows': 1, 'fl': 'centroide_ll,weergavenaam'}
        try:
            d = json.loads(curl(LOC + '?' + urllib.parse.urlencode(q), timeout=40))
            doc = d['response']['docs'][0]
            m = re.match(r'POINT\(([\d.]+) ([\d.]+)\)', doc['centroide_ll'])
            return [float(m.group(1)), float(m.group(2))]
        except Exception:
            return None
    with ThreadPoolExecutor(6) as ex:
        return list(ex.map(een, adressen))


def huisnr(s):
    m = re.search(r'(\d+)\s*([A-Za-z]?)\b', s or '')
    return (m.group(1) + (m.group(2) or '')) if m else ''


# ------------------------------------------------------------------ scholen (DUO)
DUO = [('bo', 'https://duo.nl/open_onderwijsdata/images/02.-alle-schoolvestigingen-basisonderwijs.csv'),
       ('vo', 'https://duo.nl/open_onderwijsdata/images/02.-alle-vestigingen-vo.csv')]
GMNR = {c[2:]: c for c in GMS}


def school():
    def maak():
        rijen = []
        for soort, url in DUO:
            b = curl(url, timeout=120, binair=True)
            try:
                t = b.decode('utf-8')
            except UnicodeDecodeError:
                t = b.decode('cp1252')   # DUO levert Windows-tekens
            if not t.startswith('PROVINCIE'):
                print('  DUO niet gevonden:', url)
                continue
            for r in csv.DictReader(io.StringIO(t), delimiter=';'):
                if r.get('GEMEENTENUMMER', '').zfill(4) in GMNR:
                    rijen.append({'soort': soort, 'naam': r['VESTIGINGSNAAM'].strip(), 'pc': r['POSTCODE'].replace(' ', ''),
                                  'nr': huisnr(r.get('HUISNUMMER-TOEVOEGING')), 'plaats': r['PLAATSNAAM'].strip().title(),
                                  'gm': GMNR[r['GEMEENTENUMMER'].zfill(4)], 'denom': r.get('DENOMINATIE', '').strip(),
                                  'struct': r.get('ONDERWIJSSTRUCTUUR', '').strip(), 'web': r.get('INTERNETADRES', '').strip()})
        for r, ll in zip(rijen, geocode([(r['pc'], r['nr']) for r in rijen])):
            r['ll'] = ll
        return rijen
    rijen = bewaard('duo-scholen', maak)
    S = {'bo': 0, 'so': 1, 'vo': 2}
    return [[r5(r['ll'][0]), r5(r['ll'][1]), S[r['soort']], r['naam'], r['plaats'], r['denom'], r['struct'], r['gm']] for r in rijen if r.get('ll')]


# ------------------------------------------------------------------ kinderopvang (LRK)
def kdv():
    def maak():
        t = subprocess.run(['curl', '-s', '-L', '-m', '200', '-A', 'Mozilla/5.0', 'https://www.landelijkregisterkinderopvang.nl/opendata/export_opendata_lrk.csv'], capture_output=True).stdout.decode('utf-8', 'replace')
        rijen = []
        for r in csv.DictReader(io.StringIO(t), delimiter=';'):
            code = 'GM' + r.get('cbs_code', '').zfill(4)
            if code in GMS and r['status'] == 'Ingeschreven' and r['type_oko'] in ('KDV', 'BSO'):
                rijen.append({'type': r['type_oko'], 'naam': r['actuele_naam_oko'].strip(), 'plaatsen': r['aantal_kindplaatsen'],
                              'pc': r['opvanglocatie_postcode'], 'nr': huisnr(r['opvanglocatie_adres']), 'plaats': r['opvanglocatie_woonplaats'].strip(), 'gm': code})
        for r, ll in zip(rijen, geocode([(r['pc'], r['nr']) for r in rijen])):
            r['ll'] = ll
        return rijen
    rijen = bewaard('lrk-kinderopvang', maak)
    out = []
    for r in rijen:
        if r.get('ll'):
            try:
                n = int(r['plaatsen'])
            except Exception:
                n = None
            out.append([r5(r['ll'][0]), r5(r['ll'][1]), 0 if r['type'] == 'KDV' else 1, r['naam'], r['plaats'], n, r['gm']])
    return out


# ------------------------------------------------------------------ CBS-vierkanten 100 m
VK = 'https://api.pdok.nl/cbs/vierkantstatistieken100m/ogc/v1/collections/vierkant100/items'
VK_VELD = ['aantal_inwoners', 'aantal_woningen', 'aantal_inwoners_65_jaar_en_ouder', 'aantal_inwoners_0_tot_15_jaar']  # WOZ en gas zijn voor 2024 nog leeg


def vierkant():
    def maak():
        b = REGIO.bounds
        rijen = []
        # in stroken, anders worden de pagina's erg lang
        stap = 0.04
        x = b[0]
        while x < b[2]:
            url = VK + '?' + urllib.parse.urlencode({'f': 'json', 'limit': 1000, 'bbox': f'{x},{b[1]},{min(x + stap, b[2])},{b[3]}', 'jaarcode': 2024})
            while url:
                d = json.loads(curl(url, timeout=240))
                for f in d.get('features', []):
                    p = f['properties']
                    if p.get('jaarcode') != 2024:
                        continue
                    rijen.append([p['crs28992res100m']] + [p.get(k) for k in VK_VELD])
                url = next((l['href'] for l in d.get('links', []) if l['rel'] == 'next'), None)
            print(f'  vierkanten tot lengte {x:.2f}: {len(rijen)}')
            x += stap
        return rijen
    rijen = bewaard('cbs-vierkant100-2024', maak)
    gezien, uit = set(), []
    for code, *v in rijen:
        if code in gezien:
            continue
        gezien.add(code)
        m = re.match(r'E(\d+)N(\d+)', code)
        e, n = int(m.group(1)), int(m.group(2))
        lon, lat = RD2LL.transform(e * 100 + 50, n * 100 + 50)
        if not REGIO.contains(Point(lon, lat)):
            continue
        v = [None if (x is None or (isinstance(x, (int, float)) and x < 0)) else x for x in v]
        if not v[0] and not v[1]:
            continue
        uit.append([e, n] + v)
    return {'velden': ['e', 'n'] + VK_VELD, 'cellen': uit, 'jaar': 2024}


# ------------------------------------------------------------------ PBL Startanalyse + energielabels
PBL_DIR = P('bron-downloads', 'pbl-startanalyse-2026')
STRAT = {'s1': 'Individuele elektrische warmtepomp', 's2': 'Warmtenet met midden- of hoge temperatuur', 's3': 'Warmtenet met lage temperatuur',
         's4': 'Hybride warmtepomp met klimaatneutraal gas', 'Ref': 'Geen (blijft aardgas)'}


def getal(s):
    try:
        return float(str(s).replace(',', '.'))
    except Exception:
        return None


def pbl():
    buurt = {}
    for g in ['Gouda', 'Waddinxveen', 'Zuidplas', 'Bodegraven-Reeuwijk', 'Krimpenerwaard']:
        z = zipfile.ZipFile(os.path.join(PBL_DIR, g + '.zip'))
        lees = lambda naam: list(csv.reader(io.TextIOWrapper(z.open(next(n for n in z.namelist() if n.endswith(naam))), encoding='utf-8-sig'), delimiter=';'))
        r = lees('_strategie.csv')
        h = r[0]
        ci, lk = h.index('Code_Indicator'), h.index('Laagste_Nationale_Kosten')
        for x in r[1:]:
            b = buurt.setdefault(x[0], {})
            if x[ci] == 'V01_Strategievariant':
                b['pbl_s'] = x[lk]
            elif x[ci] == 'H18_Nat_meerkost_WEQ':
                b['pbl_meerkost'] = getal(x[lk])
            elif x[ci] == 'A01_Aansl_aardgas':
                b['pbl_gas'] = getal(x[lk])
            elif x[ci] == 'H15_CO2_uitstoot':
                b['pbl_co2'] = getal(x[lk])
        r = lees('_totaalbebouwing.csv')
        h = r[0]
        i = h.index('Woning_Energielabel')
        for x in r[1:]:
            b = buurt.setdefault(x[h.index('I01_buurtcode')], {})
            v = [getal(x[i + k]) or 0 for k in range(1, 9)]  # A+, B, C, D, E, F, G, geen
            b['el_n_ab'] = v[0] + v[1]
            b['el_n_efg'] = v[4] + v[5] + v[6]
            b['el_n_label'] = sum(v[:7])
            b['el_n_geen'] = v[7]
            b['el_n_won'] = sum(v)
            b['pbl_weq'] = getal(x[h.index('I11_woningequivalenten')])
            b['pbl_won'] = getal(x[h.index('I09_aantal_woningen')])
    out = {}
    for c, b in buurt.items():
        if not c.startswith('BU'):
            continue
        s = (b.get('pbl_s') or '')
        groep = 'Ref' if s.startswith('Ref') else s[:2]
        o = {'pbl_strat': groep if groep in STRAT else None}
        w = b.get('pbl_weq') or 0
        o['pbl_meerkost'] = b.get('pbl_meerkost') if w >= 10 else None
        o['pbl_weq'] = w
        o['pbl_co2_n'] = b.get('pbl_co2')
        for k in ['el_n_ab', 'el_n_efg', 'el_n_label', 'el_n_geen', 'el_n_won']:
            o[k] = b.get(k)
        nl, nw = b.get('el_n_label') or 0, b.get('el_n_won') or 0
        o['el_ab'] = round(100 * b['el_n_ab'] / nl, 1) if nl >= 10 else None
        o['el_efg'] = round(100 * b['el_n_efg'] / nl, 1) if nl >= 10 else None
        o['el_geen'] = round(100 * b['el_n_geen'] / nw, 1) if nw >= 10 else None
        out[c] = o
    return {'buurt': out, 'strategie': STRAT}


# ------------------------------------------------------------------ banen per sector (CBS)
SECT = [('T001081', 'Totaal'), ('301000', 'Landbouw'), ('307500', 'Industrie'), ('350000', 'Bouw'), ('354200', 'Handel'),
        ('383100', 'Vervoer en opslag'), ('389100', 'Horeca'), ('391600', 'ICT'), ('396300', 'Financiële diensten'),
        ('300010', 'Zakelijke diensten'), ('417400', 'Openbaar bestuur'), ('419000', 'Onderwijs'), ('422400', 'Zorg en welzijn'),
        ('428100', 'Cultuur, sport, recreatie'), ('435500', 'Overige diensten'), ('346600', 'Energie'), ('348000', 'Water en afval'), ('402000', 'Onroerend goed')]


def banen():
    def maak():
        regs = list(GMS) + ['NL01  ']
        flt = '(' + ' or '.join(f"RegioS eq '{r}'" for r in regs) + ") and substringof('JJ',Perioden)"
        url = 'https://opendata.cbs.nl/ODataApi/odata/83582NED/TypedDataSet?' + urllib.parse.urlencode({'$format': 'json', '$filter': flt})
        rows = []
        while url:
            d = json.loads(curl(url, timeout=240))
            rows += d['value']
            url = d.get('odata.nextLink')
        return rows
    rows = bewaard('cbs-banen-83582', maak)
    jaren = sorted({r['Perioden'] for r in rows if r['BanenVanWerknemersInDecember_1'] is not None})
    jaar = jaren[-1]
    tot = {}
    for r in rows:
        if r['Perioden'] == jaar:
            tot.setdefault(r['RegioS'].strip(), {})[r['BedrijfstakkenBranchesSBI2008'].strip()] = r['BanenVanWerknemersInDecember_1']
    vroeger = {}
    oud = [j for j in jaren if int(j[:4]) == int(jaar[:4]) - 5]
    for r in rows:
        if oud and r['Perioden'] == oud[0] and r['BedrijfstakkenBranchesSBI2008'].strip() == 'T001081':
            vroeger[r['RegioS'].strip()] = r['BanenVanWerknemersInDecember_1']
    gebied = {}
    for c in list(GMS) + ['NL01']:
        t = tot.get(c, {})
        gebied['nl' if c == 'NL01' else c] = {'totaal': t.get('T001081'), 'vijfjaar': vroeger.get(c),
                                               'sector': {k: t.get(k) for k, _ in SECT[1:]}}
    reg = {'totaal': sum(gebied[c]['totaal'] or 0 for c in GMS), 'vijfjaar': sum(gebied[c]['vijfjaar'] or 0 for c in GMS),
           'sector': {k: sum(gebied[c]['sector'][k] or 0 for c in GMS) for k, _ in SECT[1:]}}
    gebied['regio'] = reg
    return {'jaar': int(jaar[:4]), 'basisjaar': int(oud[0][:4]) if oud else None, 'namen': dict(SECT[1:]), 'gebied': gebied,
            'noot': 'Banen van werknemers in december (CBS 83582NED; afgerond op honderdtallen). Zelfstandigen tellen niet mee.'}


# ------------------------------------------------------------------ OV: vertrekken per halte
GTFS = os.environ.get('GTFS_ZIP') or os.path.join(RAW, 'gtfs-nl.zip')
DATUM = os.environ.get('GTFS_DATUM', '')


def ov():
    def maak():
        if not os.path.exists(GTFS):
            raise SystemExit('Zet de GTFS-zip van gtfs.ovapi.nl in ' + GTFS + ' (of GTFS_ZIP=...)')
        z = zipfile.ZipFile(GTFS)
        rd = lambda n: csv.DictReader(io.TextIOWrapper(z.open(n), encoding='utf-8-sig'))
        feed = next(rd('feed_info.txt'))
        # gewone dinsdag: de tweede dinsdag na het begin van de dienstregeling
        import datetime
        d0 = datetime.datetime.strptime(feed['feed_start_date'], '%Y%m%d')
        dag = d0 + datetime.timedelta(days=(1 - d0.weekday()) % 7 + 7)
        datum = DATUM or dag.strftime('%Y%m%d')
        actief = {r['service_id'] for r in rd('calendar_dates.txt') if r['date'] == datum and r['exception_type'] == '1'}
        b = REGIO_P.bounds
        stops = {}
        for r in rd('stops.txt'):
            if r['location_type'] not in ('0', ''):
                continue
            lon, lat = float(r['stop_lon']), float(r['stop_lat'])
            if b[0] <= lon <= b[2] and b[1] <= lat <= b[3] and REGIO_P.contains(Point(lon, lat)):
                stops[r['stop_id']] = (r['stop_name'], lon, lat, r['parent_station'])
        routes = {r['route_id']: (r['route_short_name'], r['route_type'], r['agency_id']) for r in rd('routes.txt')}
        trips = {}
        for r in rd('trips.txt'):
            if r['service_id'] in actief:
                trips[r['trip_id']] = r['route_id']
        tel = {}
        for r in rd('stop_times.txt'):
            s = r['stop_id']
            if s in stops and r['trip_id'] in trips and r['pickup_type'] != '1':
                t = tel.setdefault(s, [0, set(), set()])
                t[0] += 1
                rt = routes.get(trips[r['trip_id']])
                if rt:
                    t[1].add(rt[0])
                    t[2].add(rt[1])
        # perrons van dezelfde halte samenvoegen (parent_station of naam + afstand)
        groep = {}
        for s, (n, lon, lat, par) in stops.items():
            if s not in tel:
                continue
            k = par or (n + f'{round(lon, 3)}{round(lat, 3)}')
            g = groep.setdefault(k, {'n': n, 'x': [], 'y': [], 'v': 0, 'l': set(), 't': set()})
            g['x'].append(lon); g['y'].append(lat); g['v'] += tel[s][0]; g['l'] |= tel[s][1]; g['t'] |= tel[s][2]
        uit = []
        for g in groep.values():
            uit.append([sum(g['x']) / len(g['x']), sum(g['y']) / len(g['y']), g['n'], g['v'], sorted(g['l'], key=lambda s: (len(s), s)), sorted(g['t'])])
        return {'datum': datum, 'haltes': uit}
    d = bewaard('gtfs-vertrekken', maak)
    haltes = [[r5(x), r5(y), n, v, ' '.join(l)[:80], 1 if '2' in t else 0] for x, y, n, v, l, t in d['haltes']]
    return {'datum': d['datum'], 'haltes': sorted(haltes, key=lambda h: -h[3])}


# ------------------------------------------------------------------
def main():
    f = P('data', 'nieuw.json')
    uit = json.load(open(f)) if os.path.exists(f) else {}
    stappen = {'wms': wms, 'bouw': bouw, 'laad': laad, 'school': school, 'kdv': kdv, 'vierkant': vierkant, 'pbl': pbl, 'banen': banen, 'ov': ov}
    for k in (DELEN or list(stappen)):
        print('==', k)
        uit[k] = stappen[k]()
        n = uit[k]
        print('  ', len(n) if isinstance(n, list) else {a: (len(b) if isinstance(b, (list, dict)) else b) for a, b in n.items()})
    import datetime
    uit['opgehaald'] = datetime.date.today().isoformat()
    json.dump(uit, open(f, 'w'), ensure_ascii=False, separators=(',', ':'))
    print('geschreven:', f, os.path.getsize(f) // 1024, 'kB')


if __name__ == '__main__':
    main()
