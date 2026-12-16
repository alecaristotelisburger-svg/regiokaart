"""CBS Regionale Monitor Brede Welvaart (editie december 2026) -> data/cbsmbw.json (DATA.cbsmbw).

Naast de eigen thermometer (RaboResearch-dimensies, scripts/brede_welvaart.py) de officiele monitor van
het CBS (in opdracht van BZK): dimensies 'Hier en nu' en 'Later', thema's en indicatoren per gemeente.

Per indicator en gebied (vijf gemeenten, Zuid-Holland PV28, Nederland NL01):
- waarde in het laatste jaar met marge (onder/boven, alleen bij modelschattingen),
- het oordeel van het CBS zelf over de trend 2018-2025 en de laatste jaarlijkse verandering
  (groen = stijging brede welvaart, rood = daling, grijs = geen significante verandering,
  'raster_' = trend uit kleine domeinschatting, wit = onvoldoende data),
- de positie op de ranglijst van alle gemeenten zoals het CBS die zelf publiceert (thema_data.json:
  rank, aantal, rank_kleur_class; groen = bovenste kwart, rood = onderste kwart). Zuid-Holland: positie
  onder de twaalf provincies. (Zelf narekenen gaf bij een derde van de cellen een iets andere plaats,
  door afronding en doordat het CBS bij enquete-indicatoren alleen gemeenten met genoeg waarnemingen rangschikt.)
- reeks per jaar (puntschatting) voor een lijntje.
De richting (hoger = gunstiger of lager = gunstiger) volgt uit de kleuren van het CBS zelf: bij alle
indicatoren met een gekleurde verandering is die volledig consistent; vijf zonder kleur zijn vast gezet.

Ruw (opgehaald via de browser van de gebruiker op cbs.nl/-/media/cbs/infographics/Regionale-MBW/data/):
- bron-downloads/cbs-mbw-2026/cbs-regionale-mbw-2026.json.gz (indicator_data.csv, indicator_meta.json,
  lijsten, teksten)
- bron-downloads/cbs-mbw-2026/cbs-regionale-mbw-wiel-2026.json.gz (wiel_data.json, wiel_sunburst.json)
- bron-downloads/cbs-mbw-2026/cbs-regionale-mbw-thema-2026.json.gz (thema_data.json met de posities, thema_meta.json met omschrijvingen)
Gebruik: python3 scripts/cbs_mbw.py
"""
import json, gzip, os, re, collections

D = os.path.join(os.path.dirname(__file__), '..')
P = lambda *a: os.path.join(D, *a)
RUW = P('bron-downloads', 'cbs-mbw-2026')
GMS = ['GM1901', 'GM0513', 'GM1931', 'GM0627', 'GM1892']
GEBIEDEN = GMS + ['PV28', 'NL01']
RICHTING_VAST = {'01_GZ_20': 1, 'R_HN_AV_02': -1, '01_KL_H_01': 1, '01_KL_PK_07': 1, '10.31_NW': 1}
URL = 'https://www.cbs.nl/nl-nl/visualisaties/regionale-monitor-brede-welvaart'


def num(s):
  if s is None: return None
  s = str(s).replace('%pt', '').replace('%', '').replace(',', '.').replace('+', '').strip()
  try: return float(s)
  except ValueError: return None


def kaal(s):
  return re.sub(r'\s+', ' ', re.sub(r'<[^>]+>', '', s or '')).replace('PM2,5', 'PM2,5').strip()


def tekst(t, kop):
  t = re.sub(r'<br\s*/?>', '\n', t or ''); t = re.sub(r'<[^>]+>', '', t)
  m = re.search(kop + r'[^:]*:\s*([^\n]+)', t)
  return m.group(1).strip() if m else None


def main():
  ruw = json.load(gzip.open(os.path.join(RUW, 'cbs-regionale-mbw-2026.json.gz')))
  wiel = json.load(gzip.open(os.path.join(RUW, 'cbs-regionale-mbw-wiel-2026.json.gz')))['wiel_data']
  thema = json.load(gzip.open(os.path.join(RUW, 'cbs-regionale-mbw-thema-2026.json.gz')))
  rangen = {(r['indicator'], r['statcode']): r for r in thema['thema_data']}
  omschr = {m['indicator']: m.get('omschrijving') for m in thema['thema_meta']}
  meta = ruw['meta']

  # richting uit de kleuren van het CBS
  tel = collections.defaultdict(collections.Counter)
  for r in wiel:
    v = num(r.get('mut_string')); k = r.get('mut_kleur_class')
    if v and k in ('groen', 'rood'):
      tel[r['indicator']][(1 if v > 0 else -1) * (1 if k == 'groen' else -1)] += 1
  richting = {}
  for ind in {m['indicator'] for m in meta}:
    c = tel.get(ind)
    if c:
      assert len(c) == 1, (ind, c)   # het CBS kleurt consistent
      richting[ind] = next(iter(c))
    else:
      richting[ind] = RICHTING_VAST[ind]

  # reeksen uit indicator_data.csv
  reeks = collections.defaultdict(dict)
  regels = ruw['csv'].splitlines()
  kop = regels[0].split(';')
  for regel in regels[1:]:
    if not regel: continue
    x = dict(zip(kop, regel.split(';')))
    if x['statcode'] in GEBIEDEN:
      w = num(x['waarde'])
      if w is not None: reeks[(x['indicator'], x['statcode'])][int(x['jaar'])] = w

  # wiel: oordeel per gebied; posities uit alle gemeenten / provincies
  per = collections.defaultdict(dict)
  for r in wiel:
    per[r['indicator']][r['statcode']] = r

  KW = {'groen': 'boven', 'rood': 'onder', 'grijs': 'midden'}
  def positie(ind, code):
    r = rangen.get((ind, code))
    if not r or r.get('rank') is None or not r.get('rank_kleur_class'): return None
    return {'rang': r['rank'], 'n': r['aantal'], 'kw': KW[r['rank_kleur_class']]}

  ind_uit = []
  gezien = set()
  for m in meta:
    ind = m['indicator']
    item = {'id': ind, 'dim': m['dimensie'], 'thema': m['thema'], 'label': m['label'], 'eenheid': kaal(m['eenheid']),
            'kort': kaal(m.get('dashboard_eenheid') or '').strip(), 'afr': int(m.get('afronding') or 0),
            'richting': richting[ind], 'omschrijving': kaal(omschr.get(ind)), 'voorlopig': '*' in (m.get('Regio_tekst_noot_dashboard') or ''),
            'dubbel': ind in gezien}
    gezien.add(ind)
    g = {}
    for code in GEBIEDEN:
      r = per[ind].get(code)
      if not r: g[code] = None; continue
      jaren = reeks.get((ind, code), {})
      g[code] = {
        'w': r.get('value'), 'jaar': r.get('laatste_jaar'), 'o': r.get('onder'), 'b': r.get('boven'),
        'trend': r.get('trend_kleur_class'), 'mut': r.get('mut_kleur_class'), 'mutTekst': r.get('mut_string') or '',
        'trendTekst': tekst(r.get('tooltip'), 'Trend'), 'mutOordeel': tekst(r.get('tooltip'), 'Ontwikkeling'),
        'pos': positie(ind, code) if code != 'NL01' else None,
        'reeks': [[j, jaren[j]] for j in sorted(jaren)],
      }
    item['g'] = g
    ind_uit.append(item)

  n_gm = len({c for r in wiel for c in [r['statcode']] if c.startswith('GM')})
  samenv = ''
  for t in (ruw.get('teksten') or {}).get('samenvatting_1', [])[:1]:
    samenv = kaal(t)[:600]
  uit = {'editie': 'december 2026', 'gepubliceerd': '2026-12-10', 'tot': '2026-11-09', 'opgehaald': ruw['opgehaald'][:10],
         'url': URL, 'toelichting': URL + '/technische-toelichting-op-de-regionale-monitor-brede-welvaart',
         'dimensies': [{'k': d['value'], 'naam': d['label']} for d in ruw['dimensies']],
         'themas': [{'naam': t['value'], 'dim': t['dimensie']} for t in ruw['themas']],
         'n_gemeenten': n_gm, 'indicatoren': ind_uit, 'samenvatting': samenv}
  json.dump(uit, open(P('data', 'cbsmbw.json'), 'w'), ensure_ascii=False, separators=(',', ':'))
  print('indicatoren', len(ind_uit), 'uniek', len(gezien), 'gemeenten', n_gm, 'bytes', os.path.getsize(P('data', 'cbsmbw.json')))
  for code in GMS:
    tl = collections.Counter(); pt = collections.Counter()
    for i in ind_uit:
      if i['dubbel']: continue
      x = i['g'][code]
      if not x: continue
      tl[x['trend'].replace('raster_', '')] += 1
      if x['pos']: pt[x['pos']['kw']] += 1
    print(code, dict(tl), dict(pt))


if __name__ == '__main__':
  main()
