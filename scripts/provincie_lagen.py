#!/usr/bin/env python3
"""Kaartlagen en buurtcijfers van de Provincie Zuid-Holland (30-11-2026).

Gebruik:  .venv/bin/python scripts/provincie_lagen.py [--opnieuw] [onderdeel ...]
Onderdelen: buurt bodem netplan verkeer stations kwaliteit woonbeleid molo winkels bedrijven ov
Bron: WFS geodata.zuid-holland.nl/geoserver/<werkruimte>/wfs (per werkruimte; de algemene GetCapabilities geeft 401).
Ruwe antwoorden: bron-downloads/provincie-2026/<naam>.json.gz. Uitvoer: data/prov.json (DATA.prov);
het onderdeel 'ov' overschrijft data/buslines.json en data/busstops.json (vervangt de OpenStreetMap-buslijnen).
"""
import gzip, json, os, re, subprocess, sys, urllib.parse
from shapely.geometry import shape, Point, mapping
from shapely.ops import unary_union, transform as shp_transform
from pyproj import Transformer

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
P = lambda *a: os.path.join(ROOT, *a)
RAW = P('bron-downloads', 'provincie-2026'); os.makedirs(RAW, exist_ok=True)
OPNIEUW = '--opnieuw' in sys.argv
DELEN = [a for a in sys.argv[1:] if not a.startswith('--')]
ZH = 'https://geodata.zuid-holland.nl/geoserver'
RD2LL = Transformer.from_crs(28992, 4326, always_xy=True)
LL2RD = Transformer.from_crs(4326, 28992, always_xy=True)
GEM = json.load(open(P('data', 'gemeenten.json')))
GMS = {f['properties']['gemeentecode']: f['properties']['gemeentenaam'] for f in GEM['features']}
GM_RD = [(f['properties']['gemeentenaam'], shp_transform(LL2RD.transform, shape(f['geometry']))) for f in GEM['features']]
REGIO = unary_union([shape(f['geometry']) for f in GEM['features']])
REGIO_RD = shp_transform(LL2RD.transform, REGIO)
REGIO_B = REGIO_RD.buffer(300)
BB = [int(v) for v in REGIO_RD.bounds]
BUURTEN = {f['properties']['buurtcode'] for f in json.load(open(P('data', 'buurten.json')))['features']}


def curl(url, timeout=300):
    return subprocess.run(['curl', '-s', '-L', '-m', str(timeout), '-A', 'regiokaart/1.0', url], capture_output=True).stdout.decode('utf-8', 'replace')


def bewaard(naam, maak):
    f = os.path.join(RAW, naam + '.json.gz')
    if os.path.exists(f) and not OPNIEUW:
        return json.load(gzip.open(f, 'rt', encoding='utf-8'))
    d = maak()
    json.dump(d, gzip.open(f, 'wt', encoding='utf-8'), ensure_ascii=False)
    return d


def wfs(laag, bbox=True):
    def maak():
        ws = laag.split(':')[0]
        feats, start = [], 0
        while True:
            q = {'service': 'WFS', 'version': '2.0.0', 'request': 'GetFeature', 'typeNames': laag, 'outputFormat': 'application/json',
                 'srsName': 'EPSG:28992', 'count': 2000, 'startIndex': start}
            if bbox:
                q['bbox'] = ','.join(map(str, BB)) + ',EPSG:28992'
            t = curl(f'{ZH}/{ws}/wfs?' + urllib.parse.urlencode(q))
            try:
                fs = json.loads(t)['features']
            except Exception:
                print('  WFS-fout', laag, t[:200]); fs = []
            feats += fs
            if len(fs) < 2000:
                break
            start += 2000
        print(f'  {laag}: {len(feats)}')
        return feats
    return bewaard(laag.replace(':', '_').lower(), maak)


def r5(v):
    return round(v, 5)


def ll(g_rd, tol=0, knip=True):
    g = shape(g_rd) if isinstance(g_rd, dict) else g_rd
    if knip:
        g = g.intersection(REGIO_B)
    if g.is_empty:
        return None
    if tol:
        g = g.simplify(tol, preserve_topology=True)
    m = mapping(shp_transform(RD2LL.transform, g))
    if m['type'] == 'GeometryCollection':
        return None
    rond = lambda c: [rond(x) for x in c] if isinstance(c[0], (list, tuple)) else [r5(c[0]), r5(c[1])]
    return {'type': m['type'], 'coordinates': rond(m['coordinates'])}


def fc(items):
    return {'type': 'FeatureCollection', 'features': [{'type': 'Feature', 'properties': p, 'geometry': g} for g, p in items if g]}


def pt(g_rd, strikt=False):
    g = shape(g_rd)
    c = g if g.geom_type == 'Point' else g.representative_point() if g.geom_type != 'MultiPoint' else g.geoms[0]
    if not (REGIO_RD if strikt else REGIO_B).contains(c):
        return None
    lon, lat = RD2LL.transform(c.x, c.y)
    return [r5(lon), r5(lat)]


def gm_van(c):
    p = Point(*LL2RD.transform(c[0], c[1]))
    return next((n for n, s in GM_RD if s.contains(p)), '')


def num(v, f=1.0):
    try:
        x = float(str(v).replace(',', '.')) if v not in (None, '', ' ') else None
        return None if x is None or x < -9999 else round(x * f, 2)
    except Exception:
        return None


# ---------------------------------------------------------------- buurtcijfers
def buurt():
    uit = {}
    zet = lambda c, k, v: uit.setdefault(c, {}).__setitem__(k, v) if c in BUURTEN and v is not None else None
    for f in wfs('samenleving:WOONZORGWIJZER_BUURTEN'):
        p = f['properties']
        for k, veld in [('wzw_dem', 'PHG_DEM'), ('wzw_lvb', 'PHG_LVB'), ('wzw_som', 'PHG_SOM'), ('wzw_zin', 'PHG_ZIN'), ('wzw_psy1', 'PHG_PSY1'), ('wzw_psy2', 'PHG_PSY2')]:
            zet(p['code'], k, num(p.get(veld), 100))
    for f in wfs('energie:ENERGIEARMOEDE_BUURT'):
        p = f['properties']
        c = 'BU' + str(p.get('BU_CODE') or '')[2:]
        zet(c, 'ea_totaal', num(p.get('F_1_2_of_3')))
        zet(c, 'ea_lilek', num(p.get('F_3_sociaal_minimum_en_ongunsti')))
        zet(c, 'ea_won', num(p.get('Aantal_woningen')))
    for f in wfs('samenleving:GEZONDZH_SES_BUURT'):
        p = f['properties']
        zet(p['buurtcode'], 'ses_totaal', num(p.get('SES_WOA_Totaalscore')))
        zet(p['buurtcode'], 'ses_welvaart', num(p.get('SES_WOA_Deelscore_FinancieleWelvaart')))
    for f in wfs('samenleving:GEZONDZH_SOCIALE_KWETSBAARHEID_HITTE'):
        p = f['properties']
        zet(p['buurtcode'], 'hitte_minimum', num(p.get('percentage_huishoudens_sociaal_minimum')))
        zet(p['buurtcode'], 'hitte_overgewicht', num(p.get('percentage_extreem_overgewicht_ouderen_65plus')))
    for f in wfs('ruimte:BEREIKBAARHEIDSANALYSESPZH_GOUDAPPEL2024_BUURTENCIJFERS2019_2023_ZH_UT'):
        p = f['properties']
        # 2023, 30 minuten: ov_2002, fiets03, auto_03 (veldnamen zijn afgekapt; 20/30/45 min staan op volgorde)
        zet(p['bu_code'], 'bereik_ov', num(p.get('aantal_arbeidsplaatsen_ov_2002')))
        zet(p['bu_code'], 'bereik_fiets', num(p.get('aantal_arbeidsplaatsen_fiets03')))
        zet(p['bu_code'], 'bereik_auto', num(p.get('aantal_arbeidsplaatsen_auto_03')))
        v19, v23 = num(p.get('aantal_arbeidsplaatsen_ov_2000')), num(p.get('aantal_arbeidsplaatsen_ov_2002'))
        if v19 and v23:
            zet(p['bu_code'], 'bereik_ov_tr', round(100 * (v23 - v19) / v19, 1))
    print('  buurten met cijfers:', len(uit), 'van', len(BUURTEN))
    return uit


# ---------------------------------------------------------------- bodem
def bodem():
    vlak = [(ll(f['geometry'], 10), {'f': (f['properties'].get('FUNCTIEBEP') or '').strip(), 'z': (f['properties'].get('ZONE_') or '').strip(),
                                     'g': (f['properties'].get('GLOBALE_K_') or '').strip()}) for f in wfs('bodem:BB_BODEMKWALITEIT_DIFFUUS')]
    spoed = []
    for f in wfs('bodem:BS_SPOEDLOCATIES'):
        p, c = f['properties'], pt(f['geometry'], True)
        if c:
            risico = [n for n, k in [('mens', 'Risico_humaan'), ('verspreiding', 'Risico_verspreiding'), ('natuur', 'Risico_ecologie')] if p.get(k)]
            spoed.append(c + [p.get('Locatienaam') or '', ', '.join(risico), p.get('Sanering_gestart') or '', p.get('Afgehandeld') or '', p.get('Omgevingsdienst') or ''])
    return {'diffuus': fc(vlak), 'spoed': spoed}


# ---------------------------------------------------------------- investeringen in het stroomnet
def netplan():
    pts, lijnen = [], []
    for f in wfs('energie:RV_ET_INVESTERINGSPLANNEN_STEDIN_2026_PZH_PUNT'):
        p, c = f['properties'], pt(f['geometry'])
        if c: pts.append(c + ['Stedin', f"{p.get('stationsna') or ''} {p.get('spanningsn') or ''}".strip(), ('Nieuw station' if p.get('nieuwstati') == 'Ja' else 'Uitbreiding station'), p.get('jaar_tg_in') or ''])
    for f in wfs('energie:RV_ET_INVESTERINGSPLANNEN_LIANDER_2026_PZH_PUNT'):
        p, c = f['properties'], pt(f['geometry'])
        if c: pts.append(c + ['Liander', p.get('Type_stion') or '', p.get('Legenda') or '', ''])
    for f in wfs('energie:RV_ET_INVESTERINGSPLANNEN_TENNET_2025_PZH_PUNT'):
        p, c = f['properties'], pt(f['geometry'])
        if c: pts.append(c + ['TenneT', p.get('projectnaa') or '', f"{p.get('werkzaamhe') or ''} ({p.get('ip_fase_Vi') or ''})", p.get('ibn_jaar_i') or ''])
    for f in wfs('energie:RV_ET_INVESTERINGSPLANNEN_LIANDER_2026_PZH_LIJN'):
        lijnen.append((ll(f['geometry'], 10), {'nb': 'Liander', 'n': f['properties'].get('Legenda') or '', 'j': ''}))
    for f in wfs('energie:RV_ET_INVESTERINGSPLANNEN_TENNET_2025_PZH_LIJN'):
        p = f['properties']
        lijnen.append((ll(f['geometry'], 10), {'nb': 'TenneT', 'n': f"{p.get('n_projectn') or ''} ({p.get('kv') or ''}, {p.get('bovengrond') or ''})", 'j': p.get('N_ibn_jaar') or ''}))
    return {'punten': pts, 'lijnen': fc(lijnen)}


# ---------------------------------------------------------------- verkeersdrukte
def verkeer():
    items = []
    for f in wfs('verkeer:VERKEERSINTENSITEIT_MEETVAKKEN_PZH_WERKDAG'):
        p = f['properties']
        jaren = sorted(int(k[7:]) for k, v in p.items() if re.match(r'totaal_\d{4}$', k) and v)
        if not jaren:
            continue
        j = jaren[-1]
        items.append((ll(f['geometry'], 5), {'v': p[f'totaal_{j}'], 'j': j, 'w': p.get('Wegnummer') or '', 'n': p.get('Wegvak_hmp_oplopend') or '', 'b': 'provincie'}))
    for f in wfs('verkeer:VERKEERSINTENSITEIT_RIJKSWEGEN_WERKDAG'):
        p = f['properties']
        if p.get('Verkeersintensiteit_alle_voertu'):
            items.append((ll(f['geometry'], 5), {'v': p['Verkeersintensiteit_alle_voertu'], 'j': p.get('jaar'), 'w': p.get('Wegnummer') or '', 'n': p.get('Naam_wegvak') or '', 'b': 'Rijkswaterstaat'}))
    return fc(items)


# ---------------------------------------------------------------- reizigers per station
def stations():
    uit = []
    for f in wfs('verkeer:OV_IN_EN_UITSTAPPERS_TREINSTATIONS'):
        p, c = f['properties'], pt(f['geometry'], True)
        if not c:
            continue
        reeks = {int(k[5:]): v for k, v in p.items() if re.match(r'jaar_\d{4}$', k) and v}
        if reeks:
            uit.append(c + [p.get('station'), p.get('type_station') or '', reeks])
    return uit


# ---------------------------------------------------------------- kwaliteitskaart
def kwaliteit():
    land = [(ll(f['geometry'], 25), {'l': f['properties'].get('Legenda'), 'h': f['properties'].get('Hoofdcategorie') or ''}) for f in wfs('ruimte:KWALITEITSKAART2024ZH_LANDSCHAPPEN')]
    kern = [(ll(f['geometry'], 5), {'l': 'Historische kern'}) for f in wfs('ruimte:KWALITEITSKAART2024ZH_HISTORISCHE_CENTRUMS_HISTORISCHE_KERNEN')]
    kern += [(ll(f['geometry'], 5), {'l': 'Stedelijk centrumgebied'}) for f in wfs('ruimte:KWALITEITSKAART2024ZH_STEDELIJK_CENTRUMGEBIED')]
    lint = [(ll(f['geometry'], 5), {'l': f['properties'].get('Legenda'), 's': 'lint'}) for f in wfs('ruimte:KWALITEITSKAART2024ZH_BEBOUWINGSLINTEN')]
    lint += [(ll(f['geometry'], 5), {'l': f['properties'].get('Legenda'), 's': 'dijk'}) for f in wfs('ruimte:KWALITEITSKAART2024ZH_DIJKEN')]
    return {'landschap': fc(land), 'kernen': fc(kern), 'lijnen': fc(lint)}


def woonbeleid():
    return fc([(ll(f['geometry'], 5), {'s': f['properties'].get('Onderverdeling') or ''}) for f in wfs('omgevingsbeleid:WOONBELEID_INSTRUMENTEN')
               if f['properties'].get('Onderverdeling') not in ('Provincie Zuid-Holland',)])


def molo():
    a = [(ll(f['geometry'], 4), {'k': f['properties'].get('Klasse_2026'), 'n': f['properties'].get('Buurt') or ''}) for f in wfs('samenleving:MOLO_LEEFBAARHEID_BUURTEN_2026')]
    b = [(ll(f['geometry'], 4), {'k': f['properties'].get('Klasse_2026'), 'n': f['properties'].get('Buurt') or ''}) for f in wfs('samenleving:MOLO_NABIJHEID_VOORZIENINGEN_BUURTEN_2026')]
    knip = lambda items: [(g, p) for g, p in items if g and REGIO.contains(shape(g).representative_point())]
    return {'leefbaarheid': fc(knip(a)), 'nabijheid': fc(knip(b))}


def winkels():
    uit = []
    for f in wfs('economie:WINKELGEBIEDEN'):
        p = f['properties']
        c = pt(f['geometry'], True)
        if c:
            uit.append((ll(f['geometry'], 3, knip=False), {'n': p.get('naam') or '', 'pl': p.get('woonplaats') or '', 'h': p.get('hoofdtype') or '', 't': p.get('typering') or ''}))
    return fc(uit)


def bedrijven():
    """Extra gegevens per bedrijventerrein (zelfde volgorde als data/bedrijventerreinen.json), gekoppeld op ligging."""
    ons = json.load(open(P('data', 'bedrijventerreinen.json')))['features']
    lagen = {k: [(shape(f['geometry']), f['properties']) for f in wfs('economie:' + k)] for k in
             ['BEDRIJVENTERREINEN_LEEGSTAND', 'BEDRIJVENTERREINEN_WOZ', 'BEDRIJVENTERREINEN_ORGANISATIEGRAAD', 'BEDRIJVEN_TERREINEN_TOPSECTOREN', 'BEDRIJVENTERREINEN_KLIMAAT', 'BEDRIJVENTERREINEN_CIRCULAIRE_HUBS']}
    uit = []
    for f in ons:
        c = Point(*LL2RD.transform(*shape(f['geometry']).representative_point().coords[0]))
        zoek = lambda k: next((p for g, p in lagen[k] if g.contains(c)), None)
        x = {}
        p = zoek('BEDRIJVENTERREINEN_LEEGSTAND')
        if p:
            x['leeg'] = p.get('TVOM2_Leegstand_relatief'); x['leeg_peil'] = p.get('Peildatum')
        p = zoek('BEDRIJVENTERREINEN_WOZ')
        if p:
            x['woz'] = p.get('Gemiddelde_WOZ_waarde_van_total'); x['woz_j'] = p.get('Jaar')
        p = zoek('BEDRIJVENTERREINEN_ORGANISATIEGRAAD')
        if p:
            x['org'] = p.get('VORM_ORGANISATIEGRAAD')
        p = zoek('BEDRIJVEN_TERREINEN_TOPSECTOREN')
        if p:
            x['wp'] = p.get('totaal_WP'); x['type'] = p.get('TERREINTYPE')
            sect = {k: p.get(k) for k in ['Logistiek', 'Greenport', 'Chemie', 'Creatieve_ind', 'Water', 'Financien', 'ICT', 'Voeding', 'Life_and_Health', 'Intern_Recht', 'DEG'] if p.get(k)}
            if sect:
                k = max(sect, key=sect.get)
                x['top'] = k.replace('_', ' ').replace('Creatieve ind', 'Creatieve industrie').replace('Life and Health', 'Life sciences en gezondheid').replace('Intern Recht', 'Internationaal recht').replace('DEG', 'Digitale economie')
        p = zoek('BEDRIJVENTERREINEN_KLIMAAT')
        if p:
            x['groen'] = p.get('Perc_groen'); x['bomen'] = p.get('Perc_Bomen')
        p = zoek('BEDRIJVENTERREINEN_CIRCULAIRE_HUBS')
        if p:
            x['circ'] = p.get('totaal_score'); x['water'] = p.get('water_toegang'); x['spoor'] = p.get('spoor_toegang')
        uit.append({k: v for k, v in x.items() if v not in (None, '', ' ')})
    brzo = []
    for f in wfs('economie:BEDRIJVENTERREINEN_BRZO'):
        p, c = f['properties'], pt(f['geometry'], True)
        if c:
            brzo.append(c + [p.get('naam') or '', p.get('branchecluster') or '', p.get('url') or ''])
    print('  terreinen met extra gegevens:', sum(1 for x in uit if x), 'van', len(uit), '· BRZO:', len(brzo))
    return {'terreinen': uit, 'brzo': brzo}


# ---------------------------------------------------------------- OV (vervangt de OSM-buslijnen)
def ov():
    haltes = wfs('verkeer:OV_HALTES_NL_ACTUEEL')
    lijnen = wfs('verkeer:OV_LIJNEN_NL_ACTUEEL')
    nr = lambda s: re.findall(r'(?:Bus|Buurtbus)\s+([\w-]+):', s or '')
    stop_uit, in_regio, routes = [], set(), set()
    for f in haltes:
        p = f['properties']
        if 'bus' not in (p.get('Type_halte') or '').lower():
            continue
        c = pt(f['geometry'], True)
        if not c:
            continue
        ln = sorted(set(nr(p.get('Lijnen'))), key=lambda s: (len(s), s))
        if not ln:
            continue
        in_regio.update(ln)
        routes.update(r.strip() for r in re.split(r'[;,]\s*(?=(?:Bus|Buurtbus)\s)', p.get('Lijnen') or '') if r.strip())
        stop_uit.append({'type': 'Feature', 'properties': {'gm': gm_van(c), 'lijnen': ln, 'naam': (p.get('Naam') or '').split(',')[0]},
                         'geometry': {'type': 'Point', 'coordinates': c}})
    per = {}
    for f in lijnen:
        p = f['properties']
        # koppelen op de volledige routenaam: lijnnummers als 1, 2 en 3 bestaan ook in andere steden
        if p.get('Vervoermiddel') not in ('Bus', 'Buurtbus') or (p.get('Routenaam') or '').strip() not in routes:
            continue
        k = str(p['Lijnnummer'])
        x = per.setdefault(k, {'g': [], 'p': p})
        x['g'].append(shape(f['geometry']))
        if not x['p'].get('Frequentie_spits') and p.get('Frequentie_spits'):
            x['p'] = p
    feats = []
    for k, x in per.items():
        g = unary_union(x['g']).simplify(8)
        p = x['p']
        gms = sorted({s['properties']['gm'] for s in stop_uit if k in s['properties']['lijnen'] and s['properties']['gm']})
        route = f"{p.get('Van') or ''} – {p.get('Naar') or ''}".replace(', Station', '').strip(' –')
        feats.append({'type': 'Feature', 'properties': {'ref': k, 'op': p.get('Vervoerder') or '', 'brand': p.get('Brand') or '', 'route': route,
                                                       'gms': ', '.join(gms), 'spits': p.get('Frequentie_spits') or '', 'dal': p.get('Frequentie_dal') or '',
                                                       'soort': p.get('Lijnsoort') or ''},
                      'geometry': ll(g, 0, knip=False)})
    feats.sort(key=lambda f: (len(f['properties']['ref']), f['properties']['ref']))
    json.dump({'type': 'FeatureCollection', 'features': feats}, open(P('data', 'buslines.json'), 'w'), ensure_ascii=False, separators=(',', ':'))
    json.dump({'type': 'FeatureCollection', 'features': stop_uit}, open(P('data', 'busstops.json'), 'w'), ensure_ascii=False, separators=(',', ':'))
    stand = max((f['properties'].get('Laatste_dataupdate_pzh') or '')[:10] for f in lijnen)
    print(f'  buslijnen: {len(feats)}, haltes: {len(stop_uit)}, stand {stand}')
    return {'lijnen': len(feats), 'haltes': len(stop_uit), 'stand': stand}


def main():
    f = P('data', 'prov.json')
    uit = json.load(open(f)) if os.path.exists(f) else {}
    stappen = {'buurt': buurt, 'bodem': bodem, 'netplan': netplan, 'verkeer': verkeer, 'stations': stations, 'kwaliteit': kwaliteit,
               'woonbeleid': woonbeleid, 'molo': molo, 'winkels': winkels, 'bedrijven': bedrijven, 'ov': ov}
    for k in (DELEN or list(stappen)):
        print('==', k)
        uit[k] = stappen[k]()
    import datetime
    uit['opgehaald'] = datetime.date.today().isoformat()
    json.dump(uit, open(f, 'w'), ensure_ascii=False, separators=(',', ':'))
    print('geschreven:', f, os.path.getsize(f) // 1024, 'kB')


if __name__ == '__main__':
    main()
