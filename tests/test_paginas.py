"""Vanaf elke pagina (Gemeenten, Voorzieningen, Bodemdaling, Vergelijk, Welvaart, Verhalen, 3D) moet elke knop
in de menubalk werken: panelen openen, Tabel en Tekenen gaan naar de kaart, een andere pagina vervangt de huidige.
Ook: de laag Voorzieningen (bron per punt, geen dubbele punten, alleen echte gemeentehuizen).
Gebruik: python3 tests/test_paginas.py"""
from playwright.sync_api import sync_playwright
import pathlib, sys
U = 'file://' + str(pathlib.Path(__file__).resolve().parent.parent / 'regiokaart-midden-holland.html')
PAG = {'nwGm': 'gp', 'nwVz': 'vzp', 'nwKb': 'kbp', 'nwVgl': 'vgl', 'nwBw': 'bw', 'nwVerhalen': 'vhKies', 'nw3d': 'd3'}
fout = 0
def check(ok, wat):
    global fout
    if not ok:
        fout += 1
        print('FOUT:', wat)
with sync_playwright() as p:
    b = p.chromium.launch(args=['--use-gl=angle', '--use-angle=swiftshader', '--enable-unsafe-swiftshader'])
    c = b.new_context(viewport={'width': 1440, 'height': 900})
    c.add_init_script("localStorage.setItem('regiokaart-rondleiding-v2','1')")
    pg = c.new_page(); err = []
    pg.on('pageerror', lambda e: err.append(str(e)))
    pg.goto(U); pg.wait_for_timeout(1800)
    knoppen = ['[data-p=themas]', '[data-p=lagen]', '[data-p=mijn]', '#nwTabel', '#nwTeken', '[data-p=delen]', '[data-p=info]'] + ['#' + k for k in PAG]
    n = 0
    for bron, pid in PAG.items():
        for k in knoppen:
            if k == '#' + bron:
                continue
            pg.evaluate("sluitPaginas(); nwPaneel(null); if(dataView){zetWeergave(false)} if($('wissel').classList.contains('tekenen')) $('btnTekenen').click()")
            pg.click('#' + bron); pg.wait_for_timeout(300)
            if pg.evaluate(f"$('{pid}').hidden"):
                check(False, f'pagina {pid} ging niet open'); continue
            try:
                pg.click('#nwRail ' + k, timeout=3000)
            except Exception:
                check(False, f'{k} niet aan te klikken op pagina {pid}'); continue
            pg.wait_for_timeout(300)
            dicht = pg.evaluate(f"$('{pid}').hidden")
            doel = PAG.get(k[1:])
            ok = dicht if doel is None else (dicht and not pg.evaluate(f"$('{doel}').hidden"))
            if k == '#nwTabel': ok = ok and pg.evaluate("dataView")
            if k.startswith('[data-p'): ok = ok and pg.evaluate("!!nwOpen")
            if k == '#nwTeken': ok = ok and pg.evaluate("$('wissel').classList.contains('tekenen')")
            check(ok, f'{pid} -> {k}')
            n += 1
    # voorzieningen
    vz = pg.evaluate("""(()=>{const f=DATA.voorz.features.map(x=>x.properties);
      const sleutel=new Set(), dubbel=[]; for(const x of DATA.voorz.features){const k=x.properties.t+'|'+x.properties.n+'|'+x.geometry.coordinates.map(v=>v.toFixed(4)).join(',');
        if(sleutel.has(k)) dubbel.push(k); sleutel.add(k);}
      return {n:f.length, zonderBron:f.filter(p=>!p.b).length, gh:f.filter(p=>p.t==='Gemeentehuis').length, zh:f.filter(p=>p.t==='Ziekenhuis').length,
        ha:f.filter(p=>p.t==='Huisarts').length, school:f.filter(p=>p.c==='onderwijs' && !/DUO/.test(p.b)).length, dubbel:dubbel.length, leeg:f.filter(p=>!p.n).length};})()""")
    check(vz['zonderBron'] == 0, f"punten zonder bron: {vz['zonderBron']}")
    check(vz['gh'] == 5, f"gemeentehuizen {vz['gh']} (moet 5)")
    check(vz['zh'] == 1, f"ziekenhuizen {vz['zh']} (moet 1: Gouda; de rest zijn poliklinieken)")
    check(vz['ha'] >= 45, f"huisartslocaties {vz['ha']}")
    check(vz['school'] == 0, 'scholen die niet uit DUO komen')
    check(vz['dubbel'] == 0 and vz['leeg'] == 0, f"dubbel {vz['dubbel']}, zonder naam {vz['leeg']}")
    check(not err, f'JS-fouten: {err[:3]}')
    b.close()
print(f'{n} knopcombinaties en voorzieningen gecontroleerd, fouten: {fout}')
print('OK' if not fout else 'NIET OK'); sys.exit(1 if fout else 0)
