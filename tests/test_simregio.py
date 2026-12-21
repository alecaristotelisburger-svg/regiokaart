"""Geheime laag SimRegio: 'simcity' typen opent hem, gebouwen laden, de waterstand werkt, dag/nacht werkt.
Draait via een eigen lokale server (de laag haalt data/simcity/* op). Langzaam met SwiftShader (enkele minuten).
Gebruik: python3 tests/test_simregio.py"""
import http.server, threading, pathlib, sys, time
from playwright.sync_api import sync_playwright
ROOT = str(pathlib.Path(__file__).resolve().parent.parent)
class Q(http.server.SimpleHTTPRequestHandler):
    def __init__(self, *a, **k): super().__init__(*a, directory=ROOT, **k)
    def log_message(self, *a): pass
srv = http.server.ThreadingHTTPServer(('127.0.0.1', 8766), Q); threading.Thread(target=srv.serve_forever, daemon=True).start()
fout = 0
def check(ok, wat):
    global fout
    print(('ok   ' if ok else 'FOUT ') + wat); fout += 0 if ok else 1
with sync_playwright() as p:
    b = p.chromium.launch(args=['--use-gl=angle', '--use-angle=swiftshader', '--enable-unsafe-swiftshader'])
    c = b.new_context(viewport={'width': 1280, 'height': 800}); c.add_init_script("localStorage.setItem('regiokaart-rondleiding-v2','1')")
    pg = c.new_page(); err = []; pg.on('pageerror', lambda e: err.append(str(e)))
    pg.goto('http://127.0.0.1:8766/regiokaart-midden-holland.html'); pg.wait_for_timeout(2500)
    check(pg.evaluate("$('sc').hidden"), 'laag is verborgen bij het openen')
    pg.mouse.click(700, 400); pg.keyboard.type('simcit'); pg.wait_for_timeout(300)
    check(pg.evaluate("$('sc').hidden"), "'simcit' doet nog niets")
    pg.keyboard.type('y')
    for _ in range(100):
        time.sleep(2)
        if pg.evaluate("!$('sc').hidden && $('scLaden').hidden"): break
    check(pg.evaluate("!$('sc').hidden && $('scLaden').hidden"), "'simcity' opent SimRegio en laadt")
    check(pg.evaluate("scGeb && scGeb.features.length") > 100000, 'meer dan 100.000 gebouwen')
    pg.evaluate("$('scWater').value=2; $('scWater').dispatchEvent(new Event('input'))"); pg.wait_for_timeout(2500)
    st = pg.evaluate("$('scWaterStat').textContent"); check('onder water' in st and 'gebouwen nat' in st, 'waterstand +2 m: ' + st)
    pg.evaluate("$('scDijken').click()"); pg.wait_for_timeout(2500)
    st2 = pg.evaluate("$('scWaterStat').textContent"); check(st2 != st, 'zonder dijken een andere uitkomst: ' + st2)
    pg.evaluate("$('scTijd').value=22; $('scTijd').dispatchEvent(new Event('input'))"); pg.wait_for_timeout(500)
    check(pg.evaluate("$('sc').classList.contains('nacht')"), "om 22:00 is het nacht")
    pg.evaluate("scKaart.jumpTo({center:[4.7065,52.0170], zoom:14.6, pitch:60})"); pg.wait_for_timeout(8000)
    check(pg.evaluate("scTrein.length>5 && scBus.length>0 && scKaart.getSource('beweeg')._data.features.length>20"), 'treinen, bussen, vliegtuig en ballon bewegen')
    pg.keyboard.press('Escape'); pg.wait_for_timeout(300)
    check(pg.evaluate("$('sc').hidden"), 'Esc sluit de laag')
    check(not err, f'geen JS-fouten {err[:3]}')
    b.close()
srv.shutdown()
print('OK' if not fout else f'{fout} fout'); sys.exit(1 if fout else 0)
