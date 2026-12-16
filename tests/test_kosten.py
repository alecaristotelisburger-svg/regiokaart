"""Test van de pagina Kosten van bodemdaling (rekenmodel, schuifjes, link, CSV, verhaal, telefoon).
Gebruik: python3 tests/test_kosten.py"""
import os, sys, json, gzip
from playwright.sync_api import sync_playwright
ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
U = 'file://' + os.path.join(ROOT, 'regiokaart-midden-holland.html')
S = sys.argv[1] if len(sys.argv) > 1 else os.path.join(os.path.dirname(__file__), 'uit'); os.makedirs(S, exist_ok=True)
ok = []; mis = []
def check(n, c, i=''):
    (ok if c else mis).append(n); print(('  ok   ' if c else '  FOUT ') + n, '' if c else i)

# --- data: klopt met de ruwe download en de rekenregels
K = json.load(open(os.path.join(ROOT, 'data', 'kosten.json')))
ruw = json.load(gzip.open(os.path.join(ROOT, 'bron-downloads', 'bodemdaling-2026', 'kea-bodemdaling-fundering-2026.json.gz')))
bd = {r['buurtcode']: r for r in ruw['buurtdashboard']}
B = K['buurten']; G = K['gemeenten']
check('251 buurten, alleen de drie nieuwe buurten van 2025 zonder score', len(B) == 251 and sorted(c for c, b in B.items() if b.get('nieuw')) == ['BU05130905', 'BU05130906', 'BU05130907'])
check('scores per buurt = Klimaateffectatlas (paalrot en verschilzetting 2050 hoog)',
      all(abs((b.get('p_hoog') or 0) - (bd[c]['Paalrot_2050_Hoog'] or 0)) < .01 and abs((b.get('v_hoog') or 0) - (bd[c]['Verschilzetting_2050_Hoog'] or 0)) < .01 for c, b in B.items() if not b.get('nieuw')))
check('woningen per gemeente opgeteld = buurten', all(g['won'] == sum(b['w'] for c, b in B.items() if c[2:6] == gm[2:]) for gm, g in G.items()))
herst = lambda gm, s: sum(b['w'] * ((b.get('p_' + s) or 0) + (b.get('v_' + s) or 0)) / 100 for c, b in B.items() if c[2:6] == gm[2:])
check('funderingskosten = woningen x score / 100 x herstelkosten', all(abs(G[gm]['kosten']['fundering'][1] - herst(gm, 'hoog') * 92000) < 1 for gm in G))
check('kengetallen met bron: 100-400, 54.000-92.000, 47.500, 10,5-16,2 t, 119-346',
      [K['kengetal'][k][x] for k, x in [('openbaar', 'laag'), ('openbaar', 'hoog'), ('herstel', 'laag'), ('herstel', 'hoog'), ('nieuwbouw', 'hoog'), ('co2ha', 'laag'), ('co2ha', 'hoog'), ('co2prijs', 'laag'), ('co2prijs', 'hoog')]] == [100, 400, 54000, 92000, 47500, 10.5, 16.2, 119, 346]
      and all(all(b in K['bron'] for b in v['bron']) for v in K['kengetal'].values()))
check('geplande woningen = woningbouwprogramma 2025 (samen 16.381)', sum(g['nieuwbouw'] for g in G.values()) == 16381)
check('veen gevoelig voor veenoxidatie: meeste in Krimpenerwaard, minste in Gouda',
      max(G, key=lambda g: G[g]['veen_ox']) == 'GM1931' and min(G, key=lambda g: G[g]['veen_ox']) == 'GM0513')
check('satellietmeting in vrijwel elke buurt', sum(1 for b in B.values() if 'dal' in b) >= 245)

with sync_playwright() as p:
    b = p.chromium.launch(); ctx = b.new_context(viewport={'width': 1440, 'height': 900}, accept_downloads=True)
    ctx.add_init_script("try{localStorage.setItem('regiokaart-rondleiding-v2','1')}catch(e){}")
    pg = ctx.new_page(); fout = []; pg.on('pageerror', lambda e: fout.append(str(e)))
    pg.goto(U); pg.wait_for_timeout(1800)
    check('knop Bodemdaling in de menubalk', pg.is_visible('#nwKb'))
    pg.click('#nwKb'); pg.wait_for_timeout(800)
    check('pagina opent, knop staat aan', pg.is_visible('#kbp') and pg.get_attribute('#nwKb', 'aria-pressed') == 'true')
    check('vier posten met elk vijf gemeenten en de regio', pg.evaluate("document.querySelectorAll('#kbResVak tbody tr').length") == 24)
    check('waarschuwing: indicatie, nog niet nagekeken', 'nog niet nagekeken' in pg.inner_text('#kbInhoud'))
    check('kaart met 251 buurten', pg.evaluate("Object.keys(kbLaag._layers).length") == 251)
    regio_laag = sum(g['kosten']['openbaar'][0] for g in G.values())
    check('regio openbare ruimte (laag) = inwoners x 100', abs(pg.evaluate("kbPosten(null).openbaar") - regio_laag) < 1)
    check('regio funderingen (laag) = som gemeenten', abs(pg.evaluate("kbPosten(null).fundering") - sum(g['kosten']['fundering'][0] for g in G.values())) < 1)
    check('samenvatting met vier posten', pg.locator('#kbSamenVak .kb-kaart').count() == 4 and 'per inwoner' in pg.inner_text('#kbSamenVak'))
    check('regio heeft een gemeten daling', '–' not in pg.inner_text('#kbDetailVak .vz-tegels > div:nth-child(5) b'))
    check('bronnen met datum als dag-maand-jaar', '16-12-2026' in pg.inner_text('.kb-bronnen'))
    check('bronlinks noemen de bron', 'Platform Slappe Bodem' in pg.inner_text('#kbInstVak'))
    pg.select_option('#kbGebied', 'GM0513'); pg.wait_for_timeout(300)
    check('keuzelijst in samenvatting kiest gemeente', pg.evaluate('kbGm') == 'GM0513' and 'gouda' in pg.inner_text('#kbSamenVak h3').lower())
    pg.select_option('#kbGebied', ''); pg.wait_for_timeout(300)
    pg.click('#kbPreset button[data-p=hoog]'); pg.wait_for_timeout(300)
    check('Hoog: veenweide Krimpenerwaard = script', abs(pg.evaluate("kbPosten('GM1931').veenweide") - G['GM1931']['kosten']['veenweide'][1]) < 1)
    check('knop Hoog staat aan', pg.get_attribute('#kbPreset button[data-p=hoog]', 'aria-pressed') == 'true')
    pg.evaluate("const r=document.getElementById('kbS_openbaar'); r.value=200; r.dispatchEvent(new Event('input'))"); pg.wait_for_timeout(300)
    check('schuifje verandert de uitkomst (Gouda: inwoners x 200)', abs(pg.evaluate("kbPosten('GM0513').openbaar") - G['GM0513']['inw'] * 200) < 1 and pg.is_visible('#kbEigen') and pg.locator('#kbPreset button[aria-pressed=true]').count() == 0)
    pg.fill('#kbInstVak input[data-nb=GM0513]', '1000'); pg.dispatch_event('#kbInstVak input[data-nb=GM0513]', 'change'); pg.wait_for_timeout(300)
    check('eigen aantal woningen telt mee', abs(pg.evaluate("kbPosten('GM0513').nieuwbouw") - 1000 * 47500) < 1)
    pg.click('#kbKeuze button[data-g=GM1931]'); pg.wait_for_timeout(500)
    t = pg.inner_text('#kbDetailVak')
    check('keuze Krimpenerwaard: detail en buurten met grootste opgave', 'Krimpenerwaard' in t and 'Uitbreiding Dorp' in t, t[:200])
    h = pg.evaluate("stateHash()")
    check('gemeente en instelling in de link', 'kosten=GM1931' in h and 'kinst=200~hoog~92000~47500~16.2~346' in h, h)
    with pg.expect_download() as d: pg.click('#kbCsv')
    txt = open(d.value.path(), encoding='utf-8-sig').read().splitlines()
    check('CSV: instelling, kop, vijf gemeenten en regio', len(txt) == 8 and txt[0].startswith('"Instelling') and txt[1].startswith('"Gebied"'), len(txt))
    pg.click('#kbKaartSoort button[data-s=dal]'); pg.wait_for_timeout(300)
    check('kaart wisselt naar gemeten bodemdaling', 'mm per jaar' in pg.inner_text('#kbLeg'))
    pg.evaluate("document.getElementById('kbInhoud').scrollTop=0"); pg.screenshot(path=S + '/kosten-boven.png')
    pg.evaluate("document.getElementById('kbKaart').scrollIntoView()"); pg.wait_for_timeout(300); pg.screenshot(path=S + '/kosten-kaart.png')
    pg.keyboard.press('Escape'); pg.wait_for_timeout(200); check('Esc sluit', not pg.is_visible('#kbp'))

    # link openen in een nieuw tabblad
    pg2 = ctx.new_page(); pg2.on('pageerror', lambda e: fout.append(str(e)))
    pg2.goto(U + '#kosten=GM0513&kinst=250~nu~70000~20000~12~200'); pg2.wait_for_timeout(1800)
    check('link opent de pagina met gemeente en instelling', pg2.is_visible('#kbp') and pg2.evaluate("kbGm") == 'GM0513'
          and pg2.evaluate("JSON.stringify([kbInst.openbaar,kbInst.scen,kbInst.herstel,kbInst.nieuwbouw,kbInst.co2ha,kbInst.co2prijs])") == '[250,"nu",70000,20000,12,200]')
    pg2.goto('about:blank'); pg2.goto(U + '#kosten=regio&kinst=onzin'); pg2.wait_for_timeout(1500)
    check('kapotte instelling in de link: standaard (Laag)', pg2.evaluate("kbInst.openbaar") == 100 and pg2.evaluate("kbGm") is None)
    pg2.close()

    # verhaal Zakkend land: hoofdstuk met eigen kaart en knop
    pg.close(); pg = ctx.new_page(); pg.on('pageerror', lambda e: fout.append(str(e)))
    pg.goto(U + '#verhaal=bodemdaling'); pg.wait_for_timeout(1800)
    knop = pg.query_selector('#vhTekst [data-knop]')
    check('verhaal heeft hoofdstuk "Wat kost het?" met knop', knop is not None and 'Wat kost het?' in pg.inner_text('#vhTekst'))
    knop.scroll_into_view_if_needed(); pg.wait_for_timeout(1200)
    check('kaart van het hoofdstuk uit eigen data', 'per 1.000 woningen' in pg.inner_text('#vhLeg').lower())
    pg.screenshot(path=S + '/kosten-verhaal.png')
    knop.click(); pg.wait_for_timeout(800)
    check('knop opent de rekenhulp', pg.is_visible('#kbp') and not pg.is_visible('#verhaal'))

    # telefoon: via Meer
    tel = b.new_context(viewport={'width': 390, 'height': 844}, is_mobile=True, has_touch=True)
    tel.add_init_script("try{localStorage.setItem('regiokaart-rondleiding-v2','1')}catch(e){}")
    pt = tel.new_page(); pt.on('pageerror', lambda e: fout.append(str(e)))
    pt.goto(U); pt.wait_for_timeout(1800)
    check('telefoon: geen knop in de balk onderin', not pt.is_visible('#nwKb'))
    pt.click('#nwRail [data-p=meer]'); pt.wait_for_timeout(300); pt.click('[data-k=nwKb]'); pt.wait_for_timeout(1200)
    check('telefoon: via Meer te openen, niet breder dan het scherm', pt.is_visible('#kbp') and pt.evaluate("(e=>e.scrollWidth<=e.clientWidth+1)(document.getElementById('kbInhoud'))"))
    pt.screenshot(path=S + '/kosten-telefoon.png')
    check('geen JavaScript-fouten', not fout, fout[:3])
    b.close()

print(f'\n{len(ok)} goed, {len(mis)} fout')
sys.exit(1 if mis else 0)
