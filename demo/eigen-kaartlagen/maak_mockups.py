#!/usr/bin/env python3
"""Mockups 'Eigen kaartlagen' (30-11-2026). Geen werkende functie: statische ontwerpen als afbeelding.
Gebruik: .venv/bin/python demo/eigen-kaartlagen/maak_mockups.py  -> demo/eigen-kaartlagen/0*.png
Achtergrond: _basis.png (schermafbeelding van de echte kaart, nieuwe huisstijl). Alle gegevens zijn verzonnen voorbeelden."""
import os
from playwright.sync_api import sync_playwright

D = os.path.dirname(os.path.abspath(__file__))
FONTS = os.path.join(D, '..', '..', 'src', 'fonts')

IC = {  # eenvoudige pictogrammen (24x24, lijn)
 'school':'<path d="M3 9l9-5 9 5-9 5z"/><path d="M7 11v5c3 2 7 2 10 0v-5"/>',
 'zorg':'<path d="M12 20s-7-4.5-7-10a4 4 0 017-2.5A4 4 0 0119 10c0 5.5-7 10-7 10z"/>',
 'huis':'<path d="M4 11l8-7 8 7v9H4z"/><path d="M10 20v-6h4v6"/>',
 'bouw':'<path d="M4 20h16M7 20V5h10M7 5l10 4M17 5v5"/><path d="M15 10h4v3h-4z"/>',
 'ster':'<path d="M12 3l2.6 5.6 6 .6-4.5 4 1.3 6-5.4-3.1L6.6 19l1.3-6-4.5-4 6-.6z"/>',
 'vlag':'<path d="M5 21V4M5 4h12l-2 4 2 4H5"/>',
 'info':'<circle cx="12" cy="12" r="9"/><path d="M12 11v6M12 7.5v.5"/>',
 'boom':'<path d="M12 21v-6"/><path d="M12 3c4 0 6 3 6 6s-3 6-6 6-6-3-6-6 2-6 6-6z"/>',
 'fiets':'<circle cx="6" cy="16" r="3"/><circle cx="18" cy="16" r="3"/><path d="M6 16l4-7h5l3 7M10 9l2 7"/>',
 'let':'<path d="M12 3l10 18H2z"/><path d="M12 10v5M12 17.5v.5"/>',
 'camera':'<path d="M4 8h4l2-3h4l2 3h4v11H4z"/><circle cx="12" cy="13" r="3"/>',
 'energie':'<path d="M13 2L4 14h7l-1 8 9-12h-7z"/>',
 'water':'<path d="M12 3s6 7 6 11a6 6 0 01-12 0c0-4 6-11 6-11z"/>',
 'bus':'<rect x="5" y="4" width="14" height="13" rx="2"/><path d="M5 11h14M8 20v-3M16 20v-3"/>',
 'pin':'<path d="M12 21s-7-6-7-11a7 7 0 0114 0c0 5-7 11-7 11z"/><circle cx="12" cy="10" r="2.5"/>',
 'lijn':'<path d="M4 18l5-7 5 4 6-9"/>',
 'vlak':'<path d="M5 7l7-3 7 4-2 10-9 1z"/>',
 'tekst':'<path d="M5 6h14M12 6v13"/>',
 'upload':'<path d="M12 16V4M7 9l5-5 5 5"/><path d="M5 16v4h14v-4"/>',
 'oog':'<path d="M2 12s4-7 10-7 10 7 10 7-4 7-10 7S2 12 2 12z"/><circle cx="12" cy="12" r="3"/>',
 'slot':'<rect x="5" y="11" width="14" height="10" rx="2"/><path d="M8 11V8a4 4 0 018 0v3"/>',
 'mensen':'<circle cx="9" cy="8" r="3"/><path d="M3 20c0-3 3-5 6-5s6 2 6 5"/><circle cx="17" cy="9" r="2.5"/><path d="M15 15c3 0 6 1.5 6 4.5"/>',
 'wereld':'<circle cx="12" cy="12" r="9"/><path d="M3 12h18M12 3c3 3 3 15 0 18M12 3c-3 3-3 15 0 18"/>',
 'link':'<path d="M10 14a4 4 0 006 0l3-3a4 4 0 00-6-6l-1 1"/><path d="M14 10a4 4 0 00-6 0l-3 3a4 4 0 006 6l1-1"/>',
 'lagen':'<path d="M12 3l9 5-9 5-9-5z"/><path d="M3 13l9 5 9-5"/>',
 'plus':'<path d="M12 5v14M5 12h14"/>',
 'klok':'<circle cx="12" cy="12" r="9"/><path d="M12 7v5l3 2"/>',
}
def ic(n, c='currentColor', w=1.9, s=18):
    return f'<svg viewBox="0 0 24 24" width="{s}" height="{s}" fill="none" stroke="{c}" stroke-width="{w}" stroke-linecap="round" stroke-linejoin="round">{IC[n]}</svg>'
def pin(x, y, kleur, icoon, groot=False, label=None):
    s = 42 if groot else 34
    lab = f'<span class="pinlab">{label}</span>' if label else ''
    return f'<div class="pin" style="left:{x}px;top:{y}px;--c:{kleur};--s:{s}px"><span class="kop">{ic(icoon,"#fff",2.1,s*0.5)}</span>{lab}</div>'
def bel(x, y, r, kleur, txt=''):
    return f'<div class="bel" style="left:{x-r}px;top:{y-r}px;width:{2*r}px;height:{2*r}px;--c:{kleur}">{txt}</div>'

RAIL = [('Thema\'s','<path d="M4 6h16M4 12h16M4 18h10"/>'),('Lagen',IC['lagen']),('Mijn lagen',IC['pin']),('Gemeenten','<path d="M4 20V9l5-3v14M9 20V4l7 4v12M16 20v-8l4 2v6M3 20h18"/>'),
        ('Tabel','<rect x="3" y="5" width="18" height="14" rx="1.5"/><path d="M3 10h18M3 15h18M9 5v14"/>'),('Vergelijk','<rect x="3" y="5" width="7" height="14" rx="1"/><rect x="14" y="5" width="7" height="14" rx="1"/>'),
        ('Welvaart','<path d="M10 4a2 2 0 014 0v9.5a4 4 0 11-4 0z"/><path d="M12 9v7"/>'),('Verhalen','<path d="M4 5.5C6.5 4 9.5 4 12 6c2.5-2 5.5-2 8-.5V19c-2.5-1.5-5.5-1.5-8 .5-2.5-2-5.5-2-8-.5z"/><path d="M12 6v13.5"/>'),
        ('3D','<path d="M12 3l8 4.5v9L12 21l-8-4.5v-9z"/>'),('Tekenen','<path d="M4 20l4-1L19 8l-3-3L5 16z"/>'),('Delen','<path d="M12 3v12M7 8l5-5 5 5"/><path d="M5 14v6h14v-6"/>')]
def rail(actief='Mijn lagen'):
    knoppen = ''.join(f'<div class="rk{" aan" if n==actief else ""}{" nieuw" if n=="Mijn lagen" else ""}"><svg viewBox="0 0 24 24">{p}</svg>{n}</div>' for n, p in RAIL)
    return f'<nav class="rail"><div class="logo">{LOGO}</div><div class="naam">REGIOKAART</div>{knoppen}<div class="vul"></div><div class="rk"><svg viewBox="0 0 24 24"><circle cx="12" cy="12" r="9"/><path d="M12 11v6M12 7.5v.5"/></svg>Info</div></nav>'
LOGO = '<svg viewBox="0 0 40 40" width="40" height="40"><path d="M8 14l6-6 8 2 6-4 6 6-2 8 4 6-6 6-8-2-6 6-6-4 2-8-6-4z" fill="#8a2486"/><path d="M14 8l4 12 10 2M8 22l10-2 4 12" stroke="#fff" stroke-width="1" fill="none" opacity=".6"/></svg>'
KLEUREN = ['#5b0065','#ed56c2','#fc7c00','#e0607e','#6b8fd6','#4fae9f','#e0a040','#1d1d1b']

CSS = f'''
@font-face{{font-family:Barlow;font-weight:400;src:url({FONTS}/Barlow-400.woff2)}}
@font-face{{font-family:Barlow;font-weight:500;src:url({FONTS}/Barlow-500.woff2)}}
@font-face{{font-family:Barlow;font-weight:600;src:url({FONTS}/Barlow-600.woff2)}}
@font-face{{font-family:"Barlow Semi Condensed";font-weight:600;src:url({FONTS}/BarlowSemiCondensed-600.woff2)}}
@font-face{{font-family:"Barlow Semi Condensed";font-weight:700;src:url({FONTS}/BarlowSemiCondensed-700.woff2)}}
:root{{--accent:#5b0065;--magenta:#ed56c2;--orange:#fc7c00;--ink:#2a1f2d;--ink2:#4d4250;--muted:#857a89;--line:#ece4ea;--soft:#f7f3f6;--acs:#f3e6f1}}
*{{box-sizing:border-box}} body{{margin:0;width:1440px;height:900px;overflow:hidden;font:14px/1.4 Barlow,sans-serif;color:var(--ink);background:url({D}/_basis.png) 0 0/1440px 900px}}
.rail{{position:absolute;left:0;top:0;bottom:0;width:72px;background:#fff;border-right:1px solid var(--line);display:flex;flex-direction:column;align-items:center;padding:10px 0 8px;gap:1px;z-index:5}}
.rail .naam{{font:700 11px "Barlow Semi Condensed";letter-spacing:.04em;color:var(--accent);margin:-2px 0 8px}}
.rk{{width:64px;padding:6px 2px;border-radius:10px;display:flex;flex-direction:column;align-items:center;gap:2px;font:600 10.5px/1.15 Barlow;color:var(--muted);text-align:center;position:relative}}
.rk svg{{width:21px;height:21px;fill:none;stroke:currentColor;stroke-width:1.8;stroke-linecap:round;stroke-linejoin:round}}
.rk.aan{{background:var(--acs);color:var(--accent)}} .rk.nieuw::after{{content:"";position:absolute;top:5px;right:15px;width:8px;height:8px;border-radius:50%;background:var(--magenta);box-shadow:0 0 0 2px #fff}}
.vul{{flex:1}}
.paneel{{position:absolute;left:72px;top:0;bottom:0;width:360px;background:#fff;box-shadow:4px 0 18px rgba(40,0,50,.08);z-index:4;display:flex;flex-direction:column}}
.ph{{display:flex;align-items:center;justify-content:space-between;padding:18px 20px 10px}} .ph h2{{margin:0;font:700 22px "Barlow Semi Condensed";color:var(--accent)}}
.x{{color:var(--muted);font-size:20px}}
.tabs{{display:flex;gap:4px;margin:0 20px 12px;background:var(--soft);border-radius:18px;padding:3px}} .tabs span{{flex:1;text-align:center;font:600 12.5px Barlow;color:var(--accent);padding:6px 4px;border-radius:15px}} .tabs span.aan{{background:var(--accent);color:#fff}}
.pinh{{padding:0 20px;overflow:hidden}}
.knop{{display:inline-flex;align-items:center;gap:7px;font:600 13.5px Barlow;border-radius:10px;padding:9px 14px;background:var(--accent);color:#fff}}
.knop.licht{{background:#fff;color:var(--accent);box-shadow:inset 0 0 0 1.5px var(--accent)}} .knop.zacht{{background:var(--acs);color:var(--accent)}}
.laag{{border:1px solid var(--line);border-radius:12px;padding:12px 14px;margin-bottom:10px;display:grid;grid-template-columns:auto 1fr auto;gap:2px 11px;align-items:center}}
.laag.aan{{border-color:var(--accent);box-shadow:0 0 0 1px var(--accent)}}
.lic{{grid-row:1/span 2;width:38px;height:38px;border-radius:10px;display:grid;place-items:center;color:#fff}}
.lt{{font:600 14px Barlow;color:var(--ink)}} .ld{{font-size:12px;color:var(--muted);display:flex;gap:8px;align-items:center}}
.chip{{display:inline-flex;align-items:center;gap:4px;font:600 10.5px Barlow;letter-spacing:.03em;border-radius:8px;padding:1px 7px}}
.c-prive{{background:#efe9ee;color:#6c5f6f}} .c-team{{background:#e5eefb;color:#2f5fb3}} .c-open{{background:#e3f4ec;color:#23794d}} .c-wacht{{background:#fff1dc;color:#a8650b}}
.sub{{font:600 11px Barlow;letter-spacing:.1em;text-transform:uppercase;color:var(--muted);margin:16px 0 8px}}
.pin{{position:absolute;width:var(--s);height:calc(var(--s)*1.25);transform:translate(-50%,-100%);z-index:3}}
.pin .kop{{position:absolute;left:0;top:0;width:var(--s);height:var(--s);border-radius:50% 50% 50% 0;transform:rotate(-45deg);background:var(--c);box-shadow:0 3px 8px rgba(30,0,40,.35);border:2.5px solid #fff;display:grid;place-items:center}}
.pin .kop svg{{transform:rotate(45deg)}}
.pinlab{{position:absolute;left:calc(var(--s) + 4px);top:4px;white-space:nowrap;font:600 12px Barlow;color:var(--ink);background:#fff;border-radius:7px;padding:2px 7px;box-shadow:0 1px 4px rgba(0,0,0,.18)}}
.bel{{position:absolute;border-radius:50%;background:color-mix(in srgb,var(--c) 70%,transparent);border:2px solid #fff;box-shadow:0 2px 6px rgba(30,0,40,.25);display:grid;place-items:center;font:700 13px Barlow;color:#fff;z-index:3}}
.kaart{{position:absolute;background:#fff;border-radius:14px;box-shadow:0 8px 28px rgba(40,0,50,.2);z-index:6}}
.leg{{position:absolute;right:16px;bottom:24px;width:250px;padding:12px 16px}} .leg h4{{margin:0 0 8px;font:700 15px "Barlow Semi Condensed";color:var(--accent)}}
.lr{{display:flex;align-items:center;gap:9px;padding:2.5px 0;font-size:12.5px}} .lr i{{width:14px;height:14px;border-radius:50%;flex:none}}
.veld{{margin-bottom:10px}} .veld label{{display:block;font:600 12px Barlow;color:var(--ink2);margin-bottom:4px}}
.inp{{border:1.5px solid #ddd2da;border-radius:9px;padding:8px 10px;font-size:13.5px;color:var(--ink);background:#fff}} .inp.focus{{border-color:var(--accent);box-shadow:0 0 0 3px #f3e0f0}}
.icraster{{display:grid;grid-template-columns:repeat(8,1fr);gap:5px}} .icraster span{{height:32px;border-radius:8px;display:grid;place-items:center;color:var(--ink2);background:var(--soft)}} .icraster span.aan{{background:var(--accent);color:#fff}}
.kleuren{{display:flex;gap:7px}} .kleuren i{{width:24px;height:24px;border-radius:50%;border:2px solid #fff;box-shadow:0 0 0 1px #ddd}} .kleuren i.aan{{box-shadow:0 0 0 2.5px var(--accent)}}
.balk{{position:absolute;left:50%;top:14px;transform:translateX(-50%);display:flex;align-items:center;gap:6px;background:#fff;border-radius:14px;box-shadow:0 4px 18px rgba(40,0,50,.16);padding:7px 9px;z-index:6}}
.balk .tk{{display:flex;flex-direction:column;align-items:center;gap:1px;font:600 10.5px Barlow;color:var(--muted);padding:5px 9px;border-radius:9px;min-width:48px}} .balk .tk.aan{{background:var(--accent);color:#fff}}
.balk .sep{{width:1px;align-self:stretch;background:var(--line);margin:2px 4px}}
.demo{{position:absolute;left:84px;bottom:12px;z-index:9;font:700 11px Barlow;letter-spacing:.12em;text-transform:uppercase;color:#fff;background:var(--magenta);border-radius:8px;padding:4px 10px}}
.titelband{{position:absolute;right:16px;top:14px;z-index:9;background:var(--accent);color:#fff;border-radius:12px;padding:10px 14px;max-width:420px}} .titelband b{{display:block;font:700 18px "Barlow Semi Condensed"}} .titelband span{{font-size:12.5px;color:#f1d4ec}}
.dim{{position:absolute;inset:0;background:rgba(40,10,45,.38);z-index:7}}
table{{border-collapse:collapse;width:100%;font-size:12.5px}} th{{text-align:left;font:600 11.5px Barlow;color:var(--muted);padding:6px 8px;border-bottom:1px solid var(--line)}} td{{padding:6px 8px;border-bottom:1px solid #f3eef2}}
.koppel{{display:inline-block;font:600 10.5px Barlow;border-radius:6px;padding:2px 6px;background:var(--acs);color:var(--accent)}}
.stap{{display:flex;gap:8px;align-items:center;font:600 12.5px Barlow;color:var(--muted)}} .stap b{{width:22px;height:22px;border-radius:50%;display:grid;place-items:center;background:#eee;color:var(--muted);font-size:12px}} .stap.aan{{color:var(--accent)}} .stap.aan b{{background:var(--accent);color:#fff}} .stap.klaar b{{background:#4fae9f;color:#fff}}
.opt{{border:1.5px solid var(--line);border-radius:11px;padding:10px 12px;display:flex;gap:11px;align-items:flex-start;margin-bottom:8px}} .opt.aan{{border-color:var(--accent);background:#fcf6fb}}
.radio{{width:18px;height:18px;border-radius:50%;border:2px solid #cbbfc8;flex:none;margin-top:2px}} .opt.aan .radio{{border:5.5px solid var(--accent)}}
.ot{{font:600 13.5px Barlow}} .od{{font-size:12px;color:var(--muted)}}
.av{{width:30px;height:30px;border-radius:50%;display:grid;place-items:center;font:700 12px Barlow;color:#fff}}
'''

def pagina(inhoud):
    return f'<!doctype html><html><head><meta charset="utf-8"><style>{CSS}</style></head><body>{rail()}{inhoud}<div class="demo">Ontwerp · voorbeeldgegevens</div></body></html>'

P = {'station': (733, 405), 'markt': (774, 472), 'westergouwe': (562, 619), 'goverwelle': (992, 343), 'bloemendaal': (708, 264), 'korteakkeren': (867, 315),
     'plaswijck': (632, 241), 'kortehaarlem': (874, 517), 'binnenstad2': (736, 444), 'stolwijkersluis': (930, 557), 'achterwillens': (916, 377), 'oost': (978, 467)}
ST = {'idee': '#e0a040', 'plan': '#6b8fd6', 'uitvoering': '#ed56c2', 'klaar': '#4fae9f'}

# 1 ---------------------------------------------------------------- Mijn kaartlagen
pins1 = ''.join([pin(*P['station'], ST['uitvoering'], 'bouw', True), pin(*P['westergouwe'], ST['uitvoering'], 'huis'), pin(*P['plaswijck'], ST['plan'], 'energie'),
                 pin(*P['goverwelle'], ST['plan'], 'huis'), pin(*P['kortehaarlem'], ST['idee'], 'boom'), pin(*P['stolwijkersluis'], ST['klaar'], 'fiets'),
                 pin(*P['bloemendaal'], ST['idee'], 'school'), pin(*P['achterwillens'], ST['plan'], 'water'), pin(*P['oost'], ST['klaar'], 'zorg')])
s1 = f'''<div class="paneel"><div class="ph"><h2>Mijn kaartlagen</h2><span class="x">✕</span></div>
<div class="tabs"><span class="aan">Mijn lagen</span><span>Gedeeld met mij</span><span>Van de regio</span></div>
<div class="pinh">
 <div style="display:flex;gap:8px;margin-bottom:14px"><span class="knop">{ic('plus','#fff')}Nieuwe kaartlaag</span><span class="knop licht">{ic('upload','#5b0065')}Bestand inlezen</span></div>
 <div class="laag aan"><span class="lic" style="background:#5b0065">{ic('vlag','#fff',2,20)}</span><span class="lt">Regionale projecten Ruimte &amp; Wonen</span>{ic('oog','#5b0065')}<span class="ld">9 punten · <span class="chip c-team">{ic('mensen','#2f5fb3',2,11)} team</span> · gisteren</span></div>
 <div class="laag"><span class="lic" style="background:#ed56c2">{ic('camera','#fff',2,20)}</span><span class="lt">Excursie gemeenteraad 14 maart</span>{ic('oog','#c9bcc6')}<span class="ld">6 punten · 1 route · <span class="chip c-prive">{ic('slot','#6c5f6f',2,11)} alleen ik</span></span></div>
 <div class="laag"><span class="lic" style="background:#6b8fd6">{ic('water','#fff',2,20)}</span><span class="lt">Meldingen wateroverlast 2026</span>{ic('oog','#c9bcc6')}<span class="ld">34 punten · <span class="chip c-wacht">{ic('klok','#a8650b',2,11)} wacht op controle</span></span></div>
 <div class="laag"><span class="lic" style="background:#4fae9f">{ic('boom','#fff',2,20)}</span><span class="lt">Groene schoolpleinen</span>{ic('oog','#c9bcc6')}<span class="ld">17 punten · <span class="chip c-open">{ic('wereld','#23794d',2,11)} openbaar</span></span></div>
 <div class="sub">Begin met een sjabloon</div>
 <div style="display:grid;grid-template-columns:1fr 1fr;gap:8px">
  <div class="laag" style="grid-template-columns:auto 1fr;margin:0">{ic('vlag','#5b0065',2,20)}<span class="lt" style="font-size:12.5px">Projectenkaart</span></div>
  <div class="laag" style="grid-template-columns:auto 1fr;margin:0">{ic('camera','#5b0065',2,20)}<span class="lt" style="font-size:12.5px">Excursie of route</span></div>
  <div class="laag" style="grid-template-columns:auto 1fr;margin:0">{ic('let','#5b0065',2,20)}<span class="lt" style="font-size:12.5px">Meldingen ophalen</span></div>
  <div class="laag" style="grid-template-columns:auto 1fr;margin:0">{ic('ster','#5b0065',2,20)}<span class="lt" style="font-size:12.5px">Lege laag</span></div>
 </div>
</div></div>
{pins1}
<div class="kaart leg"><h4>Regionale projecten</h4>{''.join(f'<div class="lr"><i style="background:{c}"></i>{n}</div>' for n,c in [('idee','#e0a040'),('in voorbereiding','#6b8fd6'),('in uitvoering','#ed56c2'),('klaar','#4fae9f')])}<div style="font-size:11px;color:var(--muted);margin-top:6px;padding-top:6px;border-top:1px solid var(--line)">Eigen kaartlaag van team Ruimte &amp; Wonen</div></div>
<div class="titelband" style="right:auto;left:452px;top:auto;bottom:44px"><b>1 · Mijn kaartlagen</b><span>Eigen lagen naast de lagen van de regio. Aan- en uitzetten zoals elke andere laag.</span></div>'''

# 2 ---------------------------------------------------------------- Stip toevoegen
iclist = ['vlag','huis','bouw','school','zorg','boom','fiets','bus','energie','water','let','info','camera','ster','pin','mensen']
s2 = f'''<div class="balk"><span style="font:600 12.5px Barlow;color:var(--ink2);padding:0 8px 0 4px">Je bewerkt:<br><b style="color:var(--accent)">Excursie gemeenteraad</b></span><span class="sep"></span>
 <span class="tk aan">{ic('pin','#fff',2,20)}Stip</span><span class="tk">{ic('lijn','#857a89',2,20)}Route</span><span class="tk">{ic('vlak','#857a89',2,20)}Gebied</span><span class="tk">{ic('tekst','#857a89',2,20)}Tekst</span><span class="tk">{ic('camera','#857a89',2,20)}Foto</span><span class="sep"></span><span class="knop" style="padding:8px 12px">Klaar</span></div>
{pin(*P['station'], '#ed56c2', 'camera', False, '1 · Station')}{pin(*P['markt'], '#ed56c2', 'camera', False, '2 · Markt en Stadhuis')}{pin(*P['kortehaarlem'], '#ed56c2', 'camera', False, '3 · Kort Haarlem')}
<svg style="position:absolute;left:0;top:0;z-index:2" width="1440" height="900"><path d="M733 405 L774 472 L874 517 L930 557" fill="none" stroke="#ed56c2" stroke-width="4" stroke-dasharray="2 8" stroke-linecap="round"/></svg>
{pin(1000, 600, '#5b0065', 'boom', True)}
<div style="position:absolute;left:986px;top:592px;width:28px;height:28px;border:2px dashed #5b0065;border-radius:50%;z-index:2"></div>
<div class="kaart" style="left:1035px;top:300px;width:380px;padding:18px 20px">
 <div style="display:flex;justify-content:space-between;align-items:center;margin-bottom:10px"><b style="font:700 18px 'Barlow Semi Condensed';color:var(--accent)">Nieuwe stip</b><span class="x">✕</span></div>
 <div class="veld"><label>Titel</label><div class="inp focus">4 · Polder Stolwijkersluis: proef onderwaterdrainage|</div></div>
 <div class="veld"><label>Toelichting</label><div class="inp" style="height:56px;color:var(--muted)">Wat wil je vertellen bij deze plek?</div></div>
 <div class="veld"><label>Icoon</label><div class="icraster">{''.join(f'<span class="{"aan" if n=="boom" else ""}">{ic(n,"currentColor",1.9,17)}</span>' for n in iclist)}</div></div>
 <div class="veld"><label>Kleur</label><div class="kleuren">{''.join(f'<i style="background:{c}" class="{"aan" if c=="#5b0065" else ""}"></i>' for c in KLEUREN)}</div></div>
 <div style="display:flex;gap:8px;margin:12px 0 14px"><span class="knop zacht">{ic('camera','#5b0065',2,16)}Foto</span><span class="knop zacht">{ic('link','#5b0065',2,16)}Link</span><span class="knop zacht">{ic('info','#5b0065',2,16)}Extra veld</span></div>
 <div style="display:flex;justify-content:space-between;align-items:center"><span style="font-size:12px;color:var(--muted)">Locatie: klik op de kaart of zoek een adres</span><span class="knop">Opslaan</span></div>
</div>
<div class="titelband" style="right:auto;left:90px;top:auto;bottom:44px"><b>2 · Stippen, routes en gebieden toevoegen</b><span>Kies een gereedschap en klik op de kaart. Icoon en kleur uit de huisstijl, met tekst, foto of link.</span></div>'''

# 3 ---------------------------------------------------------------- Data inlezen
bellen = ''.join(bel(x, y, r, c, t) for x, y, r, c, t in [(*P['westergouwe'], 30, '#5b0065', '650'), (*P['goverwelle'], 16, '#5b0065', ''), (*P['plaswijck'], 22, '#ed56c2', ''), (*P['station'], 26, '#ed56c2', '420'),
     (*P['kortehaarlem'], 14, '#6b8fd6', ''), (*P['bloemendaal'], 12, '#6b8fd6', ''), (300, 160, 24, '#5b0065', ''), (470, 740, 20, '#ed56c2', ''), (1210, 600, 12, '#6b8fd6', '')])
rows = [('Westergouwe fase 4','Burgemeester Jamessingel 2','Gouda','Nieuwbouw','650'),('Spoorzone','Burgemeester Jamessingel 1','Gouda','Transformatie','420'),('Plaswijck Kern','Goudsewagenstraat 10','Gouda','Transformatie','180'),
        ('Triangel zuid','Henegouwerplas 1','Waddinxveen','Nieuwbouw','300'),('Moordrecht Noord','Kerklaan 40','Moordrecht','Nieuwbouw','210'),('De Korte Akkeren','Graaf Florisweg 1','Gouda','Herstructurering','95')]
s3 = f'''{bellen}<div class="dim"></div>
<div class="kaart" style="left:250px;top:90px;width:940px;padding:24px 28px;z-index:8">
 <div style="display:flex;justify-content:space-between;align-items:center"><b style="font:700 24px 'Barlow Semi Condensed';color:var(--accent)">Bestand inlezen: woningbouwlijst-2026.xlsx</b><span class="x">✕</span></div>
 <div style="display:flex;gap:26px;margin:14px 0 18px"><span class="stap klaar"><b>✓</b>Bestand</span><span class="stap aan"><b>2</b>Kolommen koppelen</span><span class="stap"><b>3</b>Stijl</span><span class="stap"><b>4</b>Opslaan</span></div>
 <div style="display:grid;grid-template-columns:1.6fr 1fr;gap:24px">
  <div><table><tr><th>Projectnaam <span class="koppel">naam</span></th><th>Adres <span class="koppel">locatie</span></th><th>Plaats <span class="koppel">locatie</span></th><th>Soort <span class="koppel">kleur</span></th><th>Woningen <span class="koppel">grootte</span></th></tr>
   {''.join(f'<tr><td>{a}</td><td>{b}</td><td>{c}</td><td>{d}</td><td style="text-align:right">{e}</td></tr>' for a,b,c,d,e in rows)}
   <tr><td colspan="5" style="color:var(--muted);font-size:12px">… en nog 34 rijen</td></tr></table></div>
  <div>
   <div class="veld"><label>Waar ligt elk punt?</label><div class="inp">Adres + Plaats <span style="color:var(--muted)">(opzoeken bij PDOK)</span></div></div>
   <div style="font-size:12.5px;background:#e3f4ec;color:#23794d;border-radius:9px;padding:8px 10px;margin:-2px 0 10px">✓ 38 van 40 adressen gevonden · <u>2 zelf aanwijzen</u></div>
   <div class="veld"><label>Naam bij het punt</label><div class="inp">Projectnaam</div></div>
   <div class="veld"><label>Kleur volgens</label><div class="inp">Soort (3 waarden)</div></div>
   <div class="veld"><label>Grootte volgens</label><div class="inp">Woningen (95 – 650)</div></div>
   <div style="font-size:12px;color:var(--muted);margin-top:6px">Werkt met Excel, CSV, GeoJSON en KML. Ook coördinaten of buurtcodes kunnen.</div>
  </div></div>
 <div style="display:flex;justify-content:flex-end;gap:8px;margin-top:18px"><span class="knop licht">Terug</span><span class="knop">Volgende: stijl kiezen</span></div>
</div>
<div class="titelband" style="z-index:9;right:auto;left:250px;top:auto;bottom:40px"><b>3 · Een lijst uit Excel inlezen</b><span>Adressen worden automatisch op de kaart gezet. Kolommen bepalen naam, kleur en grootte.</span></div>'''

# 4 ---------------------------------------------------------------- Stijl en legenda
s4bellen = ''.join(bel(x, y, r, c, t) for x, y, r, c, t in [(*P['westergouwe'], 34, '#5b0065', '650'), (*P['goverwelle'], 18, '#5b0065', '140'), (*P['plaswijck'], 24, '#ed56c2', '180'), (*P['station'], 30, '#ed56c2', '420'),
     (*P['kortehaarlem'], 15, '#6b8fd6', '95'), (*P['bloemendaal'], 14, '#6b8fd6', '80'), (300, 160, 27, '#5b0065', '300'), (470, 740, 24, '#ed56c2', '210')])
s4 = f'''{s4bellen}
<div class="kaart" style="right:16px;top:14px;width:360px;padding:18px 20px;bottom:14px">
 <b style="font:700 20px 'Barlow Semi Condensed';color:var(--accent)">Stijl: Woningbouw 2026</b>
 <div class="sub" style="margin-top:12px">Hoe tonen</div>
 <div style="display:grid;grid-template-columns:repeat(3,1fr);gap:8px">
  {''.join(f'<div class="opt{" aan" if a else ""}" style="flex-direction:column;align-items:center;margin:0;padding:10px 6px;text-align:center"><span style="height:34px;display:grid;place-items:center">{v}</span><span class="ot" style="font-size:12px">{n}</span></div>' for n,v,a in [
    ('Pin met icoon', '<span style="width:20px;height:20px;border-radius:50% 50% 50% 0;transform:rotate(-45deg);background:#5b0065;display:block"></span>', False),
    ('Stip', '<span style="width:12px;height:12px;border-radius:50%;background:#5b0065;display:block"></span>', False),
    ('Bel naar waarde', '<span style="display:flex;align-items:flex-end;gap:3px"><i style="width:10px;height:10px;border-radius:50%;background:#5b0065b0;display:block"></i><i style="width:18px;height:18px;border-radius:50%;background:#5b0065b0;display:block"></i><i style="width:26px;height:26px;border-radius:50%;background:#5b0065b0;display:block"></i></span>', True),
    ('Groepjes', '<span style="width:30px;height:30px;border-radius:50%;background:#ed56c2;color:#fff;display:grid;place-items:center;font:700 12px Barlow">12</span>', False),
    ('Hittekaart', '<span style="width:44px;height:26px;border-radius:13px;background:radial-gradient(#fc7c00,#ed56c2 45%,transparent 70%);display:block"></span>', False),
    ('Per buurt', '<span style="display:grid;grid-template-columns:repeat(3,10px);gap:2px">'+''.join(f'<i style="width:10px;height:10px;background:{c};display:block"></i>' for c in ['#f1d4ec','#bb55ae','#5b0065','#d995ce','#8a2486','#f1d4ec'])+'</span>', False)])}
 </div>
 <div class="sub">Kleur volgens soort</div>
 {''.join(f'<div class="lr" style="justify-content:space-between"><span style="display:flex;gap:9px;align-items:center"><i style="background:{c}"></i>{n}</span><span style="color:var(--muted);font-size:12px">{k}</span></div>' for n,c,k in [('Nieuwbouw','#5b0065','19'),('Transformatie','#ed56c2','13'),('Herstructurering','#6b8fd6','8')])}
 <div class="sub">Grootte volgens woningen</div>
 <div style="display:flex;align-items:flex-end;gap:16px;font-size:12px;color:var(--ink2)"><span style="text-align:center"><i style="display:block;width:16px;height:16px;border-radius:50%;background:#5b0065b0;margin:0 auto 3px"></i>100</span><span style="text-align:center"><i style="display:block;width:30px;height:30px;border-radius:50%;background:#5b0065b0;margin:0 auto 3px"></i>300</span><span style="text-align:center"><i style="display:block;width:46px;height:46px;border-radius:50%;background:#5b0065b0;margin:0 auto 3px"></i>650</span></div>
 <div class="sub">Opties</div>
 <div class="lr">☑ Getal in de bel tonen</div><div class="lr">☑ Naam tonen vanaf wijkniveau</div><div class="lr">☐ Combineren met thema ‘Netcongestie’</div>
 <div style="font-size:12px;color:var(--muted);margin-top:10px">De legenda maakt zichzelf en komt mee in PDF, PNG en de kaart voor een nota.</div>
</div>
<div class="titelband" style="right:auto;left:90px;top:auto;bottom:44px"><b>4 · Stijl kiezen, legenda vanzelf</b><span>Pins, stippen, bellen naar waarde, groepjes of een hittekaart, in de kleuren van de regio.</span></div>'''

# 5 ---------------------------------------------------------------- Delen
s5 = f'''{pins1}<div class="dim"></div>
<div class="kaart" style="left:390px;top:80px;width:660px;padding:24px 28px;z-index:8">
 <div style="display:flex;justify-content:space-between;align-items:center"><b style="font:700 24px 'Barlow Semi Condensed';color:var(--accent)">Delen: Regionale projecten Ruimte &amp; Wonen</b><span class="x">✕</span></div>
 <div class="sub">Wie mag deze kaartlaag zien?</div>
 <div class="opt"><span class="radio"></span><div><div class="ot">Alleen ik</div><div class="od">Voor je eigen werk of een concept.</div></div></div>
 <div class="opt aan"><span class="radio"></span><div><div class="ot">Mijn team: Programma Ruimte &amp; Wonen</div><div class="od">Iedereen in het team ziet de laag onder ‘Gedeeld met mij’. Alleen met een regio-account.</div></div></div>
 <div class="opt"><span class="radio"></span><div><div class="ot">Iedereen met de link</div><div class="od">Handig voor een overleg met een gemeente of een partner. Je kunt de link altijd intrekken.</div></div></div>
 <div class="opt"><span class="radio"></span><div><div class="ot">Openbaar op de regiokaart</div><div class="od">Na controle door de regio (geen persoonsgegevens, bronnen kloppen). Daarna voor iedereen zichtbaar.</div></div></div>
 <div class="sub">Wie mag bewerken?</div>
 {''.join(f'<div style="display:flex;align-items:center;gap:10px;padding:6px 0;border-bottom:1px solid #f3eef2"><span class="av" style="background:{c}">{i}</span><span style="flex:1">{n}</span><span class="chip {k}">{r}</span></div>' for i,c,n,k,r in [('JIJ','#5b0065','Jij (eigenaar)','c-team','eigenaar'),('C1','#ed56c2','Collega gemeente Gouda','c-team','bewerken'),('C2','#6b8fd6','Collega gemeente Zuidplas','c-prive','bekijken')])}
 <div style="display:flex;gap:8px;margin-top:16px;flex-wrap:wrap"><span class="knop zacht">{ic('link','#5b0065',2,16)}Link kopiëren</span><span class="knop zacht">Insluiten op website</span><span class="knop zacht">Downloaden (GeoJSON, CSV, KML)</span><span class="knop zacht">{ic('klok','#5b0065',2,16)}Versies</span></div>
</div>
<div class="titelband" style="z-index:9;right:auto;left:390px;top:auto;bottom:40px"><b>5 · Delen en samenwerken</b><span>Van privé tot openbaar, met rollen en versies. Openbaar pas na controle door de regio.</span></div>'''

# 6 ---------------------------------------------------------------- Kennisbank: projectkaart
s6 = f'''{pins1}
<div style="position:absolute;left:{P['station'][0]-30}px;top:{P['station'][1]-62}px;width:60px;height:60px;border-radius:50%;box-shadow:0 0 0 6px #ed56c255;z-index:2"></div>
<div class="kaart" style="left:770px;top:70px;width:420px;overflow:hidden">
 <div style="height:130px;background:linear-gradient(120deg,#8a2486,#ed56c2 60%,#fc7c00);display:flex;align-items:flex-end;padding:14px 18px;color:#fff"><div><span class="chip" style="background:#ffffff33;color:#fff">IN UITVOERING</span><div style="font:700 24px/1.1 'Barlow Semi Condensed';margin-top:6px">Stationsgebied (voorbeeld)</div></div></div>
 <div style="padding:14px 18px 18px">
  <div style="display:grid;grid-template-columns:1fr 1fr;gap:8px 14px;font-size:13px;margin-bottom:12px">
   <div><span style="color:var(--muted);font-size:11.5px;display:block">Programma</span>Ruimte &amp; Wonen</div><div><span style="color:var(--muted);font-size:11.5px;display:block">Fase</span>Uitvoering 2026–2029</div>
   <div><span style="color:var(--muted);font-size:11.5px;display:block">Gemeente</span>Gouda</div><div><span style="color:var(--muted);font-size:11.5px;display:block">Woningen</span>± 400 (voorbeeld)</div></div>
  <p style="margin:0 0 12px;color:var(--ink2);font-size:13.5px">Korte omschrijving van het project, met de regionale afspraken die erbij horen. Dit vult het team zelf in.</p>
  <div class="sub" style="margin:8px 0 6px">Op de kaart erbij</div>
  <div style="display:flex;gap:6px;flex-wrap:wrap"><span class="chip c-wacht" style="font-size:11.5px">Netcongestie: wachtrij</span><span class="chip c-team" style="font-size:11.5px">Bodemdaling: 3 mm/jaar</span><span class="chip c-open" style="font-size:11.5px">Bus 4× per uur</span></div>
  <div class="sub" style="margin:14px 0 6px">Documenten</div>
  <div style="font-size:13px;line-height:1.7;color:var(--accent)"><u>Bestuurlijke afspraken (PDF)</u><br><u>Raadsvoorstel</u></div>
  <div style="margin-top:12px;padding:10px 12px;background:var(--soft);border-radius:10px;font-size:12.5px;display:flex;gap:10px;align-items:center">{ic('slot','#857a89',2,16)}<span><b>Contactpersoon</b> · alleen zichtbaar voor ingelogde collega’s</span></div>
 </div></div>
<div class="titelband" style="right:auto;left:90px;top:auto;bottom:44px"><b>6 · Van kaartlaag naar kennisbank</b><span>Een projectkaart met fase, documenten en contact (alleen intern), en wat de andere lagen over die plek zeggen.</span></div>'''

SCENES = [('01-mijn-kaartlagen', s1), ('02-stippen-toevoegen', s2), ('03-excel-inlezen', s3), ('04-stijl-en-legenda', s4), ('05-delen-en-samenwerken', s5), ('06-projectkaart-kennisbank', s6)]
with sync_playwright() as p:
    b = p.chromium.launch(); pg = b.new_page(viewport={'width': 1440, 'height': 900})
    for naam, html in SCENES:
        f = os.path.join(D, f'_{naam}.html'); open(f, 'w').write(pagina(html))
        pg.goto('file://' + f); pg.wait_for_timeout(400)
        pg.screenshot(path=os.path.join(D, naam + '.png'))
        os.remove(f)
        print('gemaakt:', naam + '.png')
    # overzichtsplaat: alle zes op één afbeelding
    tegels = ''.join(f'<img src="{os.path.join(D, n + ".png")}">' for n, _ in SCENES)
    f = os.path.join(D, '_overzicht.html')
    open(f, 'w').write(f'<!doctype html><html><head><meta charset="utf-8"><style>{CSS} body{{background:#f7f3f6;width:1500px;height:760px;padding:30px}} h1{{margin:0 0 4px;font:700 34px "Barlow Semi Condensed";color:#5b0065}} p{{margin:0 0 18px;color:#4d4250}} .r{{display:grid;grid-template-columns:repeat(3,1fr);gap:16px}} .r img{{width:100%;border-radius:10px;box-shadow:0 2px 10px rgba(40,0,50,.15)}}</style></head><body><h1>Eigen kaartlagen · ontwerp</h1><p>Zes schermen: overzicht, stippen toevoegen, Excel inlezen, stijl, delen, projectkaart. Voorbeeldgegevens.</p><div class="r">{tegels}</div></body></html>')
    pg.set_viewport_size({'width': 1500, 'height': 760}); pg.goto('file://' + f); pg.wait_for_timeout(500)
    pg.screenshot(path=os.path.join(D, '00-overzicht.png')); os.remove(f)
    print('gemaakt: 00-overzicht.png')
    b.close()
