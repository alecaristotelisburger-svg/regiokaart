"""Test van de CBS-monitor naast de thermometer (Brede welvaart). Gebruik: python3 tests/test_cbs_mbw.py"""
import os, sys, json, gzip
from playwright.sync_api import sync_playwright
ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
U = 'file://' + os.path.join(ROOT, 'regiokaart-midden-holland.html')
S = sys.argv[1] if len(sys.argv) > 1 else os.path.join(os.path.dirname(__file__), 'uit'); os.makedirs(S, exist_ok=True)
ok = []; mis = []
def check(n, c, i=''):
    (ok if c else mis).append(n); print(('  ok   ' if c else '  FOUT ') + n, '' if c else i)

D = json.load(open(os.path.join(ROOT, 'data', 'cbsmbw.json')))
RUW = os.path.join(ROOT, 'bron-downloads', 'cbs-mbw-2026')
wiel = {(r['indicator'], r['statcode']): r for r in json.load(gzip.open(os.path.join(RUW, 'cbs-regionale-mbw-wiel-2026.json.gz')))['wiel_data']}
thema = {(r['indicator'], r['statcode']): r for r in json.load(gzip.open(os.path.join(RUW, 'cbs-regionale-mbw-thema-2026.json.gz')))['thema_data']}
GMS = ['GM1901', 'GM0513', 'GM1931', 'GM0627', 'GM1892']
I = D['indicatoren']
check('40 verschillende indicatoren in twee dimensies', len({i['id'] for i in I}) == 40 and {i['dim'] for i in I} == {'H', 'L'})
check('342 gemeenten in de monitor', D['n_gemeenten'] == 342)
check('waarden = CBS (wiel_data) voor alle gemeenten', all(i['g'][c]['w'] == wiel[(i['id'], c)]['value'] for i in I for c in GMS if i['g'][c]))
check('trendoordeel = CBS', all(i['g'][c]['trend'] == wiel[(i['id'], c)]['trend_kleur_class'] for i in I for c in GMS if i['g'][c]))
kw = {'groen': 'boven', 'rood': 'onder', 'grijs': 'midden'}
check('posities = CBS (rank, aantal, kwartiel)', all(i['g'][c]['pos'] == ({'rang': thema[(i['id'], c)]['rank'], 'n': thema[(i['id'], c)]['aantal'], 'kw': kw[thema[(i['id'], c)]['rank_kleur_class']]}
      if thema.get((i['id'], c), {}).get('rank_kleur_class') else None) for i in I for c in GMS if i['g'][c]))
ink = next(i for i in I if i['id'] == '01_KL_H_36')['g']['GM0513']
check('Gouda mediaan besteedbaar inkomen 2025: € 38.900, plaats 203 van 339', ink['w'] == 38900 and ink['jaar'] == 2025 and ink['pos']['rang'] == 203 and ink['pos']['n'] == 339)
check('richting: werkloosheid lager = gunstiger, inkomen hoger', next(i for i in I if i['id'] == '09_E&V_13')['richting'] == -1 and next(i for i in I if i['id'] == '01_KL_H_36')['richting'] == 1)

with sync_playwright() as p:
    b = p.chromium.launch(); ctx = b.new_context(viewport={'width': 1440, 'height': 900}, accept_downloads=True)
    ctx.add_init_script("try{localStorage.setItem('regiokaart-rondleiding-v2','1')}catch(e){}")
    pg = ctx.new_page(); fout = []; pg.on('pageerror', lambda e: fout.append(str(e)))
    pg.goto(U); pg.wait_for_timeout(1600)
    pg.click('#nwBw'); pg.wait_for_timeout(500)
    check('tabblad CBS-monitor helemaal rechts', pg.evaluate("[...document.querySelectorAll('#bw .bw-tabs button')].map(b=>b.textContent).pop()") == 'CBS-monitor')
    check('verwijzing vanaf de thermometer', pg.is_visible('#bwNaarCbs'))
    pg.click('#bwNaarCbs'); pg.wait_for_timeout(400)
    t = pg.inner_text('#bwInhoud')
    check('uitleg: officiële meting, signaalfunctie, geen regiocijfer', 'naast de thermometer' not in t.split('\n')[1].lower() and 'signaalfunctie' in t and 'COROP' in t)
    check('in het kort: vijf gemeenten en Zuid-Holland', all(n in pg.inner_text('.cm-tel thead') for n in ['Bodegraven-Reeuwijk', 'Gouda', 'Krimpenerwaard', 'Waddinxveen', 'Zuidplas', 'Zuid-Holland']))
    n_h = sum(1 for i in I if i['dim'] == 'H')
    check('Hier en nu: alle indicatoren als regel', pg.evaluate("document.querySelectorAll('.cm-tab tr.cm-rij').length") == n_h)
    check('Gouda-inkomen in de tabel', '€ 38.900' in pg.inner_text('.cm-tab'))
    check('tabel past in de breedte', pg.evaluate("(t=>t.scrollWidth<=t.parentElement.clientWidth+1)(document.querySelector('.cm-tab'))"))
    pg.click('tr.cm-rij[data-i="01_KL_H_36|H"]'); pg.wait_for_timeout(300)
    d = pg.inner_text('tr.bw-detail')
    check('regel openklappen: omschrijving en lijntje', 'besteedbaar' in d.lower() and pg.evaluate("!!document.querySelector('tr.bw-detail svg')"))
    pg.click('#cmDim button[data-d=L]'); pg.wait_for_timeout(300)
    check('wissel naar Later', pg.evaluate("document.querySelectorAll('.cm-tab tr.cm-rij').length") == sum(1 for i in I if i['dim'] == 'L') and 'Broeikasgasemissies' in pg.inner_text('.cm-tab'))
    with pg.expect_download() as dl: pg.click('#cmCsv')
    txt = open(dl.value.path(), encoding='utf-8-sig').read().splitlines()
    check('CSV met bron, kop en alle indicatoren', txt[0].startswith('"Bron: CBS') and len(txt) == 2 + len(I), len(txt))
    pg.evaluate("document.getElementById('bwInhoud').scrollTop=0"); pg.screenshot(path=S + '/cbs-monitor.png')
    pg.click('#bw .bw-tabs [data-tab=thermometer]'); pg.wait_for_timeout(300)
    check('thermometer werkt nog', pg.evaluate("document.querySelectorAll('#bwInhoud tr.bw-dim').length") == 11)
    check('geen JavaScript-fouten', not fout, fout[:3])
    b.close()

print(f'\n{len(ok)} goed, {len(mis)} fout')
sys.exit(1 if mis else 0)
