"""Bouwt regiokaart-midden-holland.html uit src/src.html + data/ + bibliotheken.

Gebruik (vanuit de projectmap): python3 scripts/bouw_kaart.py
Resultaat: één zelfstandig HTML-bestand met alle data, Leaflet en jsPDF erin.
"""
import base64, json, os
ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
P = lambda *a: os.path.join(ROOT, *a)
s = open(P('src', 'src.html')).read()
css = open(P('node_modules', 'leaflet', 'dist', 'leaflet.css')).read()
js = open(P('node_modules', 'leaflet', 'dist', 'leaflet.js')).read().replace('</script>', '<\\/script>')
pdf = open(P('node_modules', 'jspdf', 'dist', 'jspdf.umd.min.js')).read().replace('</script>', '<\\/script>')
s = s.replace('<!--LEAFLET_CSS-->', '<style>' + css + '</style>')
# MapLibre (3D) als tekst in de pagina: pas bij het openen van 3D uitgevoerd, dus geen vertraging bij het laden
plugin = open(P('node_modules', 'maplibre-gl-leaflet', 'leaflet-maplibre-gl.js')).read()
# reparatie: na een zoombeweging rekent de plug-in nog één keer door, ook als de laag net is weggehaald (this._map = null)
plugin = plugin.replace('L.Util.requestAnimFrame(function() {\n\t\t\t\tvar zoom = this._map.getZoom();', 'L.Util.requestAnimFrame(function() {\n\t\t\t\tif (!this._map) return;\n\t\t\t\tvar zoom = this._map.getZoom();')
assert 'if (!this._map) return;' in plugin, 'plug-in veranderd: reparatie in bouw_kaart.py nakijken'
ml_js = (open(P('node_modules', 'maplibre-gl', 'dist', 'maplibre-gl.js')).read() + '\n' + plugin).replace('</script>', '<\\/script>')   # + de Leaflet-koppeling (Regiostijl)
ml_css = open(P('node_modules', 'maplibre-gl', 'dist', 'maplibre-gl.css')).read().replace('</script>', '<\\/script>')
s = s.replace('<!--MAPLIBRE-->', '<script type="text/plain" id="mlCss">' + ml_css + '</script>\n<script type="text/plain" id="mlCode">' + ml_js + '</script>')
# lettertypen in de pagina zelf (geen verbinding met Google nodig); licentie: src/fonts/OFL.txt
ff = ''
for fn in sorted(os.listdir(P('src', 'fonts'))):
    if fn.endswith('.woff2'):
        fam, w = fn[:-6].rsplit('-', 1)
        fam = {'BarlowSemiCondensed': 'Barlow Semi Condensed'}.get(fam, fam)
        b64 = base64.b64encode(open(P('src', 'fonts', fn), 'rb').read()).decode()
        ff += f"@font-face{{font-family:'{fam}';font-style:normal;font-weight:{w};font-display:swap;src:url(data:font/woff2;base64,{b64}) format('woff2')}}\n"
s = s.replace('<!--FONTS-->', '<style>' + ff + '</style>')
s = s.replace('<!--LEAFLET_JS-->', '<script>' + js + '</script>\n<script>' + pdf + '</script>')
names = ['buurten', 'gemeenten', 'nnn', 'n2k', 'roads', 'rail', 'stations', 'buslines', 'busstops', 'voorz', 'locaties', 'net', 'erfgoed', 'trend', 'prognose', 'klimaat', 'sociaal', 'leefbaarometer', 'reistijd', 'ongevallen', 'gezondheid', 'politie', 'statline', 'keringen', 'bedrijventerreinen', 'energie', 'bodem', 'kwb_jaar', 'bwextra', 'bw', 'thermostaat', 'regiostijl', 'nieuw', 'meer', 'ovreis', 'prov', 'legendas', 'pendel', 'trends', 'kernen', 'kosten', 'cbsmbw']
data = {k: json.load(open(P('data', k + '.json'))) for k in names}
data['natuur'] = json.load(open(P('data', 'natuur_gm.json')))
# register per laag (bron, peildatum, laatst verwerkt, volgende update) voor het paneel Info
import sys as _sys; _sys.path.insert(0, os.path.dirname(__file__))
from lagenregister import register as _register
data['lagenregister'] = [{k: r[k] for k in ('id', 'soort', 'naam', 'bron', 'peil', 'cyclus', 'verwerkt', 'volgende', 'verwacht', 'url', 'noot')} for r in _register()]
# provinciegrenzen (CBS 2024) voor de kaartjes bij Vergelijken; alleen de naam is nodig
prv = json.load(open(P('data', 'provincie_2024.geojson')))
data['provincies'] = {'type': 'FeatureCollection', 'features': [{'type': 'Feature', 'properties': {'statnaam': f['properties']['statnaam']}, 'geometry': f['geometry']} for f in prv['features']]}
data['spec'] = json.load(open(P('data', 'spec.json')))
data['ref'] = json.load(open(P('data', 'ref.json'))) if os.path.exists(P('data', 'ref.json')) else None
data['logo'] = 'data:image/jpeg;base64,' + base64.b64encode(open(P('src', 'logo.jpg'), 'rb').read()).decode()
out = P('regiokaart-midden-holland.html')
open(out, 'w').write(s.replace('/*DATA*/null', json.dumps(data, separators=(',', ':'), ensure_ascii=False)))
print('Gebouwd:', out, round(os.path.getsize(out) / 1e6, 1), 'MB')
