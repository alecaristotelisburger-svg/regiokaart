#!/usr/bin/env python3
"""Legenda's van de live kaartlagen (WMS) als gewone kleuren en labels (30-11-2026).

Vervangt de legenda-afbeeldingen (die korrelig waren en niet in de huisstijl). GeoServer-diensten
(Klimaateffectatlas, RIVM, Provincie Zuid-Holland) leveren hun legenda als JSON; die worden hier vertaald.
PDOK (bestemmingsplannen, AHN) kent geen JSON-legenda: die kleuren zijn eenmalig uit de PNG-legenda's
afgelezen en staan hieronder vast in het script.

Gebruik:  .venv/bin/python scripts/legendas.py [--opnieuw]
Uitvoer:  data/legendas.json (DATA.legendas, per laagnaam). Ruw: bron-downloads/legendas/wms-legendas.json
Haalt ook de oude 'legenda'-afbeeldingen weg uit data/klimaat.json, bodem.json, nieuw.json en meer.json.
"""
import json, os, re, subprocess, sys, urllib.parse

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
P = lambda *a: os.path.join(ROOT, *a)
RAW = P('bron-downloads', 'legendas', 'wms-legendas.json')
os.makedirs(os.path.dirname(RAW), exist_ok=True)
ZH = 'https://geodata.zuid-holland.nl/geoserver'


def lagen():
    """(url, laagnaam zoals in de WMS, sleutel in de pagina)"""
    kl = json.load(open(P('data', 'klimaat.json')))
    uit = [(kl['wms'], l['laag'], l['laag']) for l in kl['lagen']]
    for l in json.load(open(P('data', 'bodem.json')))['lagen']:
        ws, n = l['laag'].split(':')
        uit.append((f'{ZH}/{ws}/wms', n, l['laag']))
    for f in ('nieuw.json', 'meer.json'):
        for g in json.load(open(P('data', f))).get('wms', []):
            uit += [(g['url'], k['laag'], k['laag']) for k in g['kaarten']]
    return uit


def haal(url, laag):
    q = {'service': 'WMS', 'version': '1.3.0', 'request': 'GetLegendGraphic', 'format': 'application/json', 'layer': laag}
    t = subprocess.run(['curl', '-s', '-m', '60', url + '?' + urllib.parse.urlencode(q)], capture_output=True).stdout.decode('utf-8', 'replace')
    try:
        return json.loads(t)
    except Exception:
        return None


def schoon(l):
    l = re.sub(r'\s+', ' ', (l or '').replace('\n', ' ')).strip()
    l = l.replace('mm/yr', 'mm/jaar').replace('microgram', 'µg').replace(' - ', ' – ').replace('jaarlijkse opbrengstderving', 'opbrengstverlies per jaar').replace('( ', '(').replace('>=', '≥')
    m = re.match(r'^(Gematigde|Sterke|Extreme) Hittestress( \(niveau \d\))?: (.*)$', l)
    if m:   # 'Sterke Hittestress: 35°C – 37°C' -> '35 – 37 °C · sterk'
        woord = {'Gematigde': 'gematigd', 'Sterke': 'sterk', 'Extreme': 'extreem'}[m.group(1)]
        l = m.group(3).replace('°C', '').replace('  ', ' ').strip() + ' °C · ' + woord + (m.group(2) or '')
    return l


def vertaal(d):
    """GeoServer-JSON -> lijst [kleur, label, soort] (soort: '' vlak, 'leeg' doorzichtig, 'lijn')"""
    items, kop = [], []
    for lg in d.get('Legend', []):
        for r in lg.get('rules', []):
            for s in r.get('symbolizers', []):
                for typ, v in s.items():
                    if typ == 'Raster':
                        for e in v.get('colormap', {}).get('entries', []):
                            lab, op = schoon(e.get('label')), float(e.get('opacity') or 1)
                            if op < 0.05:
                                if re.match(r'^[<>≤≥\d]|^Verwaarloosbaar', lab):
                                    items.append(['#ffffff', lab, 'leeg'])
                                elif lab not in ('-', ''):
                                    kop.append(lab)
                            else:
                                items.append([e['color'].lower(), lab, ''])
                    else:
                        lab = schoon(r.get('title') or r.get('name'))
                        if typ == 'Line':
                            items.append([(v.get('stroke') or '#666').lower(), lab, 'lijn'])
                        else:
                            c = v.get('fill') or (v.get('graphics') or [{}])[0].get('fill') or v.get('stroke') or '#999'
                            items.append([c.lower(), lab, 'leeg' if c.lower() == '#ffffff' else ''])
    gezien, uit = set(), []
    for it in items:   # dubbele regels (zelfde label en kleur) samenvoegen
        k = (it[0], it[1])
        if k not in gezien:
            gezien.add(k); uit.append(it)
    return uit, kop


# PDOK ruimtelijke plannen: afgelezen uit legend/enkelbestemming.png en dubbelbestemming.png (30-11-2026)
PLU_ENKEL = [('#ebf0d2', 'agrarisch'), ('#d2e1a5', 'agrarisch met waarden'), ('#b45fd2', 'bedrijf'), ('#c8a0d7', 'bedrijventerrein'), ('#64aa2d', 'bos'),
             ('#ffc8be', 'centrum'), ('#ff3c82', 'cultuur en ontspanning'), ('#ffa096', 'detailhandel'), ('#f091be', 'dienstverlening'), ('#ffbe87', 'gemengd'),
             ('#28c846', 'groen'), ('#ff6923', 'horeca'), ('#cdcdcd', 'infrastructuur'), ('#ebc3d7', 'kantoor'), ('#dc9b78', 'maatschappelijk'),
             ('#82a591', 'natuur'), ('#b9d746', 'recreatie'), ('#82c846', 'sport'), ('#c8d76e', 'tuin'), ('#cdcdcd', 'verkeer'),
             ('#ff3c82', 'ontspanning en vermaak'), ('#afcde1', 'water'), ('#ffff00', 'wonen'), ('#ffffb4', 'woongebied'), ('#ebe1eb', 'overig')]
PLU_DUBBEL = [('#7e7e7e', 'leiding', 'streep'), ('#7e7e7e', 'waterstaat', 'golf'), ('#7e7e7e', 'waarde', 'stip')]
# AHN maaiveldhoogte (dtm_05m): afgelezen uit de PDOK-legenda; alleen -8 tot 20 m (de regio ligt tussen ca. -7 en +5 m)
AHN_KLEUR = ['#082d7b', '#08397b', '#084684', '#105284', '#105e84', '#106a8c', '#18768c', '#18838c', '#189294', '#219693', '#209e8b', '#18a283', '#18aa79', '#17b26a',
             '#10ba61', '#0fbe50', '#08c740', '#08cf31', '#07d02b', '#01db00', '#12df00', '#2be300', '#45e700', '#65eb00', '#7def00', '#97f300', '#b7f700', '#d1f700',
             '#f0fe00', '#fffa00', '#fff100']
AHN_GRENS = [-8, -7, -6, -5, -4, -3, -2.5, -2, -1.5, -1, -0.5, 0, 0.5, 1, 1.5, 2, 2.5, 3, 3.5, 4, 4.5, 5, 6, 7, 8, 9, 10, 12, 14, 16, 18, 20]


def main():
    ruw = json.load(open(RAW)) if os.path.exists(RAW) and '--opnieuw' not in sys.argv else {}
    uit = {}
    for url, laag, sleutel in lagen():
        if 'ruimtelijke-plannen' in url:
            continue
        if laag not in ruw:
            d = haal(url, laag)
            if not d:
                print('  geen JSON-legenda voor', laag); continue
            ruw[laag] = d
        items, kop = vertaal(ruw[laag])
        x = {'k': items}
        kop = ' '.join(kop)
        if 'µg' in kop:   # alleen een kopje als het de eenheid geeft
            x['kop'] = 'Concentratie in µg/m³ (jaargemiddelde)'
        elif 'Boomhoogte' in kop:
            x['kop'] = 'Hoogte in meter'
        if False:
            x['kop'] = ' '.join(kop).replace('(', '').replace(')', '').replace('conc.', 'concentratie in').replace('m3', 'm³').replace(' Lg', '').replace(' lden', '')
        if 'BODEMBEWEGING' in laag:   # doorlopende schaal (42 klassen): als kleurverloop met een paar waarden
            vals = [re.sub(r'[^\d.,\-<>]', '', it[1]) for it in items]
            x['schaal'] = {'ticks': [[0, '−10'], [11, '−5'], [21, '0'], [31, '+5'], [len(items) - 1, '+10']], 'links': 'daling', 'rechts': 'stijging', 'eenheid': 'mm per jaar'}
        uit[sleutel] = x
        print(f'  {sleutel}: {len(items)} klassen' + (' (schaal)' if 'schaal' in x else ''))
    uit['enkelbestemming'] = {'k': [[c, l, ''] for c, l in PLU_ENKEL]}
    uit['dubbelbestemming'] = {'k': [[c, l, s] for c, l, s in PLU_DUBBEL]}
    uit['ahn'] = {'k': [[c, f'{AHN_GRENS[i]} tot {AHN_GRENS[i + 1]} m', ''] for i, c in enumerate(AHN_KLEUR)],
                  'schaal': {'ticks': [[0, '−8'], [4, '−4'], [11, '0'], [19, '4'], [26, '10'], [30, '20']], 'links': 'laag', 'rechts': 'hoog', 'eenheid': 'meter ten opzichte van NAP'}}
    json.dump(ruw, open(RAW, 'w'), ensure_ascii=False)
    json.dump(uit, open(P('data', 'legendas.json'), 'w'), ensure_ascii=False, separators=(',', ':'))
    print('geschreven: data/legendas.json', len(uit), 'legenda\'s')
    # oude afbeeldingen weghalen
    for f in ('klimaat.json', 'bodem.json', 'nieuw.json', 'meer.json'):
        p = P('data', f); d = json.load(open(p)); n = 0
        def weg(o):
            nonlocal n
            if isinstance(o, dict):
                if 'legenda' in o and isinstance(o['legenda'], (str, type(None))):
                    o.pop('legenda'); n += 1
                for v in o.values(): weg(v)
            elif isinstance(o, list):
                for v in o: weg(v)
        weg(d)
        json.dump(d, open(p, 'w'), ensure_ascii=False, separators=(',', ':'))
        print(f'  {f}: {n} afbeeldingen weggehaald')


if __name__ == '__main__':
    main()
