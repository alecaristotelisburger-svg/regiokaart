#!/usr/bin/env python3
"""Controle (21-12-2026): logo = terug naar het begin, knop 'Laat … zien' naast de zoekbalk, Bronnen ingeklapt,
uitleg bij Delen, tekst bij Over de kaart, rondleiding in de volgorde van de menubalk."""
import pathlib, sys
from playwright.sync_api import sync_playwright
R = pathlib.Path(__file__).resolve().parent.parent
U = (R / 'regiokaart-midden-holland.html').as_uri()
goed = fout = 0
def check(naam, ok):
    global goed, fout
    print(('  ok  ' if ok else '  FOUT ') + naam); goed += ok; fout += (not ok)
with sync_playwright() as p:
    b = p.chromium.launch(); c = b.new_context(viewport={'width': 1366, 'height': 768})
    c.add_init_script("localStorage.setItem('regiokaart-rondleiding-v2','1')")
    pg = c.new_page(); err = []; pg.on('pageerror', lambda e: err.append(str(e)))
    pg.goto(U + '#thema=brandweerkazerne_gemiddelde_afstand_in_km&lagen=net,ker'); pg.wait_for_timeout(2000)
    check('knop naast de zoekbalk bij een voorzieningenthema', pg.is_visible('#nwLocKnop') and pg.inner_text('#nwLocKnop') == 'Laat brandweerkazernes zien')
    pg.click('#nwLocKnop'); pg.wait_for_timeout(200)
    check('knop zet de locaties aan en verandert van tekst', pg.evaluate("$('lyrLoc').checked") and pg.inner_text('#nwLocKnop') == 'Verberg brandweerkazernes')
    pg.evaluate("$('theme').value='gemiddelde_woningwaarde'; $('theme').dispatchEvent(new Event('change'))"); pg.wait_for_timeout(200)
    check('knop verdwijnt bij een thema zonder locaties', not pg.is_visible('#nwLocKnop'))
    pg.evaluate("openGp('GM0513')"); pg.wait_for_timeout(400); pg.evaluate("nwPaneel('lagen')")
    pg.click('#nwLogo'); pg.wait_for_timeout(1800)
    st = pg.evaluate("({thema:$('theme').value, snap:$('lyrSnap').checked, bg:basemap, gp:$('gp').hidden, paneel:nwOpen, hash:location.hash, aan:lagenAan().map(i=>i.id)})")
    check('logo: thema uit, overzichtskaart aan, achtergrond geen', st['thema'] == '' and st['snap'] and st['bg'] == 'geen')
    check('logo: pagina en paneel dicht', st['gp'] and not st['paneel'])
    check('logo: lagen uit en link leeg', st['aan'] == ['lyrSnap'] and st['hash'] == '')
    pg.evaluate("nwPaneel('info')"); pg.wait_for_timeout(300)
    check('Bronnen standaard ingeklapt met voorproefje', pg.evaluate("!$('klapBron').classList.contains('open') && $('klapBronIn').getBoundingClientRect().height > 20 && $('klapBronIn').getBoundingClientRect().height < 120"))
    pg.locator('#klapBron .klapmeer').click(); pg.wait_for_timeout(500)
    check('Bronnen klapt uit', pg.evaluate("$('klapBron').classList.contains('open')"))
    t = pg.inner_text('#nwPanelen [data-p=info]')
    check('Over de kaart: regiobureau, vijf gemeenten, inwoners en website', 'regiokaart van het regiobureau Midden-Holland' in t and 'Krimpenerwaard' in t and 'inwoners' in t and 'regiomiddenholland.nl' in t)
    pg.evaluate("nwPaneel('delen')"); pg.wait_for_timeout(200)
    t = pg.inner_text('#nwPanelen [data-p=delen]')
    check('uitleg bij Delen', all(x in t for x in ['Kaart downloaden', 'Link kopiëren', 'Presenteren', 'Gemeenteprofiel']))
    volg = pg.evaluate("TOUR.map(s=>s.el()[0]).map(e=>e && (e.id || e.dataset.p))")
    rail = pg.evaluate("[...document.querySelectorAll('#nwRail > button')].filter(b=>getComputedStyle(b).display!=='none').map(b=>b.id || b.dataset.p)")
    pos = [rail.index(x) for x in volg if x in rail]
    check('rondleiding volgt de menubalk van boven naar beneden', len(pos) == len(volg) and pos == sorted(pos))
    check('geen JavaScript-fouten', not err)
    b.close()
print(f'\n{goed} goed, {fout} fout'); sys.exit(1 if fout else 0)
