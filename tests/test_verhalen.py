#!/usr/bin/env python3
"""Test van de knop Verhalen en de twaalf kaartverhalen (nieuwe huisstijl, 30-11-2026; zes extra op 15-12-2026).
Gebruik: .venv/bin/python tests/test_verhalen.py   (na scripts/bouw_kaart.py)"""
import os, sys
from playwright.sync_api import sync_playwright

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
URL = 'file://' + os.path.join(ROOT, 'regiokaart-midden-holland.html')
UIT = os.path.join(ROOT, 'tests', 'uit'); os.makedirs(UIT, exist_ok=True)
fout = []
def check(naam, ok, extra=''):
    print(('OK   ' if ok else 'FOUT ') + naam + (f'  ({extra})' if extra else ''))
    if not ok: fout.append(naam)

IDS = ['bodemdaling', 'netcongestie', 'wonen', 'ouder', 'bereikbaar', 'aardgasvrij', 'jonggezin', 'woningmarkt', 'nabij', 'werk', 'klimaat', 'groenehart']
with sync_playwright() as p:
    b = p.chromium.launch(args=['--use-gl=angle', '--use-angle=swiftshader', '--enable-unsafe-swiftshader'])
    pg = b.new_page(viewport={'width': 1440, 'height': 900})
    errs = []
    pg.on('pageerror', lambda e: errs.append(str(e)))
    pg.goto(URL + '#stijl=nieuw&achtergrond=geen'); pg.wait_for_timeout(1500)
    check('knop Verhalen in de balk', pg.locator('#nwVerhalen').is_visible())
    pg.click('#nwVerhalen'); pg.wait_for_timeout(300)
    check('overzicht met twaalf verhalen', pg.locator('#vhKiesLijst .vk-kaart').count() == 12)
    check('link bevat verhaal=alle', 'verhaal=alle' in pg.evaluate('stateHash()'))
    for v in IDS:
        pg.click(f'#vhKiesLijst [data-v={v}]'); pg.wait_for_timeout(500)
        n = pg.evaluate('vhHoofdstukken.length')
        leeg = pg.evaluate("[...document.querySelectorAll('#vhTekst .vh-hfst p:not(.vh-bron)')].filter(p=>/undefined|NaN|null|–%/.test(p.textContent)).length")
        ok = True
        for i in range(n):
            pg.evaluate(f'vhNu=-1; vhToon({i})')
            ok = ok and bool(pg.evaluate("$('vhTitel').textContent")) and not pg.evaluate("$('vhLeg').hidden")
        check(f'{v}: {n} hoofdstukken, elk met kaarttitel en legenda', n >= 5 and ok)
        check(f'{v}: geen lege getallen in de tekst', leeg == 0, leeg)
        if v in IDS[6:]:
            for i in range(n):
                pg.evaluate(f'vhNu=-1; vhToon({i})'); pg.wait_for_timeout(900)
                pg.screenshot(path=os.path.join(UIT, f'verhaal_{v}_{i+1}.png'))
            # buurtkaarten in de nieuwe verhalen: weinig lege buurten (van de bewoonde buurten)
            leegste = pg.evaluate("Math.max(0,...vhHoofdstukken.filter(h=>h.k).map(h=>buurten.features.filter(f=>(clean(f.properties.aantal_inwoners)||0)>=50 && cleanK(f.properties,h.k)==null).length))")
            check(f'{v}: buurtkaarten met hooguit 25 lege bewoonde buurten', leegste <= 25, leegste)
        check(f'{v}: link bevat verhaal', f'verhaal={v}' in pg.evaluate('stateHash()'))
        pg.keyboard.press('Escape'); pg.wait_for_timeout(200)
        check(f'{v}: Esc terug naar het overzicht', pg.evaluate("$('verhaal').hidden && !$('vhKies').hidden"))
    check('bodemdaling en netcongestie hebben bronnen', pg.evaluate("VERHALEN.filter(v=>['bodemdaling','netcongestie'].includes(v.id)).every(v=>v.hfst().filter(h=>h.bron).length>=2)"))
    # 'Bekijk op de kaart' zet de juiste laag aan op de hoofdkaart
    pg.click('#vhKiesLijst [data-v=netcongestie]'); pg.wait_for_timeout(500)
    pg.locator('#vhTekst [data-link]').first.click(); pg.wait_for_timeout(500)
    check('Bekijk op de kaart: netcongestie aan, verhaal dicht', pg.evaluate("$('lyrNet').checked && $('verhaal').hidden && $('vhKies').hidden"))
    # link opent een verhaal direct
    pg.goto('about:blank'); pg.goto(URL + '#stijl=nieuw&verhaal=bodemdaling&achtergrond=geen'); pg.wait_for_timeout(1800)
    check('link opent verhaal bodemdaling', pg.evaluate("!$('verhaal').hidden && vhId==='bodemdaling'"))
    pg.screenshot(path=os.path.join(UIT, 'verhaal_bodemdaling.png'))
    check('demo bij Brede welvaart werkt nog', pg.evaluate("(()=>{ sluitVerhaal(); openVerhaal('demo'); return vhId==='demo' && vhHoofdstukken.length===5; })()"))
    check('geen JavaScript-fouten', not errs, errs[:3])
    b.close()

print('\n' + ('OK' if not fout else f'{len(fout)} FOUT(EN): ' + ', '.join(fout)))
sys.exit(1 if fout else 0)
