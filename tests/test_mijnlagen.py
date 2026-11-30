#!/usr/bin/env python3
"""Test van 'Mijn kaartlagen' (stap 1, zonder server; nieuwe huisstijl, 30-11-2026).
Gebruik: .venv/bin/python tests/test_mijnlagen.py   (na scripts/bouw_kaart.py; adressen opzoeken vraagt internet)"""
import os, sys, json
from playwright.sync_api import sync_playwright

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
URL = 'file://' + os.path.join(ROOT, 'regiokaart-midden-holland.html')
UIT = os.path.join(ROOT, 'tests', 'uit'); os.makedirs(UIT, exist_ok=True)
fout = []
def check(naam, ok, extra=''):
    print(('OK   ' if ok else 'FOUT ') + naam + (f'  ({extra})' if extra else ''))
    if not ok: fout.append(naam)

with sync_playwright() as p:
    b = p.chromium.launch(args=['--use-gl=angle', '--use-angle=swiftshader', '--enable-unsafe-swiftshader'])
    ctx = b.new_context(viewport={'width': 1440, 'height': 900}, accept_downloads=True)
    pg = ctx.new_page(); errs = []
    pg.on('pageerror', lambda e: errs.append(str(e)))
    pg.goto(URL + '#stijl=nieuw&achtergrond=geen&kaart=13/52.012/4.71'); pg.wait_for_timeout(1500)
    pg.evaluate("localStorage.removeItem('regiokaart-mijnlagen-v1'); ML.lagen=[]; mlAlles()")
    check('knop Mijn lagen in de balk', pg.locator('#nwRail [data-p=mijn]').is_visible())
    pg.click('#nwRail [data-p=mijn]'); pg.wait_for_timeout(200)
    check('paneel met lege toestand', pg.locator('.ml-leeg').count() == 1)
    pg.click('#mlNieuw'); pg.wait_for_timeout(200)
    check('nieuwe laag in bewerkmodus met balk', pg.evaluate("ML.lagen.length===1 && !!mlBewerkId && !$('mlBalk').hidden && mlTool==='punt'"))
    # punt zetten door op de kaart te klikken
    pg.mouse.click(900, 450); pg.wait_for_timeout(300)
    check('klik zet een punt en opent het formulier', pg.evaluate("ML.lagen[0].items.length===1 && !$('mlForm').hidden"))
    pg.fill('#mlFTitel', 'Proef onderwaterdrainage'); pg.fill('#mlFTekst', 'Testtekst'); pg.click('#mlForm [data-i=boom]'); pg.click('#mlFOk'); pg.wait_for_timeout(200)
    check('punt opgeslagen met titel en icoon', pg.evaluate("ML.lagen[0].items[0].titel==='Proef onderwaterdrainage' && ML.lagen[0].items[0].icoon==='boom'"))
    # route
    pg.click('#mlBalk [data-t=lijn]')
    for x, y in [(700, 300), (800, 360), (880, 330)]:
        pg.mouse.click(x, y); pg.wait_for_timeout(120)
    pg.click('#mlKlaarLijn'); pg.wait_for_timeout(200)
    pg.fill('#mlFTitel', 'Fietsroute'); pg.click('#mlFOk'); pg.wait_for_timeout(200)
    check('route met 3 punten', pg.evaluate("ML.lagen[0].items.some(i=>i.type==='lijn' && i.ll.length===3 && i.titel==='Fietsroute')"))
    pg.click('#mlBalkKlaar'); pg.wait_for_timeout(200)
    check('bewerken gestopt, laag zichtbaar met pin', pg.evaluate("!mlBewerkId && $('mlBalk').hidden && document.querySelectorAll('.ml-pin').length===1"))
    check('legenda toont de eigen laag', 'Nieuwe kaartlaag 1' in pg.evaluate("$('kaartLegenda').textContent"))
    check('export (PDF/PNG) kent de eigen laag', pg.evaluate("activeLayers().some(x=>x.l.includes('eigen kaartlaag'))"))
    check('kaart naar canvas tekent zonder fouten', pg.evaluate("(()=>{ try{ mapToCanvas(1,false); return true; }catch(e){ return false; } })()"))
    # lijst plakken met coördinaten
    pg.click('#mlInlees'); pg.wait_for_timeout(200)
    pg.fill('#mlPlak', 'Naam\tlat\tlon\tSoort\tWoningen\nA\t52,0175\t4,7046\tNieuwbouw\t120\nB\t52,0300\t4,7010\tTransformatie\t40\nC\t51,9985\t4,6800\tNieuwbouw\t650')
    pg.click('#mlPlakOk'); pg.wait_for_timeout(200)
    check('kolommen geraden: coördinaten', pg.evaluate("$('mlIWijze').value==='coord' && $('mlILat').value==='lat' && $('mlITitel').value==='Naam'"))
    pg.select_option('#mlIKleur', 'Soort'); pg.select_option('#mlIGroot', 'Woningen'); pg.fill('#mlINaam', 'Woningbouw test')
    pg.click('#mlIOk'); pg.wait_for_timeout(600)
    check('lijst ingelezen als bellen, kleur per soort', pg.evaluate("(()=>{ const l=ML.lagen.find(x=>x.naam==='Woningbouw test'); return l && l.items.length===3 && l.stijl==='bel' && l.kleurVeld==='Soort' && mlCats(l).length===2; })()"))
    # lijst met adressen (PDOK)
    pg.click('#mlInlees'); pg.wait_for_timeout(200)
    pg.fill('#mlPlak', 'Naam;Adres;Plaats\nStadhuis;Markt 1;Gouda\nStation;Stationsplein 1;Gouda\nOnzin;Bestaatnietstraat 999;Nergenshuizen')
    pg.click('#mlPlakOk'); pg.wait_for_timeout(200)
    check('kolommen geraden: adres en plaats', pg.evaluate("$('mlIWijze').value==='adres' && $('mlIAdres').value==='Adres' && $('mlIPlaats').value==='Plaats'"))
    pg.click('#mlIOk'); pg.wait_for_timeout(5000)
    n = pg.evaluate("(ML.lagen.find(x=>x.naam==='Geplakte lijst')||{items:[]}).items.length")
    check('adressen opgezocht bij PDOK (2 van 3, met melding)', n == 2 and 'Niet gevonden' in pg.evaluate("$('mlMelding').textContent"), n)
    pg.screenshot(path=os.path.join(UIT, 'mijnlagen.png'))
    # stijl aanpassen
    pg.evaluate("ML.lagen.find(x=>x.naam==='Geplakte lijst').open='stijl'; mlRender()")
    pg.locator(".ml-laag:has-text('Geplakte lijst') [data-st=stip]").click(); pg.wait_for_timeout(150)
    check('stijl wisselen naar stip', pg.evaluate("ML.lagen.find(x=>x.naam==='Geplakte lijst').stijl==='stip'"))
    # bewaren als bestand en weer openen
    with pg.expect_download() as d:
        pg.locator(".ml-laag:has-text('Woningbouw test') [data-a=bewaar]").click()
    pad = os.path.join(UIT, 'kaartlaag-test.geojson'); d.value.save_as(pad)
    gj = json.load(open(pad))
    check('bestand is GeoJSON met de instellingen van de laag', gj.get('type') == 'FeatureCollection' and len(gj['features']) == 3 and gj['regiokaart']['lagen'][0]['grootteVeld'] == 'Woningen')
    # herladen: blijft bewaard in deze browser
    pg.reload(); pg.wait_for_timeout(1500)
    check('na herladen nog 3 lagen', pg.evaluate("ML.lagen.length") == 3)
    pg.evaluate("nwPaneel('mijn')"); pg.click('#mlInlees'); pg.wait_for_timeout(200)
    pg.set_input_files('#mlFile', pad); pg.wait_for_timeout(600)
    check('bewaard bestand weer geopend met dezelfde stijl', pg.evaluate("ML.lagen.length===4 && ML.lagen[0].naam==='Woningbouw test' && ML.lagen[0].stijl==='bel' && ML.lagen[0].kleurVeld==='Soort'"))
    # verwijderen (bevestiging)
    pg.on('dialog', lambda dl: dl.accept())
    pg.locator('.ml-laag').first.locator('[data-a=weg]').click(); pg.wait_for_timeout(200)
    check('laag verwijderen na bevestiging', pg.evaluate("ML.lagen.length") == 3)
    pg.evaluate("localStorage.removeItem('regiokaart-mijnlagen-v1')")
    check('geen JavaScript-fouten', not errs, errs[:3])
    b.close()

print('\n' + ('OK' if not fout else f'{len(fout)} FOUT(EN): ' + ', '.join(fout)))
sys.exit(1 if fout else 0)
