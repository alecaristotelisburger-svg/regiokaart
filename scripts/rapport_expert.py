"""Maakt de pagina voor de data-expert (rapporten/data-expert.html) en de downloads (rapporten/downloads/).

Alles wat per thema verandert (naam, jaar, rekenregel, bron, waarden) komt rechtstreeks uit de gebouwde kaart en uit
scripts/bronnen.py, zodat de pagina niet veroudert. De vaste uitleg staat in rapporten/data-expert.sjabloon.html.

Gebruik (na scripts/bouw_kaart.py):  python3 scripts/rapport_expert.py
Uitvoer:
  rapporten/data-expert.html
  rapporten/downloads/buurtcijfers.csv         alle thema's per buurt (komma, punt als decimaal, UTF-8)
  rapporten/downloads/gebieden.csv             alle thema's per gemeente, regio, Zuid-Holland en Nederland
  rapporten/downloads/gegevenswoordenboek.csv  per thema: sleutel, naam, groep, jaar, rekenregel, bron, toelichting
  rapporten/downloads/buurten.geojson          buurtgrenzen (WGS84) met alle thema's als eigenschappen
"""
import csv, datetime, html, io, json, os, re, sys
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from bronnen import BRONNEN, bron_van, opgehaald
from playwright.sync_api import sync_playwright

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
P = lambda *a: os.path.join(ROOT, *a)
e = html.escape
GMS = {'GM1901': 'Bodegraven-Reeuwijk', 'GM0513': 'Gouda', 'GM1931': 'Krimpenerwaard', 'GM0627': 'Waddinxveen', 'GM1892': 'Zuidplas'}   # alfabetisch
# leesbare namen voor gewichten, tellers en noemers (de veldnaam staat in de CSV-kolom 'formule_velden')
W_NAAM = {'aantal_inwoners': 'inwoners', 'woningvoorraad': 'woningen', 'aantal_huishoudens': 'huishoudens', 'oppervlakte_land_in_ha': 'landoppervlakte (ha)',
          'soc_inw23': 'inwoners 2023', 'soc_inw24': 'inwoners 2024', 'soc_hh23': 'huishoudens 2023', 'soc_jeugd_w': 'inwoners 0–14 jaar (benadering voor jongeren tot 18)',
          'soc_wmo_n': 'Wmo-cliënten', 'ggd_w': 'inwoners van 15 jaar en ouder (benadering voor 18+)', 'pol_inw': 'inwoners', 'sl_inw': 'inwoners (benadering voor 15–75 jaar)',
          'sl_1575': 'inwoners 15–75 jaar', 'sl_won': 'woningen', 'bw_65': 'inwoners van 65 jaar en ouder', 'bw_hh24': 'huishoudens 2024', 'bw_ao_n': 'personen met een AO-uitkering',
          'bw_inw25': 'inwoners 2025', 'ea_won': 'woningen', 'pbl_weq': 'woningequivalenten', 'el_n_ab': 'woningen met label A–B', 'el_n_efg': 'woningen met label E–G',
          'el_n_geen': 'woningen zonder label', 'el_n_label': 'woningen met een label', 'el_n_won': 'woningen', 'aantal_bedrijfsvestigingen': 'bedrijfsvestigingen',
          'aantal_nieuwbouw_woningen': 'nieuwbouwwoningen', 'geboorte_totaal': 'levendgeborenen', 'aantal_personen_met_een_ww_uitkering_totaal': 'personen met WW',
          'aantal_personen_met_een_alg_bijstandsuitkering_tot': 'personen met bijstand'}
def wn(v):
    if v in W_NAAM: return W_NAAM[v]
    POL = {'totaal': 'misdrijven', 'inbraak': 'woninginbraken', 'fiets': 'fietsdiefstallen', 'geweld': 'geweldsmisdrijven', 'vernieling': 'vernielingen',
           'overlast': 'overlastmeldingen', 'jeugd': 'meldingen van jeugdoverlast'}
    m = re.match(r'pol_(.+)_n$', v)
    return 'geregistreerde ' + POL.get(m.group(1), m.group(1)) if m else v
def jaar(t):
    if t['jaar']: return str(t['jaar'])
    if t['trend']: return f"{M['tj']}–{M['kj']}"
    if t['key'].startswith('rt_'): return 'berekend 2026'
    return ''

# ---------- 1. gegevens uit de gebouwde kaart ----------
with sync_playwright() as p:
    b = p.chromium.launch(); pg = b.new_page()
    pg.route('**/*', lambda r: r.continue_() if r.request.url.startswith(('file:', 'data:')) else r.abort())
    pg.goto('file://' + P('regiokaart-midden-holland.html') + '#stijl=oud'); pg.wait_for_timeout(2500)
    M = pg.evaluate("""() => {
      const fmt = (t,v) => { try{ return t.fmt(v); }catch(e){ return ''; } };
      const th = THEMES.filter(t=>!t.eigen).map(t=>({key:t.key, label:t.label, g:t.g, jaar:t.jaar||null, agg:t.agg||null, cmp:t.cmp===null?null:(t.cmp?{...t.cmp}:undefined),
        trend:t.trend?t.trend.soort:null, nieuw:!!t.nieuw, note:t.note||'', voorbeeld:fmt(t, 12.34), officieel: !!(GEBIED.GM0513 && !t.trend && (t.key in GEBIED.GM0513)),
        gebied: Object.fromEntries([...Object.keys(GM),'regio'].map(c=>[c, t.trend ? trendWaarde(c==='regio'?null:c, t.key.slice(3)) : gebiedWaarde(c, t, false)])),
        zh: DATA.ref && DATA.ref.zh ? (DATA.ref.zh[t.key] ?? null) : null, nl: DATA.ref && DATA.ref.nl ? (DATA.ref.nl[t.key] ?? null) : null}));
      const keys = th.map(t=>t.key);
      const buurt = buurten.features.map(f=>{ const p=f.properties; const o={buurtcode:p.buurtcode, buurtnaam:p.buurtnaam, gemeentecode:p.gemeentecode, gemeentenaam:GM[p.gemeentecode]};
        for(const k of keys) o[k]=cleanK(p,k); return o; });
      const geo = buurten.features.map(f=>f.geometry);
      return {th, buurt, geo, kj: KJ, tj: TJ, nb: buurten.features.length, ramp: RAMP};
    }""")
    b.close()
TH = M['th']; SPEC = json.load(open(P('data', 'spec.json'))); KWB = json.load(open(P('data', 'kwb_jaar.json')))

def regel(t):
    """Rekenregel in woorden en als formule."""
    if t['trend']: return ('verandering', 'Verandering tussen ' + str(M['tj']) + ' en ' + str(M['kj']) + (' in procentpunten' if t['trend'] == 'pp' else ' in procenten'))
    a = t['agg'] or {}
    if a.get('type') == 'sum': return ('som', 'Σ x')
    if a.get('type') == 'w': return ('gewogen gemiddelde', f"Σ x·w / Σ w, w = {wn(a.get('w'))}")
    if a.get('type') == 'ratio':
        m = a.get('mult', 1); return ('teller / noemer', f"Σ {wn(a.get('num'))} / Σ {wn(a.get('den'))}" + (f" × {m:g}".replace('1000', '1.000') if m != 1 else ''))
    return ('–', '')
def bron_tekst(t):
    b = bron_van(t['key']); return f"{b['lev']}: {b['naam']}"
def num(v, d=4):
    if v is None: return ''
    return ('%.' + str(d) + 'f') % v if isinstance(v, float) else str(v)

# ---------- 2. downloads ----------
D = P('rapporten', 'downloads'); os.makedirs(D, exist_ok=True)
keys = [t['key'] for t in TH]
with open(os.path.join(D, 'buurtcijfers.csv'), 'w', newline='', encoding='utf-8-sig') as f:
    w = csv.writer(f); w.writerow(['buurtcode', 'buurtnaam', 'gemeentecode', 'gemeentenaam'] + keys)
    for r in M['buurt']: w.writerow([r['buurtcode'], r['buurtnaam'], r['gemeentecode'], r['gemeentenaam']] + [num(r[k]) for k in keys])
with open(os.path.join(D, 'gebieden.csv'), 'w', newline='', encoding='utf-8-sig') as f:
    w = csv.writer(f); w.writerow(['code', 'naam'] + keys)
    for c in list(GMS) + ['regio']: w.writerow([c, GMS.get(c, 'Regio Midden-Holland')] + [num(t['gebied'].get(c)) for t in TH])
    w.writerow(['PV28', 'Zuid-Holland'] + [num(t['zh']) for t in TH]); w.writerow(['NL01', 'Nederland'] + [num(t['nl']) for t in TH])
with open(os.path.join(D, 'gegevenswoordenboek.csv'), 'w', newline='', encoding='utf-8-sig') as f:
    w = csv.writer(f); w.writerow(['sleutel', 'naam', 'groep', 'jaar', 'rekenregel', 'formule', 'formule_velden', 'gemeentecijfer', 'bron', 'eenheid_voorbeeld', 'toelichting'])
    for t in TH:
        r = regel(t); a = t['agg'] or {}
        velden = ';'.join(f'{k}={a[k]}' for k in ('w', 'num', 'den', 'mult') if k in a)
        w.writerow([t['key'], t['label'], t['g'], jaar(t), r[0], r[1], velden, 'officieel (bron)' if t['officieel'] else ('verandering' if t['trend'] else 'opgeteld uit buurten'),
                                  bron_tekst(t), t['voorbeeld'], re.sub(r'\s+', ' ', t['note'])])
geo = {'type': 'FeatureCollection', 'features': [{'type': 'Feature', 'properties': {k: v for k, v in r.items() if v is not None}, 'geometry': g} for r, g in zip(M['buurt'], M['geo'])]}
json.dump(geo, open(os.path.join(D, 'buurten.geojson'), 'w'), ensure_ascii=False, separators=(',', ':'))
from lagenregister import register as _register, MAANDNAAM as _MN
LR = _register()
with open(os.path.join(D, 'lagenregister.csv'), 'w', newline='', encoding='utf-8-sig') as f:
    w = csv.writer(f); w.writerow(['id', 'soort', 'naam', 'bron', 'peil', 'cyclus', 'laatst_verwerkt', 'volgende_update', 'status', 'verversen', 'url', 'beheerder', 'noot'])
    for r in LR: w.writerow([r['id'], r['soort'], r['naam'], r['bron'], r['peil'], r['cyclus'], r['verwerkt'] or '', r['volgende'] or r['verwacht'] or '', r['status'], r['script'], r['url'], r['beheerder'], r['noot']])
groottes = {n: os.path.getsize(os.path.join(D, n)) for n in os.listdir(D)}
kb = lambda n: (f"{groottes[n] / 1048576:.1f} MB" if groottes[n] > 1048576 else f"{round(groottes[n] / 1024)} kB").replace('.', ',')

# ---------- 3. tabellen voor de pagina ----------
bron_rijen = ''
for b in BRONNEN:
    d = opgehaald(b); dd = datetime.date.fromisoformat(d).strftime('%-d-%-m-%Y') if d else '–'
    ruw = ', '.join(f'<code>{e(x)}</code>' for x in b['ruw']) or '<span class="fijn">niet bewaard</span>'
    uit = ', '.join(f'<code>{e(x)}</code>' for x in b['uit'])
    bron_rijen += (f"<tr><td><b><a href='{e(b['url'])}' rel='noopener'>{e(b['naam'])}</a></b><br><span class='fijn'>{e(b['lev'])}</span></td>"
                   f"<td>{e(b['wat'])}<br><span class='fijn' style='white-space:normal'>{e(b['tabel'])}</span><br><span class='fijn'>Jaar: {e(b['jaar'])} · opgehaald {dd}</span></td>"
                   f"<td><code>{e(b['script'])}</code><br><span class='fijn' style='white-space:normal'>{ruw} → {uit}</span></td><td class='fijn' style='white-space:normal'>{e(b['ververs'])}</td></tr>")
woord = ''
groepen = []
for t in TH:
    if t['g'] not in groepen: groepen.append(t['g'])
for gr in groepen:
    woord += f"<tr class='grp'><td colspan='6'>{e(gr)}</td></tr>"
    for t in [x for x in TH if x['g'] == gr]:
        r = regel(t)
        woord += (f"<tr data-zoek='{e((t['key'] + ' ' + t['label'] + ' ' + t['g'] + ' ' + bron_tekst(t)).lower())}'><td><code>{e(t['key'])}</code></td><td><b>{e(t['label'])}</b><br><span class='fijn' style='white-space:normal'>{e(t['note'])}</span></td>"
                  f"<td>{jaar(t)}</td><td>{e(r[0])}<br><span class='fijn'><code>{e(r[1])}</code></span></td>"
                  f"<td>{'officieel' if t['officieel'] else ('verandering' if t['trend'] else 'uit buurten')}</td><td class='fijn' style='white-space:normal'>{e(bron_tekst(t))}</td></tr>")
LR_ST = {'verversen': ('verversen', 'nu verversen'), 'binnenkort': ('binnenkort', 'binnenkort'), 'actueel': ('actueel', 'actueel'), 'naar behoefte': ('behoefte', 'naar behoefte'), 'live': ('live', 'live'), 'onbekend': ('behoefte', 'onbekend')}
LR_SOORT = {'thema': 'cijfers per buurt', 'pagina': 'pagina', 'laag': 'kaartlaag'}
_dd = lambda d: datetime.date.fromisoformat(d).strftime('%-d-%-m-%Y') if d else '–'
_vol = lambda r: 'live' if r['cyclus'] == 'live' else (r['verwacht'] or (f"{_MN[int(r['volgende'][5:7]) - 1]} {r['volgende'][:4]}" if r['volgende'] else 'als de bron verandert'))
_volgorde = ['verversen', 'binnenkort', 'actueel', 'onbekend', 'naar behoefte', 'live']
lr_rijen = ''
for r in sorted(LR, key=lambda r: (_volgorde.index(r['status']), r['volgende'] or '9999', r['naam'])):
    k, t = LR_ST[r['status']]
    lr_rijen += (f"<tr><td><span class='lr {k}'>{t}</span></td><td><b>{e(r['naam'])}</b><br><span class='fijn'>{LR_SOORT[r['soort']]} · <code>{e(r['id'])}</code></span>{('<br><span class=\'fijn\' style=\'white-space:normal\'>' + e(r['noot']) + '</span>') if r['noot'] else ''}</td>"
                 f"<td>{e(r['bron'])}<br><span class='fijn' style='white-space:normal'>{e(r['peil'])} · <a href='{e(r['url'])}' rel='noopener'>bron</a></span></td>"
                 f"<td>{_dd(r['verwerkt']) if r['verwerkt'] else '–'}<br><span class='fijn' style='white-space:normal'>{e(r['cyclus'])} · volgende: {e(_vol(r))}</span></td>"
                 f"<td class='fijn' style='white-space:normal'><code>{e(r['script'])}</code></td><td class='fijn'>{e(r['beheerder']) or '<i>nog toe te wijzen</i>'}</td></tr>")
_tel = {s: sum(1 for r in LR if r['status'] == s) for s in _volgorde}
lr_tel = ', '.join(f"{n} {LR_ST[s][1]}" for s, n in _tel.items() if n)
n_off = sum(1 for t in TH if t['officieel'])
import json as _j
_v = _j.load(open(P('tests', 'uit', 'validatie.json'))) if os.path.exists(P('tests', 'uit', 'validatie.json')) else None
n_gecontroleerd = len(_v['gecontroleerd']) if _v else '–'
n_off_gec = sum(1 for t in TH if t['officieel'] and _v and t['key'] in {r['key'] for r in _v['gecontroleerd']}); n_w = sum(1 for t in TH if (t['agg'] or {}).get('type') == 'w')
n_r = sum(1 for t in TH if (t['agg'] or {}).get('type') == 'ratio'); n_s = sum(1 for t in TH if (t['agg'] or {}).get('type') == 'sum'); n_t = sum(1 for t in TH if t['trend'])
voorbeeld = next(t for t in TH if t['key'] == 'percentage_personen_65_jaar_en_ouder')

VUL = {'N_GECONTROLEERD': n_gecontroleerd, 'N_OFF_GECONTROLEERD': n_off_gec, 'N_THEMA': len(TH), 'N_BUURT': M['nb'], 'N_BRON': len(BRONNEN), 'N_OFF': n_off, 'N_W': n_w, 'N_R': n_r, 'N_S': n_s, 'N_T': n_t,
       'KJ': M['kj'], 'TJ': M['tj'], 'BRONNEN': bron_rijen, 'WOORDENBOEK': woord, 'DATUM': datetime.date.today().strftime('%-d-%-m-%Y'),
       'KB_BUURT': kb('buurtcijfers.csv'), 'KB_GEB': kb('gebieden.csv'), 'KB_WOORD': kb('gegevenswoordenboek.csv'), 'KB_GEO': kb('buurten.geojson'),
       'VB_GOUDA': f"{voorbeeld['gebied']['GM0513']:.1f}".replace('.', ','), 'NIEUWE_BUURTEN': ', '.join(KWB.get('nieuwe_buurten', [])),
       'LAGENREGISTER': lr_rijen, 'LR_TEL': lr_tel, 'KB_LR': kb('lagenregister.csv'),
       'RAMP': ''.join(f"<i style='background:{c}'></i>" for c in M['ramp'])}
STIJL = re.search(r'<style>.*?</style>', open(P('rapporten', 'datakwaliteit.sjabloon.html')).read(), re.S).group(0)
uit = open(P('rapporten', 'data-expert.sjabloon.html')).read().replace('{{STIJL}}', STIJL)
for k, v in VUL.items(): uit = uit.replace('{{' + k + '}}', str(v))
assert '{{' not in uit, uit[uit.index('{{'):uit.index('{{') + 40]
open(P('rapporten', 'data-expert.html'), 'w').write('<!doctype html>\n<html lang="nl">\n<head><meta charset="utf-8"><meta name="viewport" content="width=device-width, initial-scale=1, viewport-fit=cover"></head>\n<body>\n' + uit + '\n</body>\n</html>\n')
print('rapporten/data-expert.html:', len(TH), 'thema\'s,', len(BRONNEN), 'bronnen; downloads:', {n: kb(n) for n in groottes})
