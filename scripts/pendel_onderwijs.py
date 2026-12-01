"""Woon-werkverkeer en studerende inwoners per gemeente -> data/pendel.json (DATA.pendel).

Bronnen (CBS StatLine, open data):
- 83628NED (december 2014-2020) en 85481NED (december 2021 en later):
  banen van werknemers naar woon- en werkgemeente. 'uit' = banen van inwoners
  (waar werken ze), 'in' = banen in de gemeente (waar wonen de werknemers).
  Let op: tussen 2020 en 2021 wisselt de tabel. De totalen lopen door, de
  verdeling over gemeenten niet helemaal (kleine stromen zijn vanaf 2021
  vollediger). In de pagina tonen we daarom alleen de totalen als reeks en de
  verdeling voor het laatste jaar.
- 85701NED: leerlingen en studenten naar onderwijssoort en woongemeente
  (1 oktober). vo, mbo (excl. extranei), hbo en wo.

Eerste keer opgehaald op 1-12-2026 via de browser (deze sandbox kon CBS niet
bereiken); dit script doet dezelfde vragen en dezelfde bewerking.

Gebruik: python3 scripts/pendel_onderwijs.py [--opnieuw]
Ruwe antwoorden: bron-downloads/pendel-2026/cbs-pendel-onderwijs.json.gz
"""
import gzip, json, os, sys, time, urllib.parse, urllib.request
from concurrent.futures import ThreadPoolExecutor

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
RUW = os.path.join(ROOT, 'bron-downloads', 'pendel-2026', 'cbs-pendel-onderwijs.json.gz')
UIT = os.path.join(ROOT, 'data', 'pendel.json')
BASE = 'https://opendata.cbs.nl/ODataApi/odata/'
GM = ['GM0513', 'GM0627', 'GM1892', 'GM1901', 'GM1931']
EERSTE_JAAR, NIEUWE_TABEL = 2014, 2021
TOP = 12          # aantal herkomst-/bestemmingsgemeenten op de pagina
SOORT = {'T001345': 'vo', 'A041867': 'mbo', 'A025294': 'hbo', 'A025297': 'wo'}


def haal(url):
    for poging in range(4):
        try:
            with urllib.request.urlopen(url, timeout=60) as r:
                return json.load(r)['value']
        except Exception:
            time.sleep(2 * (poging + 1))
    raise RuntimeError('mislukt: ' + url)


def odata(tabel, pad, **par):
    return haal(BASE + tabel + '/' + pad + '?' + urllib.parse.urlencode({'$format': 'json', **par}, safe="$,'() "))


def ophalen():
    perioden = odata('85481NED', 'Perioden')
    laatste = max(int(p['Key'][:4]) for p in perioden)
    taken = []
    for y in range(EERSTE_JAAR, laatste + 1):
        tabel = '83628NED' if y < NIEUWE_TABEL else '85481NED'
        for g in GM:
            for r in ('uit', 'in'):
                taken.append((y, tabel, g, r))

    def een(t):
        y, tabel, g, r = t
        zelf, ander = ('WoonregioS', 'WerkregioS') if r == 'uit' else ('WerkregioS', 'WoonregioS')
        rijen = odata(tabel, 'TypedDataSet', **{'$select': f'{ander},BanenVanWerknemers_1',
                      '$filter': f"{zelf} eq '{g}' and Perioden eq '{y}MM12'"})
        return t, {x[ander].strip(): x['BanenVanWerknemers_1'] for x in rijen if x['BanenVanWerknemers_1'] is not None}

    with ThreadPoolExecutor(6) as ex:
        pendel = [[*t, v] for t, v in ex.map(een, taken)]
    namen = {x['Key'].strip(): x['Title'] for x in odata('85481NED', 'WerkregioS', **{'$select': 'Key,Title'})}
    regs = ' or '.join(f"Regiokenmerken eq '{k:<7}'" for k in GM + ['PV28', 'NL01'])
    soorten = ' or '.join(f"Onderwijssoort eq '{k}'" for k in SOORT)
    stud = odata('85701NED', 'TypedDataSet', **{'$select': 'Onderwijssoort,Regiokenmerken,Perioden,LeerlingenStudenten_1',
                 '$filter': f"Geslacht eq 'T001038' and ({soorten}) and ({regs})"})
    return {'opgehaald': time.strftime('%Y-%m-%d'), 'pendel': pendel, 'namen': namen, 'studenten': stud}


def schoon(naam):
    return naam.replace(' (gemeente)', '').replace(' (ZH.)', '')


def bewerk(R):
    r1 = lambda v: None if v is None else round(v, 1)
    jaren = sorted({p[0] for p in R['pendel']})
    P = {(y, g, r): v for y, _t, g, r, v in R['pendel']}
    out = {'opgehaald': R['opgehaald'], 'eenheid': 'banen van werknemers x 1000, december', 'jaren': jaren,
           'gemeenten': {}, 'regio': {'uit': {'totaal': [], 'binnen': []}, 'in': {'totaal': [], 'binnen': []}}}
    for g in GM:
        o = {r: {'totaal': [], 'eigen': [], 'regio': []} for r in ('uit', 'in')}
        for y in jaren:
            for r in ('uit', 'in'):
                x = P[(y, g, r)]
                leeg = not x.get('NL00')   # Krimpenerwaard bestaat pas sinds 2015
                o[r]['totaal'].append(None if leeg else r1(x['NL00']))
                o[r]['eigen'].append(None if leeg else r1(x.get(g, 0)))
                o[r]['regio'].append(None if leeg else r1(sum(x.get(h, 0) for h in GM if h != g)))
        for r in ('uit', 'in'):
            x = P[(jaren[-1], g, r)]
            top = sorted(((k, v) for k, v in x.items() if k.startswith('GM') and k not in (g, 'GM0000') and v > 0), key=lambda kv: -kv[1])[:TOP]
            o['top_' + r] = [[k, schoon(R['namen'].get(k, k)), v] for k, v in top]
        out['gemeenten'][g] = o
    for i, y in enumerate(jaren):
        for r in ('uit', 'in'):
            reeks = [out['gemeenten'][g][r]['totaal'][i] for g in GM]
            if None in reeks:
                out['regio'][r]['totaal'].append(None); out['regio'][r]['binnen'].append(None); continue
            out['regio'][r]['totaal'].append(r1(sum(reeks)))
            out['regio'][r]['binnen'].append(r1(sum(P[(y, g, 'uit')].get(h, 0) for g in GM for h in GM)))
    eerste = min(int(x['Perioden'][:4]) for x in R['studenten'])
    laatste = max(int(x['Perioden'][:4]) for x in R['studenten'])
    S = {'jaren': [f'{y}/{str(y + 1)[2:]}' for y in range(eerste, laatste + 1)]}
    for x in R['studenten']:
        reg = x['Regiokenmerken'].strip()
        S.setdefault(reg, {}).setdefault(SOORT[x['Onderwijssoort']], [None] * (laatste - eerste + 1))[int(x['Perioden'][:4]) - eerste] = x['LeerlingenStudenten_1']
    out['studenten'] = S
    return out


def main():
    if '--opnieuw' in sys.argv or not os.path.exists(RUW):
        R = ophalen()
        os.makedirs(os.path.dirname(RUW), exist_ok=True)
        with gzip.open(RUW, 'wt', encoding='utf-8') as f:
            json.dump(R, f, ensure_ascii=False)
    else:
        with gzip.open(RUW, 'rt', encoding='utf-8') as f:
            R = json.load(f)
    out = bewerk(R)
    with open(UIT, 'w', encoding='utf-8') as f:
        json.dump(out, f, ensure_ascii=False, separators=(',', ':'))
    g = out['gemeenten']['GM0513']
    print(f"data/pendel.json: pendel {out['jaren'][0]}–{out['jaren'][-1]}, studenten {out['studenten']['jaren'][0]}–{out['studenten']['jaren'][-1]}; Gouda werkt in eigen gemeente: {g['uit']['eigen'][-1]} van {g['uit']['totaal'][-1]} duizend banen")


if __name__ == '__main__':
    main()
