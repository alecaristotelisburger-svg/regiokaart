"""Maakt rapporten/datakwaliteit.html uit tests/uit/validatie.json (draai eerst scripts/valideer.py).

De tekst staat in rapporten/datakwaliteit.sjabloon.html; dit script vult de getallen en tabellen in.
Bronnen en actualiteit komen uit scripts/bronnen.py.
"""
import json, os, sys, html, datetime
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from bronnen import BRONNEN, bron_van, opgehaald

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
v = json.load(open(os.path.join(ROOT, 'tests', 'uit', 'validatie.json')))
GMS = {'GM1901': 'Bodegraven-Reeuwijk', 'GM0513': 'Gouda', 'GM1931': 'Krimpenerwaard', 'GM0627': 'Waddinxveen', 'GM1892': 'Zuidplas'}   # alfabetisch
e = html.escape
def nl(x, d=1):
    if x is None: return '–'
    return f'{x:,.{d}f}'.replace(',', 'X').replace('.', ',').replace('X', '.')
G = v['gecontroleerd']; GK = {r['key']: r for r in G}; I = v['intern']; KAART = v['kaart']
n_gelijk = sum(1 for r in G if r['slechtst'] == 'gelijk'); n = len(G); n_alle = len(KAART)
oud_afw = [(r, c, g) for r in G for c, g in r['gemeenten'].items() if g['oordeel_buurtsom'] in ('klein', 'groot') and g['officieel']]
oud_themas = len({r['key'] for r, _, _ in oud_afw}); oud_gelijk = n - oud_themas
herr = [k for k, r in I.items() if r['herrekend']]; herr_ok = sum(1 for k in herr if I[k]['herrekend_ok'])
zonder = [t for t in KAART if t['key'] not in GK]
herr_zonder = [t for t in zonder if I[t['key']]['herrekend']]
bereik_fout = {k: r['bereik'] for k, r in I.items() if not r['bereik_ok']}
n_uitschieter = sum(1 for r in I.values() if r['uitschieters'])

# ---------- hoe precies is 'gelijk'? ----------
def stap(x):   # zelfde regel als in valideer.py: hoe nauwkeurig is het officiële cijfer gepubliceerd?
    if x is None: return 0
    if abs(x - round(x)) < 1e-9: return 1 if abs(x) < 1000 else 10 if abs(x - round(x, -1)) < 1e-9 else 1
    if abs(x * 10 - round(x * 10)) < 1e-6: return 0.1
    return 0
cellen = [(r, c, g) for r in G for c, g in list(r['gemeenten'].items()) + ([('NL', r['nl'])] if r['nl'] else []) if g and g['oordeel']]
exact = [x for x in cellen if abs(x[2]['kaart'] - x[2]['officieel']) <= stap(x[2]['officieel']) / 2 + 1e-9]
marge = [x for x in cellen if x not in exact]
def verschil_tekst(x):
    r, c, g = x; d = abs(g['kaart'] - g['officieel'])
    eenheid = ' procentpunt' if r['procent'] else ''
    return f"{nl(d, 2 if d < 1 else 1)}{eenheid} ({e(r['label'].lower())}, {GMS.get(c, 'Nederland')}: {nl(g['kaart'], 2)} tegen {nl(g['officieel'], 2)})"
grootste = max(marge, key=lambda x: abs(x[2]['kaart'] - x[2]['officieel']) / abs(x[2]['officieel'] or 1)) if marge else None
afgeleid_n = sum(1 for r in G if r['bron'].startswith('berekend') or 'berekend' in r['bron'])
oud_rel = sorted(((abs(g['buurtsom'] - g['officieel']) / abs(g['officieel']) * 100, r, c, g) for r in G for c, g in r['gemeenten'].items()
                  if g['buurtsom'] is not None and g['officieel']), key=lambda x: -x[0])
oud_max = oud_rel[0] if oud_rel else None
oud_top = []
for x in oud_rel:
    if x[1]['label'].lower() not in oud_top: oud_top.append(x[1]['label'].lower())
    if len(oud_top) == 3: break

# ---------- voorbeelden oud/nieuw ----------
vb = sorted(oud_afw, key=lambda x: -abs(x[2]['buurtsom'] - x[2]['officieel']) / abs(x[2]['officieel']))
gezien, voorbeelden = set(), []
for r, c, g in vb:
    if r['key'] in gezien: continue
    gezien.add(r['key']); voorbeelden.append((r, c, g))
    if len(voorbeelden) == 8: break
dec = lambda off: 0 if abs(off) >= 100 else 1 if abs(off) >= 1 or abs(off * 10 - round(off * 10)) < 1e-6 else 2
rij_vb = ''.join(f"<tr><td>{e(r['label'])}</td><td>{GMS[c]}</td><td class='num oud'>{nl(g['buurtsom'], dec(g['officieel']))}</td><td class='num'>{nl(g['officieel'], dec(g['officieel']))}</td><td class='num nu'>{nl(g['kaart'], dec(g['officieel']))}</td></tr>" for r, c, g in voorbeelden)

# ---------- tabel met alle thema's ----------
def chip(cls, t): return f"<span class='chip {cls}'>{t}</span>"
def controle(t):
    k, i = t['key'], I[t['key']]
    delen = []
    if k in GK:
        r = GK[k]; gm = [g['oordeel'] for g in r['gemeenten'].values() if g['oordeel']]
        s = f"{sum(1 for o in gm if o == 'gelijk')}/{len(gm)} gemeenten" + (' · NL' if r['nl'] and r['nl']['oordeel'] == 'gelijk' else '')
        delen.append(chip('ok' if r['slechtst'] == 'gelijk' else 'let', 'gelijk aan de bron' if r['slechtst'] == 'gelijk' else 'kleine afwijking') + f" <span class='fijn'>{s}</span>")
    elif i['herrekend']:
        delen.append(chip('ok' if i['herrekend_ok'] else 'let', 'opnieuw berekend: gelijk' if i['herrekend_ok'] else 'herberekening wijkt af'))
    elif k.startswith('tr_'):
        delen.append(chip('uit', 'berekend uit twee CBS-jaren'))
    else:
        delen.append(chip('uit', 'officieel cijfer, niet te koppelen'))
    if not i['bereik_ok']: delen.append(chip('let', e(i['bereik'])))
    return ' '.join(delen)
def dekking(t):
    d = I[t['key']]['dekking']
    if not d: return '<span class="fijn">per gemeente</span>'
    return f"<span class='fijn'>{d[0]} van {d[1]}</span>"
def opvallend(t):
    u = I[t['key']]['uitschieters']
    return '' if not u else '<span class="fijn">' + e(', '.join(f"{x['buurt']}" for x in u[:3])) + ('…' if len(u) > 3 else '') + '</span>'
groepen = []
for t in KAART:
    if t['g'] not in groepen: groepen.append(t['g'])
tabel = ''
for gr in groepen:
    tabel += f"<tr class='grp'><td colspan='5'>{e(gr)}</td></tr>"
    for t in [x for x in KAART if x['g'] == gr]:
        b = bron_van(t['key'])
        bron = GK[t['key']]['bron'] if t['key'] in GK else f"{b['lev']}, {b['naam']}"
        tabel += (f"<tr><td>{e(t['label'])}{f"<span class='jaar'>{t['jaar']}</span>" if t['jaar'] else ''}</td><td class='bron'>{e(bron)}</td>"
                  f"<td>{controle(t)}</td><td class='num'>{dekking(t)}</td><td>{opvallend(t)}</td></tr>")

# ---------- thema's zonder officieel gemeentecijfer, gegroepeerd naar bron ----------
per_bron = {}
for t in zonder: per_bron.setdefault(bron_van(t['key'])['id'], []).append(t)
WAAROM = {'pzh': 'Alleen per buurt gepubliceerd (modelschattingen en analyses van onderzoeksbureaus).',
          'lbm': 'Alleen per buurt; de kaart weegt per gemeente naar inwoners.',
          'osrm': 'Zelf berekend: routes over OpenStreetMap vanaf een vast punt binnen elke buurt. Er bestaat geen officieel cijfer.',
          'ov': 'Zelf berekend uit de dienstregeling. Er bestaat geen officieel cijfer.',
          'pbl': 'Rekenmodel van het PBL per buurt; geen gemeentecijfer in dezelfde vorm.',
          'ongevallen': 'Zelf geteld uit de ongevallenregistratie (BRON).',
          'trend': 'Berekend uit twee CBS-jaren. Inwoners, huishoudens en woningen zijn wél tegen het officiële gemeentecijfer gecontroleerd.',
          'bwextra': 'Het officiële gemeentecijfer staat op de kaart, maar zit in een ander bestand dan de automatische controle leest.',
          'kwb': 'Het officiële gemeentecijfer staat op de kaart, maar de automatische controle kon de kolom niet koppelen (andere naam bij PDOK en CBS).'}
niet_html = ''
for bid, ts in per_bron.items():
    b = next(x for x in BRONNEN if x['id'] == bid)
    ok = sum(1 for t in ts if I[t['key']]['herrekend_ok'])
    nh = sum(1 for t in ts if I[t['key']]['herrekend'])
    extra = f" Herberekend uit de buurten: {ok} van {nh} gelijk." if nh else ''
    niet_html += f"<li><b>{e(b['naam'])}</b> ({len(ts)}: {e(', '.join(t['label'] for t in ts[:5]))}{'…' if len(ts) > 5 else ''}). {WAAROM.get(bid, '')}{extra}</li>"

# ---------- actualiteit ----------
act = ''
for b in BRONNEN:
    d = opgehaald(b)
    dd = datetime.date.fromisoformat(d).strftime('%-d-%-m-%Y') if d else '–'
    act += f"<tr><td><b>{e(b['naam'])}</b><br><span class='fijn' style='white-space:normal'>{e(b['lev'])}</span></td><td>{e(b['jaar'])}</td><td class='num'>{dd}</td><td class='bron'>{e(b['ververs'])}</td></tr>"

bereik_txt = ('Alle thema’s vallen binnen het mogelijke bereik.' if not bereik_fout else
              'Buiten het verwachte bereik: ' + ', '.join(next(t['label'] for t in KAART if t['key'] == k) + f' ({w})' for k, w in bereik_fout.items()) + '.')
vandaag = datetime.date.today().strftime('%-d-%-m-%Y')
VUL = {'N': n, 'GELIJK': n_gelijk, 'ALLE': n_alle, 'OUD_GELIJK': oud_gelijk, 'OUD_THEMAS': oud_themas, 'VOORBEELDEN': rij_vb, 'TABEL': tabel, 'NIET': niet_html,
       'NIET_N': len(zonder), 'HERR_N': len(herr), 'HERR_OK': herr_ok, 'HERR_ZONDER': len(herr_zonder), 'BEREIK': e(bereik_txt), 'UITSCHIETERS': n_uitschieter,
       'ACTUEEL': act, 'BUURTEN': v['buurten'], 'DATUM': vandaag,
       'VERGELIJKINGEN': len(cellen), 'EXACT': len(exact), 'MARGE_N': len(marge), 'MARGE_MAX': verschil_tekst(grootste) if grootste else '–', 'AFGELEID_N': afgeleid_n,
       'OUD_MAX': (f"{nl(oud_max[0], 0)}% ({e(oud_max[1]['label'].lower())} in {GMS[oud_max[2]]}: {nl(oud_max[3]['buurtsom'], 1)} tegen {nl(oud_max[3]['officieel'], 1)})" if oud_max else '–'),
       'OUD_MAX_PCT': (f"{nl(oud_max[0], 0)}%" if oud_max else '–'), 'OUD_TOP': e(', '.join(oud_top))}
uit = open(os.path.join(ROOT, 'rapporten', 'datakwaliteit.sjabloon.html')).read()
for k, w in VUL.items(): uit = uit.replace('{{' + k + '}}', str(w))
assert '{{' not in uit, uit[uit.index('{{'):uit.index('{{') + 30]
# website: een volledig HTML-document; artifact (claude.ai): alleen de inhoud (daar komt het skelet er zelf omheen)
open(os.path.join(ROOT, 'rapporten', 'datakwaliteit.html'), 'w').write('<!doctype html>\n<html lang="nl">\n<head><meta charset="utf-8"><meta name="viewport" content="width=device-width, initial-scale=1, viewport-fit=cover"></head>\n<body>\n' + uit + '\n</body>\n</html>\n')
if len(sys.argv) > 1: open(sys.argv[1], 'w').write(uit)
print('rapporten/datakwaliteit.html:', n_gelijk, '/', n, 'tegen de bron;', herr_ok, '/', len(herr), 'herberekend;', n_alle, 'thema’s')
