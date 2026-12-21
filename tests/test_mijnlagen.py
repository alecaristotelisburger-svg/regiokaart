#!/usr/bin/env python3
"""Test van 'Mijn kaartlagen' (zonder server; vernieuwd 21-12-2026).
Keuze 'Wat wil je maken?', punten/routes/gebieden, buurten aanklikken, hoeken, ongedaan maken, tabel,
rekenen (per gemeente, inwoners, filter, thema per buurt), delen (GeoJSON, CSV, KML, link) en inlezen.
Gebruik: python3 tests/test_mijnlagen.py   (na scripts/bouw_kaart.py; adressen opzoeken vraagt internet)"""
import os, sys, json, threading, functools, http.server, socketserver
from playwright.sync_api import sync_playwright

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
UIT = os.path.join(ROOT, 'tests', 'uit'); os.makedirs(UIT, exist_ok=True)
class Stil(http.server.SimpleHTTPRequestHandler):
    def log_message(self, *a): pass
class Server(socketserver.TCPServer): allow_reuse_address = True
srv = Server(('127.0.0.1', 0), functools.partial(Stil, directory=ROOT)); threading.Thread(target=srv.serve_forever, daemon=True).start()
URL = f'http://127.0.0.1:{srv.server_address[1]}/regiokaart-midden-holland.html'
fout = []
def check(naam, ok, extra=''):
    print(('OK   ' if ok else 'FOUT ') + naam + (f'  ({extra})' if extra else ''))
    if not ok: fout.append(naam)

with sync_playwright() as p:
    b = p.chromium.launch(args=['--use-gl=angle', '--use-angle=swiftshader', '--enable-unsafe-swiftshader'])
    ctx = b.new_context(viewport={'width': 1440, 'height': 900}, accept_downloads=True)
    ctx.add_init_script("localStorage.setItem('regiokaart-rondleiding-v2','1')")
    pg = ctx.new_page(); errs = []
    pg.on('pageerror', lambda e: errs.append(str(e)))
    pg.goto(URL + '#achtergrond=geen&kaart=13/52.012/4.71'); pg.wait_for_timeout(1500)
    pg.evaluate("localStorage.removeItem('regiokaart-mijnlagen-v1'); ML.lagen=[]; mlAlles()")
    check('knop Mijn lagen in de balk', pg.locator('#nwRail [data-p=mijn]').is_visible())
    pg.click('#nwRail [data-p=mijn]'); pg.wait_for_timeout(200)
    check('lege toestand: keuze "Wat wil je maken?" met 5 mogelijkheden', pg.locator('.ml-keuze').count() == 5)
    pg.click('.ml-keuze[data-c=punt]'); pg.wait_for_timeout(200)
    check('nieuwe laag in bewerkmodus met balk', pg.evaluate("ML.lagen.length===1 && !!mlBewerkId && !$('mlBalk').hidden && mlTool==='punt'"))
    pg.mouse.click(900, 450); pg.wait_for_timeout(300)
    check('klik zet een punt en opent het formulier met plek en inwoners', pg.evaluate("ML.lagen[0].items.length===1 && !$('mlForm').hidden && /inwoners binnen 500 m/.test($('mlFMaat').textContent)"))
    pg.fill('#mlFTitel', 'Proef onderwaterdrainage'); pg.fill('#mlFTekst', 'Testtekst'); pg.click('#mlForm [data-i=boom]')
    pg.evaluate("document.querySelector('.ml-props').open=true"); pg.fill('#mlFNKey', 'Status'); pg.fill('#mlFNVal', 'gepland')
    pg.click('#mlFOk'); pg.wait_for_timeout(200)
    check('punt opgeslagen met titel, icoon en eigen veld', pg.evaluate("(i=>i.titel==='Proef onderwaterdrainage' && i.icoon==='boom' && i.props.Status==='gepland')(ML.lagen[0].items[0])"))
    # punt verslepen
    pin = pg.locator('.ml-pin').first.bounding_box(); oud = pg.evaluate("ML.lagen[0].items[0].ll.join()")
    pg.mouse.move(pin['x']+15, pin['y']+15); pg.mouse.down(); pg.mouse.move(pin['x']+80, pin['y']+60, steps=6); pg.mouse.up(); pg.wait_for_timeout(200)
    check('punt verslepen', pg.evaluate("ML.lagen[0].items[0].ll.join()") != oud)
    pg.click('#mlBalkTerug'); pg.wait_for_timeout(200)
    check('ongedaan maken zet het punt terug', pg.evaluate("ML.lagen[0].items[0].ll.join()") == oud)
    # route
    pg.click('#mlBalk [data-t=lijn]')
    for x, y in [(700, 300), (800, 360), (880, 330)]:
        pg.mouse.click(x, y); pg.wait_for_timeout(120)
    check('lengte tijdens tekenen', 'Lengte nu' in pg.inner_text('#mlHint'))
    pg.click('#mlKlaarLijn'); pg.wait_for_timeout(200)
    check('hoeken van de route om te verslepen', pg.locator('.ml-hoek:not(.ml-tussen)').count() == 3 and pg.locator('.ml-tussen').count() == 2)
    pg.locator('.ml-tussen').first.click(); pg.wait_for_timeout(200)
    check('tussenbolletje voegt een hoek toe', pg.evaluate("ML.lagen[0].items.find(i=>i.type==='lijn').ll.length===4"))
    pg.fill('#mlFTitel', 'Fietsroute'); pg.click('#mlFOk'); pg.wait_for_timeout(200)
    # buurt aanklikken als gebied
    pg.click('#mlBalk [data-t=buurt]'); pg.mouse.click(900, 600); pg.wait_for_timeout(300)
    gb = pg.evaluate("ML.lagen[0].items.filter(i=>i.type==='vlak' && i.props.buurtcode).length")
    check('buurt aanklikken voegt hem toe als gebied', gb == 1, pg.inner_text('#mlHint'))
    pg.mouse.click(900, 600); pg.wait_for_timeout(300)
    check('nogmaals klikken haalt hem weg', pg.evaluate("ML.lagen[0].items.filter(i=>i.type==='vlak').length") == 0)
    pg.mouse.click(900, 600); pg.wait_for_timeout(200)
    pg.click('#mlBalk [data-t=gemeente]'); pg.mouse.click(600, 250); pg.wait_for_timeout(300)
    check('gemeente aanklikken voegt hem toe', pg.evaluate("ML.lagen[0].items.some(i=>i.props && i.props.gemeentecode)"))
    pg.click('#mlBalkKlaar'); pg.wait_for_timeout(200)
    check('bewerken gestopt, laag zichtbaar met pin', pg.evaluate("!mlBewerkId && $('mlBalk').hidden && document.querySelectorAll('.ml-pin').length===1"))
    check('legenda toont de eigen laag', 'Mijn plekken' in pg.evaluate("$('kaartLegenda').textContent"))
    check('export (PDF/PNG) kent de eigen laag', pg.evaluate("activeLayers().some(x=>x.l.includes('eigen kaartlaag'))"))
    check('kaart naar canvas tekent zonder fouten', pg.evaluate("(()=>{ try{ mapToCanvas(1,false); return true; }catch(e){ return false; } })()"))
    # rekenen
    pg.locator('.ml-laag').first.locator('[data-o=reken]').click(); pg.wait_for_timeout(300)
    check('rekenen: per gemeente en inwoners in de buurt', pg.locator('.ml-gmtab').count() >= 1 and 'inwoners' in pg.inner_text('#mlInwUit'))
    pg.locator('.ml-reken [data-s="500"]').click(); pg.wait_for_timeout(200)
    check('straal kiezen', pg.evaluate("mlRekenStraal") == 500 and 'binnen 500 m' in pg.inner_text('#mlInwUit'))
    pg.locator('.ml-reken [data-r=cirkels]').check(); pg.wait_for_timeout(200)
    check('cirkels op de kaart', pg.evaluate("!!mlStraalLaag && mlStraalLaag.getLayers().length>=1"))
    pg.select_option('.ml-reken [data-f=veld]', 'Status'); pg.wait_for_timeout(200)
    pg.locator(".ml-cats input[data-c='gepland']").uncheck(); pg.wait_for_timeout(200)
    check('filter verbergt items', pg.evaluate("mlZicht(ML.lagen[0]).length < ML.lagen[0].items.length && document.querySelectorAll('.ml-pin').length===0"))
    pg.select_option('.ml-reken [data-f=veld]', ''); pg.wait_for_timeout(200)
    pg.locator('.ml-reken [data-r=thema]').click(); pg.wait_for_timeout(400)
    check('tel per buurt wordt een thema', pg.evaluate("$('theme').value.startsWith('eigen_') && THEMES.find(t=>t.key===$('theme').value).label.includes('aantal per buurt')"))
    # tabel
    pg.locator('.ml-laag').first.locator('[data-a=tabel]').click(); pg.wait_for_timeout(200)
    check('tabel opent met alle items', pg.locator('#mlTabIn tbody tr').count() == pg.evaluate("ML.lagen[0].items.length"))
    pg.locator('#mlTabIn tbody tr').first.locator('input[data-v=titel]').fill('Andere titel'); pg.keyboard.press('Tab'); pg.wait_for_timeout(150)
    check('titel wijzigen in de tabel', pg.evaluate("ML.lagen[0].items[0].titel") == 'Andere titel')
    pg.click('#mlTabKolom'); pg.fill('#mlKolNaam', 'Jaar'); pg.click('#mlKolOk'); pg.wait_for_timeout(150)
    check('kolom toevoegen in de tabel', pg.locator('#mlTabIn th:has-text("Jaar")').count() == 1)
    pg.click('#mlTabelX')
    # inlezen: coördinaten
    pg.locator('.ml-laag').first.locator('[data-o=reken]').click()
    pg.click('#mlNieuw'); pg.wait_for_timeout(150); pg.click('.ml-keuze[data-c=lijst]'); pg.wait_for_timeout(200)
    pg.fill('#mlPlak', 'Naam\tlat\tlon\tSoort\tWoningen\nA\t52,0175\t4,7046\tNieuwbouw\t120\nB\t52,0300\t4,7010\tTransformatie\t40\nC\t51,9985\t4,6800\tNieuwbouw\t650')
    pg.click('#mlPlakOk'); pg.wait_for_timeout(200)
    check('kolommen geraden: coördinaten', pg.evaluate("$('mlIWijze').value==='coord' && $('mlILat').value==='lat' && $('mlITitel').value==='Naam'"))
    pg.select_option('#mlIKleur', 'Soort'); pg.select_option('#mlIGroot', 'Woningen'); pg.fill('#mlINaam', 'Woningbouw test')
    pg.click('#mlIOk'); pg.wait_for_timeout(600)
    check('lijst ingelezen als bellen, kleur per soort', pg.evaluate("(()=>{ const l=ML.lagen.find(x=>x.naam==='Woningbouw test'); return l && l.items.length===3 && l.stijl==='bel' && l.kleurVeld==='Soort' && mlCats(l).length===2; })()"))
    # inlezen: adressen (PDOK; zonder internet een duidelijke melding)
    pg.click('#mlNieuw'); pg.wait_for_timeout(150); pg.click('.ml-keuze[data-c=lijst]'); pg.wait_for_timeout(200)
    pg.fill('#mlPlak', 'Naam;Adres;Plaats\nStadhuis;Markt 1;Gouda\nStation;Stationsplein 1;Gouda\nOnzin;Bestaatnietstraat 999;Nergenshuizen')
    pg.click('#mlPlakOk'); pg.wait_for_timeout(200)
    check('kolommen geraden: adres en plaats', pg.evaluate("$('mlIWijze').value==='adres' && $('mlIAdres').value==='Adres' && $('mlIPlaats').value==='Plaats'"))
    pg.click('#mlIOk'); pg.wait_for_timeout(5000)
    n = pg.evaluate("(ML.lagen.find(x=>x.naam==='Geplakte lijst')||{items:[]}).items.length")
    if n == 0 and 'PDOK' in pg.evaluate("($('mlIStatus')||{}).textContent||''"):
        print('-    adressen opzoeken overgeslagen: geen verbinding met PDOK (melding getoond)'); pg.click('#mlImportX')
    else:
        check('adressen opgezocht bij PDOK (2 van 3, met melding)', n == 2 and 'Niet gevonden' in pg.evaluate("$('mlMelding').textContent"), n)
    pg.screenshot(path=os.path.join(UIT, 'mijnlagen.png'))
    # stijl
    wb = pg.locator(".ml-laag:has-text('Woningbouw test')")
    wb.locator('[data-o=stijl]').click(); pg.wait_for_timeout(150)
    pg.locator(".ml-laag:has-text('Woningbouw test') [data-st=stip]").click(); pg.wait_for_timeout(150)
    check('stijl wisselen naar stip', pg.evaluate("ML.lagen.find(x=>x.naam==='Woningbouw test').stijl==='stip'"))
    pg.locator(".ml-laag:has-text('Woningbouw test') [data-st=bel]").click(); pg.wait_for_timeout(150)
    # delen: GeoJSON, CSV, KML, link
    pg.locator(".ml-laag:has-text('Woningbouw test') [data-o=delen]").click(); pg.wait_for_timeout(150)
    with pg.expect_download() as d:
        pg.locator(".ml-laag:has-text('Woningbouw test') [data-d=geo]").click()
    pad = os.path.join(UIT, 'kaartlaag-test.geojson'); d.value.save_as(pad)
    gj = json.load(open(pad))
    check('bestand is GeoJSON met de instellingen van de laag', gj.get('type') == 'FeatureCollection' and len(gj['features']) == 3 and gj['regiokaart']['lagen'][0]['grootteVeld'] == 'Woningen')
    with pg.expect_download() as d:
        pg.locator(".ml-laag:has-text('Woningbouw test') [data-d=csv]").click()
    csv = open(d.value.path(), encoding='utf-8-sig').read()
    check('CSV met kopregel en 3 rijen', csv.splitlines()[0].startswith('soort;titel') and len(csv.strip().splitlines()) == 4)
    with pg.expect_download() as d:
        pg.locator(".ml-laag:has-text('Woningbouw test') [data-d=kml]").click()
    kml = open(d.value.path(), encoding='utf-8').read()
    check('KML met 3 placemarks', kml.count('<Placemark>') == 3)
    pg.locator(".ml-laag:has-text('Woningbouw test') [data-d=link]").click(); pg.wait_for_timeout(600)
    link = pg.input_value('.ml-linkvak')
    check('link met de laag erin', '&laag=' in link or '#laag=' in link, len(link))
    # herladen: blijft bewaard in deze browser
    aantal = pg.evaluate("ML.lagen.length")
    pg.reload(); pg.wait_for_timeout(1500)
    check('na herladen nog dezelfde lagen', pg.evaluate("ML.lagen.length") == aantal)
    # de link openen in een andere browser
    c2 = b.new_context(viewport={'width': 1440, 'height': 900}); c2.add_init_script("localStorage.setItem('regiokaart-rondleiding-v2','1')")
    q = c2.new_page(); q.on('pageerror', lambda e: errs.append('link: '+str(e)))
    q.goto(link.replace('https://alecaristotelisburger-svg.github.io/regiokaart/regiokaart-midden-holland.html', URL)); q.wait_for_timeout(2000)
    check('link opent de laag in Mijn lagen', q.evaluate("ML.lagen.length===1 && ML.lagen[0].naam==='Woningbouw test' && ML.lagen[0].items.length===3 && ML.lagen[0].stijl==='bel'"))
    c2.close()
    # bewaard bestand weer openen
    pg.evaluate("nwPaneel('mijn')"); pg.click('#mlNieuw'); pg.wait_for_timeout(150)
    with pg.expect_file_chooser() as fc:
        pg.click('.ml-keuze[data-c=bestand]')
    fc.value.set_files(pad); pg.wait_for_timeout(600)
    check('bewaard bestand weer geopend met dezelfde stijl', pg.evaluate(f"ML.lagen.length==={aantal+1} && ML.lagen[0].naam==='Woningbouw test' && ML.lagen[0].stijl==='bel' && ML.lagen[0].kleurVeld==='Soort'"))
    # dupliceren en verwijderen (bevestiging in de pagina, geen browservenster)
    eerste = pg.locator('.ml-laag').first
    eerste.locator('[data-o=meer]').click(); pg.wait_for_timeout(100); pg.locator('.ml-laag').first.locator('[data-a=dup]').click(); pg.wait_for_timeout(150)
    check('laag dupliceren', pg.evaluate("ML.lagen.length") == aantal + 2)
    pg.locator('.ml-laag').first.locator('[data-a=weg]').click(); pg.wait_for_timeout(100)   # 'Meer' staat nog open
    check('eerste klik vraagt om bevestiging', pg.evaluate("ML.lagen.length") == aantal + 2)
    pg.locator('.ml-laag').first.locator('[data-a=weg]').click(); pg.wait_for_timeout(200)
    check('tweede klik verwijdert', pg.evaluate("ML.lagen.length") == aantal + 1)
    pg.locator('.ml-terug').first.click(); pg.wait_for_timeout(200)
    check('verwijderen ongedaan maken', pg.evaluate("ML.lagen.length") == aantal + 2)
    pg.evaluate("localStorage.removeItem('regiokaart-mijnlagen-v1')")
    check('geen JavaScript-fouten', not errs, errs[:3])
    b.close()
srv.shutdown()
print('\n' + ('OK' if not fout else f'{len(fout)} FOUT(EN): ' + ', '.join(fout)))
sys.exit(1 if fout else 0)
