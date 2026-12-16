"""Controle: pagina 'Kopieer deze kaart', licentie en het blok in het paneel Info."""
import pathlib, re
from playwright.sync_api import sync_playwright
R = pathlib.Path(__file__).resolve().parent.parent
goed = fout = 0
def check(naam, ok):
    global goed, fout
    print(('  ok  ' if ok else '  FOUT ') + naam); goed += ok; fout += (not ok)

lic = (R / 'LICENSE').read_text()
check('LICENSE is de EUPL-1.2', 'EUROPEAN UNION PUBLIC LICENCE v. 1.2' in lic)
check('publiccode.yml noemt EUPL-1.2 en contact', 'license: EUPL-1.2' in (R / 'publiccode.yml').read_text() and 'aburger@regiomiddenholland.nl' in (R / 'publiccode.yml').read_text())
check('LICENTIES.md zondert logo uit', 'logo' in (R / 'LICENTIES.md').read_text().lower())
html = (R / 'kopieer.html').read_text()
for f in re.findall(r'src="(afbeeldingen/[^"]+|src/fonts/[^"]+)"', html) + re.findall(r'url\((src/fonts/[^)]+)\)', html):
    check(f'bestand bestaat: {f}', (R / f).exists())

with sync_playwright() as p:
    b = p.chromium.launch(); fouten = []
    for naam, vp in [('computer', {'width': 1440, 'height': 900}), ('telefoon', {'width': 390, 'height': 844})]:
        pg = b.new_context(viewport=vp).new_page(); pg.on('pageerror', lambda e: fouten.append(str(e)))
        pg.goto((R / 'kopieer.html').as_uri()); pg.wait_for_timeout(600)
        check(f'{naam}: niet breder dan het scherm', pg.evaluate('document.documentElement.scrollWidth') <= vp['width'])
        check(f'{naam}: alle afbeeldingen geladen', pg.evaluate("[...document.images].every(i=>i.complete&&i.naturalWidth>0)"))
    t = pg.inner_text('body')
    for s in ['Kopieer deze kaart', 'Govroam', 'EUPL-1.2', 'Alec Burger', 'aburger@regiomiddenholland.nl', 'In vijf stappen']:
        check(f'tekst: {s}', s in t)
    check('knop naar GitHub', pg.locator('a[href="https://github.com/alecaristotelisburger-svg/regiokaart"]').count() >= 2)
    check('geen Utrecht op de pagina', 'Utrecht' not in t)
    c = b.new_context(viewport={'width': 1366, 'height': 768}); c.add_init_script("localStorage.setItem('regiokaart-rondleiding-v2','1')")
    k = c.new_page(); k.on('pageerror', lambda e: fouten.append(str(e)))
    k.goto((R / 'regiokaart-midden-holland.html').as_uri()); k.wait_for_timeout(1800); k.evaluate("nwPaneel('info')"); k.wait_for_timeout(400)
    check('blok in het paneel Info', k.evaluate("!!document.querySelector('#nwPanelen #secKopieer')") and k.is_visible('#secKopieer'))
    check('knop verwijst naar kopieer.html', k.get_attribute('#secKopieer a', 'href').endswith('/regiokaart/kopieer.html'))
    check('geen JavaScript-fouten', not fouten); b.close()
print(f'\n{goed} goed, {fout} fout')
