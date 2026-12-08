"""Voorzieningen en bereikbaarheid per kern -> data/kernen.json (DATA.kernen).

Aanleiding: strategische agenda 2026-2030, speerpunt 'Wonen, werken en voorzieningen in een
betere balans': "Een regionaal overzicht ontbreekt nog. Dat willen we snel in kaart brengen."

Kernen = de 36 CBS-wijken van de vijf gemeenten. In Bodegraven-Reeuwijk, Krimpenerwaard en Zuidplas
valt een wijk (vrijwel) samen met een kern; Gouda en Waddinxveen zijn per stadsdeel (CBS-wijk).

Bronnen (ruw in bron-downloads/voorzieningen-2026/, opgehaald via de browser van de gebruiker
omdat deze werkomgeving CBS niet bereikt):
- CBS 86270NED Nabijheid voorzieningen 2025, rijen GM en WK: gemiddelde afstand over de weg en
  gemiddeld aantal voorzieningen binnen x km, per inwoner (CBS rekent vanaf elk adres).
- CBS 80305ned Nabijheid, regionale cijfers 2006-2025: Nederland, Zuid-Holland en de gemeenten.
Uit de kaart zelf (data/): inwoners, leeftijd en nieuwbouw (buurten.json, KWB 2025), inwoners 2020
(bron-downloads/cbs-kwb-2020-regio.json.gz), reistijden (reistijd.json, ovreis.json), banen
binnen 30 minuten (prov.json) en de buurtgrenzen.

Regiowaarde = gemiddelde van de vijf gemeenten gewogen naar inwoners (de CBS-cijfers zijn
gemiddelden per inwoner, dus dat is hetzelfde als het CBS zou rekenen).
Gebruik: python3 scripts/voorzieningen_kernen.py
"""
import json, gzip, os, collections
from shapely.geometry import shape, mapping
from shapely.ops import unary_union

D = os.path.join(os.path.dirname(__file__), '..')
P = lambda *a: os.path.join(D, *a)
RUW = P('bron-downloads', 'voorzieningen-2026')

GMS = {'GM1901': 'Bodegraven-Reeuwijk', 'GM0513': 'Gouda', 'GM1931': 'Krimpenerwaard', 'GM0627': 'Waddinxveen', 'GM1892': 'Zuidplas'}
STAD = {'GM0513', 'GM0627'}   # daar is een CBS-wijk een stadsdeel, geen dorp

# Waddinxveen heeft alleen genummerde wijken: naam naar de grootste buurten erin
NAAM = {'WK062701': ('Groenswaard e.o.', 'Waddinxveen, CBS-wijk 01'),
        'WK062702': ('Triangel en West', 'Waddinxveen, CBS-wijk 02'),
        'WK062703': ('Oranjewijk en Noordkade', 'Waddinxveen, CBS-wijk 03'),
        'WK062704': ('Centrum, Oostpolder en Zuid', 'Waddinxveen, CBS-wijk 04')}

# voorzieningen: sleutel, naam, kolom afstand (86270NED), kolom aantal binnen x km, x, groep, sleutel in 80305ned
VZ = [
  ('huisarts',   'Huisartsenpraktijk',        'AfstandTotHuisartsenpraktijk_5', 'Binnen3Km_7', 3, 'dagelijks', 'hp'),
  ('supermarkt', 'Grote supermarkt',          'AfstandTotGroteSupermarkt_24', 'Binnen1Km_25', 1, 'dagelijks', 'sup'),
  ('basisschool','Basisschool',               'AfstandTotSchool_60', 'Binnen1Km_61', 1, 'dagelijks', 'bs'),
  ('apotheek',   'Apotheek',                  'AfstandTotApotheek_10', None, None, 'dagelijks', 'apo'),
  ('kdv',        'Kinderdagverblijf',         'AfstandTotKinderdagverblijf_52', 'Binnen1Km_53', 1, 'dagelijks', 'kdv'),
  ('bso',        'Buitenschoolse opvang',     'AfstandTotBuitenschoolseOpvang_56', None, None, 'dagelijks', None),
  ('vo',         'Middelbare school',         'AfstandTotSchool_64', 'Binnen5Km_66', 5, 'regionaal', 'vo'),
  ('havovwo',    'Havo/vwo',                  'AfstandTotSchool_72', None, None, 'regionaal', None),
  ('ziekenhuis', 'Ziekenhuis of polikliniek', 'AfstandTotZiekenhuis_11', 'Binnen10Km_13', 10, 'regionaal', 'zh'),
  ('hapost',     'Huisartsenpost',            'AfstandTotHuisartsenpost_9', None, None, 'regionaal', 'post'),
  ('bieb',       'Bibliotheek',               'AfstandTotBibliotheek_92', None, None, 'regionaal', 'bieb'),
  ('zwembad',    'Binnenzwembad',             'AfstandTotBinnenzwembad_93', None, None, 'regionaal', 'zwem'),
  ('podium',     'Theater of podium',         'AfstandTotPodiumkunstenTotaal_99', 'Binnen10Km_101', 10, 'regionaal', 'podium'),
  ('bioscoop',   'Bioscoop',                  'AfstandTotBioscoop_104', 'Binnen10Km_106', 10, 'regionaal', 'bios'),
  ('museum',     'Museum',                    'AfstandTotMuseum_95', None, None, 'regionaal', 'museum'),
  ('station',    'Treinstation',              'AfstandTotTreinstationsTotaal_90', None, None, 'regionaal', 'trein'),
  ('overstap',   'Intercitystation',          'AfstandTotBelangrijkOverstapstation_91', None, None, 'regionaal', 'overstap'),
  ('brandweer',  'Brandweerkazerne',          'AfstandTotBrandweerkazerne_114', None, None, 'regionaal', 'brand'),
]
# OSM-locaties worden hier bewust niet geteld: OpenStreetMap mist te veel (geen huisarts in de Goudse binnenstad).
REIS = [('rt_station', 'Fietsen naar het treinstation', 'min', 'reistijd'), ('rt_vo', 'Fietsen naar een middelbare school', 'min', 'reistijd'),
        ('rt_ziekenhuis', 'Auto naar het ziekenhuis', 'min', 'reistijd'), ('rt_ov_gouda', 'OV naar station Gouda', 'min', 'ovreis:gouda'),
        ('rt_ov_rdam', 'OV naar Rotterdam Centraal', 'min', 'ovreis:rotterdam'), ('rt_ov_utr', 'OV naar Utrecht Centraal', 'min', 'ovreis:utrecht'),
        ('bereik_ov', 'Banen binnen 30 min met het OV', 'banen', 'prov'), ('bereik_fiets', 'Banen binnen 30 min met de fiets', 'banen', 'prov'),
        ('bereik_auto', 'Banen binnen 30 min met de auto', 'banen', 'prov')]


def r1(x, n=1):
    return None if x is None else round(x, n)


def main():
    nab = json.load(open(os.path.join(RUW, 'cbs-86270NED-wijken.json')))
    rij = {r[0]: dict(zip(nab['k'], r[2:])) | {'_naam': r[1]} for r in nab['r']}
    reg = json.load(open(os.path.join(RUW, 'cbs-80305ned-gemeenten.json')))['comp']
    buurten = json.load(open(P('data', 'buurten.json')))['features']
    rt = json.load(open(P('data', 'reistijd.json')))['buurt']
    ov = json.load(open(P('data', 'ovreis.json')))['buurt']
    pv = json.load(open(P('data', 'prov.json')))['buurt']
    oud = json.load(gzip.open(P('bron-downloads', 'cbs-kwb-2020-regio.json.gz')))['rijen']

    # buurten per wijk
    per = collections.defaultdict(list)
    for f in buurten:
        per['WK' + f['properties']['buurtcode'][2:8]].append(f)
    inw2020 = collections.defaultdict(int)
    for x in oud:
        c = x['WijkenEnBuurten'].strip()
        if c.startswith('BU'):
            inw2020['WK' + c[2:8]] += x['inw'] or 0

    def gewogen(feats, val):
        s = w = 0
        for f in feats:
            v, i = val(f), f['properties'].get('aantal_inwoners') or 0
            if v is not None and i:
                s += v * i; w += i
        return s / w if w else None

    def reiswaarde(feats, k, bron):
        def v(f):
            c = f['properties']['buurtcode']
            if bron == 'reistijd': return (rt.get(c) or {}).get(k)
            if bron == 'prov': return (pv.get(c) or {}).get(k)
            return (ov.get(c) or {}).get(bron.split(':')[1])
        return gewogen(feats, v)

    kernen = []
    for code, r in rij.items():
        if not code.startswith('WK'):
            continue
        gm = 'GM' + code[2:6]
        feats = per.get(code, [])
        if not feats:
            raise SystemExit(f'geen buurten voor {code}')
        naam, sub = NAAM.get(code, (None, None))
        if not naam:
            naam = r['_naam']
            for pre in ('Wijk 00 ', 'Wijk 01 ', 'Wijk 02 ', 'Wijk 03 ', 'Wijk 04 ', 'Wijk 05 ', 'Wijk 06 ', 'Wijk 07 ', 'Wijk 08 ', 'Wijk 10 ', 'Wijk 11 ', 'Wijk 12 '):
                naam = naam.replace(pre, '')
            for suf in (' wijk 01', ' wijk 02', ' wijk 03', ' wijk 04'):
                naam = naam.replace(suf, '')
            sub = (GMS[gm] + ', stadsdeel') if gm in STAD else GMS[gm]
        inw = sum(f['properties'].get('aantal_inwoners') or 0 for f in feats)
        won = sum(f['properties'].get('woningvoorraad') or 0 for f in feats)
        nb = sum(f['properties'].get('aantal_nieuwbouw_woningen') or 0 for f in feats)
        # groei 2020-2025 alleen als de wijkindeling gelijk bleef (Bodegraven-Reeuwijk is in 2021-2022 opnieuw ingedeeld)
        groei = None
        if gm != 'GM1901' and inw2020.get(code):
            groei = r1((inw / inw2020[code] - 1) * 100)
        geo = unary_union([shape(f['geometry']).buffer(0) for f in feats]).buffer(0)
        geo_s = geo.simplify(0.0004, preserve_topology=True)
        lp = geo.representative_point()
        v = {}
        for key, _, ca, cb, _, _, _ in VZ:
            v[key] = [r1(r.get(ca)), r1(r.get(cb)) if cb else None]
        reis = {k: r1(reiswaarde(feats, k, b), 0 if u == 'banen' else 1) for k, _, u, b in REIS}
        kernen.append({
            'code': code, 'naam': naam, 'sub': sub, 'gm': gm, 'stad': gm in STAD,
            'inw': inw, 'inw2020': inw2020.get(code) if groei is not None else None, 'groei': groei,
            'p65': r1(gewogen(feats, lambda f: f['properties'].get('percentage_personen_65_jaar_en_ouder'))),
            'p014': r1(gewogen(feats, lambda f: f['properties'].get('percentage_personen_0_tot_15_jaar'))),
            'nb': nb, 'nb1000': r1(nb / won * 1000) if won else None, 'won': won,
            'buurten': [f['properties']['buurtcode'] for f in feats],
            'v': v, 'reis': reis,
            'lp': [round(lp.x, 5), round(lp.y, 5)], 'geo': mapping(geo_s),
        })

    # gemeenten, regio, Zuid-Holland, Nederland
    inwGm = {g: sum(f['properties'].get('aantal_inwoners') or 0 for f in buurten if f['properties']['gemeentecode'] == g) for g in GMS}
    gebied = {}
    for g in GMS:
        gebied[g] = {key: [r1(rij[g].get(ca)), r1(rij[g].get(cb)) if cb else None] for key, _, ca, cb, _, _, _ in VZ}
    regio = {}
    for key, _, ca, cb, _, _, _ in VZ:
        out = []
        for c in (ca, cb):
            if not c:
                out.append(None); continue
            vals = [(rij[g].get(c), inwGm[g]) for g in GMS if rij[g].get(c) is not None]
            out.append(r1(sum(a * b for a, b in vals) / sum(b for _, b in vals)) if vals else None)
        regio[key] = out
    laatste = lambda reeks: reeks[-1] if reeks else None
    ref = {}
    for code in ('NL01', 'PV28'):
        ref[code] = {key: [laatste(reg[code].get(rk)) if rk else None, None] for key, *_, rk in VZ}
    # aantal-binnen voor NL/ZH alleen waar 80305ned het heeft
    for code in ('NL01', 'PV28'):
        ref[code]['huisarts'][1] = laatste(reg[code]['hp3'])
        ref[code]['supermarkt'][1] = laatste(reg[code]['sup1'])
    reeks = {g: {key: reg[g][rk] for key, *_, rk in VZ if rk} for g in list(GMS) + ['NL01', 'PV28']}
    reisRegio = {k: r1(reiswaarde(buurten, k, b), 0 if u == 'banen' else 1) for k, _, u, b in REIS}
    reisGm = {g: {k: r1(reiswaarde([f for f in buurten if f['properties']['gemeentecode'] == g], k, b), 0 if u == 'banen' else 1) for k, _, u, b in REIS} for g in GMS}

    # regio: groei 2020-2025 uit de gemeenterijen (dekt ook Bodegraven-Reeuwijk), leeftijd en nieuwbouw uit de buurten
    gm2020 = {x['WijkenEnBuurten'].strip(): x['inw'] for x in oud if x['WijkenEnBuurten'].startswith('GM')}
    won = sum(f['properties'].get('woningvoorraad') or 0 for f in buurten)
    regioDem = {
        'inw': sum(inwGm.values()), 'groei': r1((sum(inwGm.values()) / sum(gm2020[g] for g in GMS) - 1) * 100),
        'p65': r1(gewogen(buurten, lambda f: f['properties'].get('percentage_personen_65_jaar_en_ouder'))),
        'p014': r1(gewogen(buurten, lambda f: f['properties'].get('percentage_personen_0_tot_15_jaar'))),
        'nb1000': r1(sum(f['properties'].get('aantal_nieuwbouw_woningen') or 0 for f in buurten) / won * 1000),
    }
    gmDem = {g: {'groei': r1((inwGm[g] / gm2020[g] - 1) * 100)} for g in GMS}

    uit = {
        'jaar': 2025, 'opgehaald': '2026-12-08',
        'bron': 'CBS Nabijheid voorzieningen 2025 (86270NED) en 2006-2025 (80305ned)',
        'vz': [{'k': k, 'naam': n, 'binnen': x, 'groep': g} for k, n, _, _, x, g, _ in VZ],
        'reisDefs': [{'k': k, 'naam': n, 'eenheid': u} for k, n, u, _ in REIS],
        'kernen': sorted(kernen, key=lambda k: (GMS[k['gm']], k['naam'])),
        'gemeenten': gebied, 'regio': regio, 'nl': ref['NL01'], 'zh': ref['PV28'],
        'reeks': reeks, 'reeksStart': 2006,
        'reis': {'regio': reisRegio, **reisGm},
        'inwGm': inwGm, 'regioDem': regioDem, 'gmDem': gmDem,
    }
    with open(P('data', 'kernen.json'), 'w') as f:
        json.dump(uit, f, ensure_ascii=False, separators=(',', ':'))
    print(f"{len(kernen)} kernen, {sum(k['inw'] for k in kernen)} inwoners, {os.path.getsize(P('data','kernen.json'))//1024} kB")
    for k in uit['kernen']:
        print(f"  {k['code']} {k['naam']:<30} {k['inw']:>6} groei {k['groei']}  huisarts {k['v']['huisarts']}  reis {k['reis']['rt_ov_gouda']}")


if __name__ == '__main__':
    main()
