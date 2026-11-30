#!/usr/bin/env python3
"""Test van de nieuwe kaartlagen en thema's (29-11-2026) en het paneel 'Nieuw' in de nieuwe huisstijl.
Gebruik: .venv/bin/python tests/test_nieuwe_lagen.py   (na scripts/bouw_kaart.py)"""
import os, sys
from playwright.sync_api import sync_playwright

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
URL = 'file://' + os.path.join(ROOT, 'regiokaart-midden-holland.html')
UIT = os.path.join(ROOT, 'tests', 'uit'); os.makedirs(UIT, exist_ok=True)
fout = []
def check(naam, ok, extra=''):
    print(('OK   ' if ok else 'FOUT ') + naam + (f'  ({extra})' if extra else ''))
    if not ok: fout.append(naam)

LAGEN = ['lyrFund', 'lyrLeef', 'lyrPlan', 'lyrBodBew', 'lyrBouw', 'lyrLaad', 'lyrSchool', 'lyrKdv', 'lyrOvV', 'lyrWarmte', 'lyrVk',
         'lyrWonBouw', 'lyrPcEn', 'lyrWarmNet', 'lyrFiets', 'lyrFietsDruk', 'lyrToer',
         'lyrBodKw', 'lyrNetPlan', 'lyrVerkDruk', 'lyrReiz', 'lyrKwal', 'lyrWoonBel', 'lyrMolo', 'lyrWinkel']
THEMAS = ['pbl_meerkost', 'el_ab', 'el_efg', 'el_geen', 'rt_ov_gouda', 'rt_ov_rdam', 'rt_ov_utr',
          'ea_totaal', 'ea_lilek', 'ses_totaal', 'hitte_minimum', 'hitte_overgewicht', 'wzw_dem', 'wzw_lvb', 'wzw_som', 'wzw_zin', 'wzw_psy1', 'wzw_psy2',
          'bereik_ov', 'bereik_fiets', 'bereik_auto', 'bereik_ov_tr']

with sync_playwright() as p:
    b = p.chromium.launch(args=['--use-gl=angle', '--use-angle=swiftshader', '--enable-unsafe-swiftshader'])
    pg = b.new_page(viewport={'width': 1440, 'height': 900})
    errs = []
    pg.on('pageerror', lambda e: errs.append(str(e)))
    pg.goto('about:blank'); pg.goto(URL + '#achtergrond=geen'); pg.wait_for_timeout(1500)
    ids = pg.evaluate('NIEUW_LAGEN.map(n=>n.id)')
    for l in LAGEN:
        check(f'laag {l} bestaat', l in ids)
    check('blok Nieuw bovenaan Kaartlagen', pg.evaluate("document.querySelector('#secLagen h2').nextElementSibling.id==='nieuwLagen'"))
    check('blok Nieuw standaard ingeklapt', pg.evaluate("$('nieuwLagenIn').hidden && $('nieuwKop').getAttribute('aria-expanded')==='false'"))
    pg.click('#nieuwKop'); pg.wait_for_timeout(200)
    check('blok Nieuw klapt uit', pg.evaluate("!$('nieuwLagenIn').hidden") and pg.locator('#lyrFund').is_visible())
    pg.click('#nieuwKop')
    check('label Nieuw bij elke nieuwe laag', pg.evaluate("document.querySelectorAll('#nieuwLagen .layer .nieuw-tag').length") == len(LAGEN))
    for t in THEMAS:
        v = pg.evaluate(f"(()=>{{const t=THEMES.find(x=>x.key==='{t}'); return t&&t.nieuw ? gebiedWaarde('regio',t,false) : null}})()")
        check(f'thema {t} met regiowaarde', v is not None, v)
    v = pg.evaluate("[gebiedWaarde('regio',THEMES.find(x=>x.key==='el_ab'),false), gebiedWaarde('regio',THEMES.find(x=>x.key==='el_efg'),false)]")
    check('labels A/B + E/F/G samen onder 100%', v[0] + v[1] < 100, v)
    n = pg.evaluate("[DATA.nieuw.bouw.punten.length, DATA.nieuw.laad.length, DATA.nieuw.school.length, DATA.nieuw.kdv.length, DATA.nieuw.ov.haltes.length, DATA.nieuw.vierkant.cellen.length]")
    bus = pg.evaluate("[DATA.buslines.features.length, DATA.busstops.features.length, DATA.buslines.features.filter(f=>f.properties.spits).length]")
    check('buslijnen van de provincie (met frequentie)', bus[0] >= 15 and bus[1] > 200 and bus[2] >= 10, bus)
    check('bedrijventerreinen met leegstand/WOZ', pg.evaluate("DATA.bedrijventerreinen.features.filter(f=>f.properties.woz||f.properties.leeg!=null).length") > 40)
    check('aantallen punten redelijk', n[0] > 100 and n[1] > 50 and n[2] > 80 and n[3] > 50 and n[4] > 200 and n[5] > 3000, n)
    # elke laag aan en uit, met legenda op de kaart en in de export
    for l in LAGEN:
        pg.evaluate(f"(()=>{{const i=$('{l}'); i.checked=true; i.dispatchEvent(new Event('change',{{bubbles:true}}));}})()")
        leg = pg.evaluate("$('kaartLegenda').textContent")
        exp = pg.evaluate("activeLayers().length")
        naam = pg.evaluate(f"NIEUW_LAGEN.find(n=>n.id==='{l}').naam")
        check(f'{l}: legenda en export', exp > 0 and len(leg) > 10, naam)
        check(f'{l}: legenda zonder afbeelding', pg.evaluate("$('kaartLegenda').querySelectorAll('img').length===0 && document.querySelectorAll('#secLagen img').length===0"))
        pg.evaluate(f"(()=>{{const i=$('{l}'); i.checked=false; i.dispatchEvent(new Event('change',{{bubbles:true}}));}})()")
    # link: laag + keuze worden bewaard en teruggelezen
    pg.evaluate("(()=>{const r=document.querySelector('input[name=funderingmode][value=droogte]'); r.checked=true; r.dispatchEvent(new Event('change'));})()")
    h = pg.evaluate('stateHash()')
    check('link bevat fundering en droogte', 'fundering' in h and 'funderingkaart=droogte' in h, h)
    v = pg.evaluate("['rt_ov_gouda','rt_ov_rdam','rt_ov_utr'].map(k=>gebiedWaarde('regio',THEMES.find(t=>t.key===k),false))")
    check('OV-reistijd: Gouda sneller dan Rotterdam en Utrecht, alles tussen 15 en 120 min', 15 < v[0] < v[1] < 120 and 15 < v[2] < 120, v)
    pg.goto('about:blank'); pg.goto(URL + '#lagen=postcode,warmtenet,fietsdrukte,knelpunten&postcodekaart=g&knelpunten=nabijheid&kaart=13/52.01/4.71&achtergrond=geen'); pg.wait_for_timeout(1500)
    check('link zet postcode (gas), warmtenet en fietsdrukte aan', pg.evaluate("$('lyrPcEn').checked && $('lyrWarmNet').checked && $('lyrFietsDruk').checked && document.querySelector('input[name=pcmode]:checked').value==='g' && $('lyrMolo').checked && document.querySelector('input[name=molomode]:checked').value==='nabijheid'"))
    pg.screenshot(path=os.path.join(UIT, 'nieuw_energie.png'))
    pg.goto('about:blank'); pg.goto(URL + '#lagen=vierkant,scholen&vierkant=65&kaart=13/52.01/4.71&achtergrond=geen'); pg.wait_for_timeout(1800)
    check('link zet vierkanten (65+) en scholen aan', pg.evaluate("$('lyrVk').checked && $('lyrSchool').checked && document.querySelector('input[name=vkmode]:checked').value==='65'"))
    pg.screenshot(path=os.path.join(UIT, 'nieuw_vierkant.png'))
    # nieuwe huisstijl: knop en paneel Nieuw
    pg.goto('about:blank'); pg.goto(URL + '#stijl=nieuw&achtergrond=geen'); pg.wait_for_timeout(1500)
    check('knop Nieuw in de balk', pg.locator('#nwRail [data-p=nieuw]').is_visible())
    pg.click('#nwRail [data-p=nieuw]'); pg.wait_for_timeout(300)
    k = pg.locator('#nwPanelen [data-p=nieuw] .nwn-kaart').count()
    check('paneel Nieuw toont lagen, thema’s en banen', k == len(LAGEN) + len(THEMAS) + 3, k)
    pg.click('#nwPanelen [data-p=nieuw] [data-id=lyrLaad]'); pg.wait_for_timeout(200)
    check('klik zet laag aan', pg.evaluate("$('lyrLaad').checked") and pg.locator('#nwPanelen [data-id=lyrLaad][aria-pressed=true]').count() == 1)
    pg.click('#nwPanelen [data-p=nieuw] [data-k=el_efg]'); pg.wait_for_timeout(300)
    check('klik kiest thema', pg.evaluate("$('theme').value") == 'el_efg')
    pg.screenshot(path=os.path.join(UIT, 'nieuw_paneel.png'))
    pg.click('#nwRail [data-p=themas]'); pg.wait_for_timeout(300)
    check('label Nieuw in de themacatalogus', pg.locator('#nwCatalogus .nieuw-tag').count() == len(THEMAS))
    pg.evaluate("openGp('GM0513')"); pg.wait_for_timeout(400)
    check('gemeentepagina: banen per sector', pg.locator('#gpBanen .gp-banen span').count() > 10)
    check('gemeentepagina: jongeren (GGD)', pg.locator('#gpJeugd tbody tr').count() >= 10)
    check('gemeentepagina: werkloosheid en toeristenbelasting', 'werkloosheid' in pg.locator('#gpWerk').inner_text() and 'Toeristenbelasting' in pg.locator('#gpWerk').inner_text())
    pg.locator('#gpJeugd').scroll_into_view_if_needed(); pg.screenshot(path=os.path.join(UIT, 'nieuw_jeugd.png'))
    pg.locator('#gpBanen').scroll_into_view_if_needed(); pg.screenshot(path=os.path.join(UIT, 'nieuw_banen.png'))
    check('geen legenda-afbeeldingen meer in de data', pg.evaluate("!JSON.stringify([DATA.klimaat,DATA.bodem,DATA.nieuw,DATA.meer]).includes('data:image')"))
    check('legenda AHN als kleurverloop', pg.evaluate("!!DATA.legendas.ahn.schaal && legHtml('ahn').includes('leg-balk')"))
    check('geen JavaScript-fouten', not errs, errs[:3])
    b.close()

print('\n' + ('OK' if not fout else f'{len(fout)} FOUT(EN): ' + ', '.join(fout)))
sys.exit(1 if fout else 0)
