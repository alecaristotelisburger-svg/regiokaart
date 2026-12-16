"""Test van het register per laag (scripts/lagenregister.py): volledig, in de kaart en op de pagina voor de data-expert.
Gebruik: python3 tests/test_lagenregister.py (na bouw_kaart.py en rapport_expert.py)"""
import os, sys, re, csv, json
from playwright.sync_api import sync_playwright
ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(ROOT, 'scripts'))
from lagenregister import LAGEN, register, MAANDEN
from bronnen import BRONNEN
U = 'file://' + os.path.join(ROOT, 'regiokaart-midden-holland.html')
ok = []; mis = []
def check(n, c, i=''):
    (ok if c else mis).append(n); print(('  ok   ' if c else '  FOUT ') + n, '' if c else i)

src = open(os.path.join(ROOT, 'src', 'src.html')).read()
laag_ids = set(re.findall(r"'(lyr\w+)'", re.search(r'const LAAG_IDS = \{(.*?)\};', src).group(1))) - {'lyrFill'}
reg_ids = {r['id'] for r in LAGEN}
check('elke kaartlaag heeft een regel in het register', laag_ids <= reg_ids, sorted(laag_ids - reg_ids))
check('geen dubbele regels', len(reg_ids) == len(LAGEN))
check('geldige cyclus', all(r['cyclus'] in set(MAANDEN) | {'live', 'naar behoefte', 'vast'} for r in LAGEN))
bron_ids = {b['id'] for b in BRONNEN}
check('verwijzingen naar bronnen bestaan', all(set(r['bronnen']) <= bron_ids for r in LAGEN), [r['id'] for r in LAGEN if not set(r['bronnen']) <= bron_ids])
check('verwijzingen naar data-bestanden bestaan', all(os.path.exists(os.path.join(ROOT, 'data', u)) for r in LAGEN for u in r['uit']))
REG = register()
check('niet-live regels hebben een datum van verwerken (behalve de vaste overzichtskaart)', all(r['verwerkt'] for r in REG if r['cyclus'] not in ('live',) and r['id'] != 'lyrSnap'),
      [r['id'] for r in REG if not r['verwerkt'] and r['cyclus'] != 'live'])
check('volgende update ligt na het verwerken', all(r['volgende'] > r['verwerkt'] for r in REG if r['volgende']))
check('regelmatige bronnen hebben een volgende update of een verwachting', all(r['volgende'] or r['verwacht'] for r in REG if r['cyclus'] in MAANDEN))
check('prognose: geen nieuwe meer (PBL en CBS stoppen)', next(r for r in REG if r['id'] == 'prognose')['cyclus'] == 'vast')

rows = list(csv.DictReader(open(os.path.join(ROOT, 'rapporten', 'downloads', 'lagenregister.csv'), encoding='utf-8-sig')))
check('CSV voor de data-analist met alle regels', len(rows) == len(LAGEN) and {'beheerder', 'volgende_update', 'verversen'} <= set(rows[0]))
exp = open(os.path.join(ROOT, 'rapporten', 'data-expert.html')).read()
check('pagina data-expert: sectie Beheer per laag met alle onderdelen', 'id="beheer"' in exp and all(f"<code>{r['id']}</code>" in exp for r in LAGEN))
check('pagina data-expert: download lagenregister.csv', 'downloads/lagenregister.csv' in exp)

with sync_playwright() as p:
    b = p.chromium.launch(); ctx = b.new_context(viewport={'width': 1440, 'height': 900})
    ctx.add_init_script("try{localStorage.setItem('regiokaart-rondleiding-v2','1')}catch(e){}")
    pg = ctx.new_page(); fout = []; pg.on('pageerror', lambda e: fout.append(str(e)))
    pg.goto(U); pg.wait_for_timeout(1600)
    pg.evaluate("nwPaneel('info')"); pg.wait_for_timeout(300)
    check('paneel Info: blok "Hoe actueel is elke laag?"', pg.is_visible('#klapActueel summary'))
    pg.click('#klapActueel summary'); pg.wait_for_timeout(300)
    check('alle regels in de kaart', pg.evaluate("document.querySelectorAll('#lrLijst .lr-rij').length") == len(LAGEN))
    t = pg.inner_text('#lrLijst')
    check('status, peil en volgende update zichtbaar', 'gegevens:' in t and 'volgende update' in t and 'live' in t)
    check('geen JavaScript-fouten', not fout, fout[:3])
    b.close()

print(f'\n{len(ok)} goed, {len(mis)} fout')
sys.exit(1 if mis else 0)
