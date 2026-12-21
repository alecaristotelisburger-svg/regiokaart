"""Geheime SimCity-laag (typ 'simcity' op de kaart): gebouwen, maaiveld en dijken voor de 3D-stad.

Bronnen (opgehaald via de browser van de gebruiker, deze sandbox kan ze niet bereiken):
  bron-downloads/simcity-2026/simcity-3dbag-regio.json.gz
      3D BAG (TU Delft 3D geoinformation, CC BY 4.0), WFS data.3dbag.nl/api/BAG3D/wfs, laag BAG3D:lod12,
      bbox x 97000-120000, y 433500-459600 (RD) in tegels van 2 km. Per pand(deel): [hoogte dm (b3_h_70p - maaiveld),
      maaiveld dm, ring in halve meters t.o.v. (97000, 433500)].
  bron-downloads/simcity-2026/simcity-ahn-dtm-25m.tif
      AHN maaiveld (dtm_05m) via PDOK WCS, verkleind naar 25 m (920 x 1044), linksboven (97000, 459600).

Uitvoer (niet in de pagina zelf; de pagina haalt ze pas op als de geheime laag opengaat):
  data/simcity/gebouwen.bin  per gebouw: aantal hoeken (1 byte), hoogte in dm (2 bytes), maaiveld in dm + 200 (2 bytes),
                             eerste hoek x, y in halve meters (2 + 2 bytes), daarna per hoek dx, dy als zigzag-varint.
  data/simcity/maaiveld.png  grijswaarde = (hoogte + 10 m) x 10, 255 = geen meting (water, gebouw); dijken ingebrand.
  data/simcity/dijken.json   dijken als vlakken (WGS84) met kruinhoogte, voor de 3D-wallen.
  data/simcity/meta.json     kaders en aantallen.

Gebruik (vanuit de projectmap): python3 scripts/simcity.py
"""
import json, os, struct, gzip
import numpy as np
from shapely.geometry import Polygon, shape, mapping
from shapely.ops import unary_union, transform
from shapely import prepared
from pyproj import Transformer

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
P = lambda *a: os.path.join(ROOT, *a)
X0, Y0 = 97000, 433500          # oorsprong gebouwen (RD)
DX0, DY1, CEL = 97000, 459600, 25  # maaiveld: linksboven en celgrootte
naar_rd = Transformer.from_crs(4326, 28992, always_xy=True).transform
naar_wgs = Transformer.from_crs(28992, 4326, always_xy=True).transform
os.makedirs(P('data', 'simcity'), exist_ok=True)

regio = transform(naar_rd, unary_union([shape(f['geometry']) for f in json.load(open(P('data', 'gemeenten.json')))['features']]))
rp = prepared.prep(regio)

# ---------- gebouwen ----------
def varint(v, uit):
    v = (v << 1) ^ (v >> 31)          # zigzag
    while True:
        b = v & 0x7f; v >>= 7
        if v: uit.append(b | 0x80)
        else: uit.append(b); return

uit = bytearray(); n = 0; hoogtes = []
for h, mv, ring in json.load(gzip.open(P('bron-downloads', 'simcity-2026', 'simcity-3dbag-regio.json.gz'))):
    if len(ring) < 4 or h is None or h < 0:
        continue
    p = Polygon([(x / 2 + X0, y / 2 + Y0) for x, y in ring])
    if not p.is_valid:
        p = p.buffer(0)
    if p.is_empty or p.area < 12 or not rp.contains(p.centroid):
        continue
    s = p.simplify(0.75)
    if s.geom_type != 'Polygon':
        s = max(getattr(s, 'geoms', [s]), key=lambda g: g.area)
    pts = [(round((x - X0) * 2), round((y - Y0) * 2)) for x, y in list(s.exterior.coords)[:-1]]
    if len(pts) < 3 or len(pts) > 255:
        continue
    h = max(25, min(h, 2000))   # minimaal 2,5 m, hoogste toren 200 m
    mv = 0 if mv is None else max(-200, min(mv, 800))
    uit += struct.pack('<BHHHH', len(pts), h, mv + 200, pts[0][0], pts[0][1])
    for (ax, ay), (bx, by) in zip(pts, pts[1:]):
        varint(bx - ax, uit); varint(by - ay, uit)
    n += 1; hoogtes.append(h)
open(P('data', 'simcity', 'gebouwen.bin'), 'wb').write(bytes(uit))
print(f'gebouwen: {n}, {len(uit) / 1e6:.1f} MB, hoogste {max(hoogtes) / 10:.0f} m')

# ---------- dijken (wallen) en maaiveld ----------
import tifffile
dem = tifffile.TiffFile(P('bron-downloads', 'simcity-2026', 'simcity-ahn-dtm-25m.tif')).asarray().astype('float32')
geen = ~np.isfinite(dem) | (dem < -50) | (dem > 500)
dem[geen] = np.nan
H, W = dem.shape

def cel(x, y):
    return int((DY1 - y) // CEL), int((x - DX0) // CEL)

kruin_zonder = {'primair': 4.0, 'regionaal': 2.0, 'overig': 1.0}   # reserve als de AHN niets geeft
dijken = []
for f in json.load(open(P('data', 'keringen.json')))['features']:
    c = f['properties'].get('c', 'overig')
    lijn = transform(naar_rd, transform(lambda x, y, z=None: (x, y), shape(f['geometry'])))
    if lijn.is_empty or lijn.length < 30:
        continue
    breed = {'primair': 14, 'regionaal': 9}.get(c, 6)
    vlak = lijn.buffer(breed / 2, cap_style=2, join_style=2)
    # kruinhoogte: hoogste maaiveld rond de dijk (3 x 3 cellen), anders een vaste waarde
    vals = []
    for x, y in list(lijn.coords) if lijn.geom_type == 'LineString' else [q for g in lijn.geoms for q in g.coords]:
        r, k = cel(x, y)
        if 0 <= r < H and 0 <= k < W:
            w = dem[max(0, r - 1):r + 2, max(0, k - 1):k + 2]
            if np.isfinite(w).any(): vals.append(float(np.nanmax(w)))
    kruin = round(max(vals) if vals else kruin_zonder.get(c, 1.0), 1)
    # in het maaiveld inbranden, zodat de dijk het water tegenhoudt (25 m-cellen missen smalle kruinen)
    stap = CEL / 2
    for g in (lijn.geoms if lijn.geom_type == 'MultiLineString' else [lijn]):
        L = g.length; t = 0.0
        while t <= L:
            q = g.interpolate(t); r, k = cel(q.x, q.y)
            if 0 <= r < H and 0 <= k < W:
                dem[r, k] = max(dem[r, k] if np.isfinite(dem[r, k]) else -99, kruin)
            t += stap
    v = transform(naar_wgs, vlak.simplify(2))
    v = transform(lambda x, y, z=None: (round(x, 6), round(y, 6)), v)
    dijken.append({'type': 'Feature', 'geometry': mapping(v), 'properties': {'c': c, 'k': kruin, 'n': f['properties'].get('n', '')}})
json.dump({'type': 'FeatureCollection', 'features': dijken}, open(P('data', 'simcity', 'dijken.json'), 'w'), separators=(',', ':'))

from PIL import Image, ImageDraw
from scipy import ndimage
g = np.where(np.isfinite(dem), np.clip(np.round((dem + 10) * 10), 0, 252), 255).astype('uint8')
# 254 = buiten de regio (+300 m): daar stroomt het water in het spel niet heen
m = Image.new('L', (W, H), 0); d = ImageDraw.Draw(m)
for pg in getattr(regio.buffer(300), 'geoms', [regio.buffer(300)]):
    d.polygon([((x - DX0) / CEL, (DY1 - y) / CEL) for x, y in pg.exterior.coords], fill=1)
    for i in pg.interiors: d.polygon([((x - DX0) / CEL, (DY1 - y) / CEL) for x, y in i.coords], fill=0)
binnen = np.array(m).astype(bool)
# 253 = rivier (Lek, Hollandse IJssel, Oude Rijn): water zonder meting dat de rand van het kaartvak raakt; daar begint het water
lab, _ = ndimage.label(g == 255)
rand = set(np.unique(np.concatenate([lab[0], lab[-1], lab[:, 0], lab[:, -1]]))) - {0}
rivier = np.isin(lab, list(rand)) & binnen
g[rivier] = 253
g[~binnen] = 254
Image.fromarray(g, 'L').save(P('data', 'simcity', 'maaiveld.png'), optimize=True)
hoek = lambda x, y: [round(v, 6) for v in naar_wgs(x, y)]
meta = {'gebouwen': n, 'oorsprong': [X0, Y0], 'maaiveld': {'b': W, 'h': H, 'cel': CEL, 'linksboven': [DX0, DY1],
        'hoeken': [hoek(DX0, DY1), hoek(DX0 + W * CEL, DY1), hoek(DX0 + W * CEL, DY1 - H * CEL), hoek(DX0, DY1 - H * CEL)]},
        'dijken': len(dijken), 'bron': '3D BAG (TU Delft, CC BY 4.0), AHN (Rijkswaterstaat/PDOK), waterkeringen (waterschappen/PDOK)',
        'opgehaald': '2026-12-21'}
json.dump(meta, open(P('data', 'simcity', 'meta.json'), 'w'), indent=1)
print(f'dijken: {len(dijken)}; maaiveld {W} x {H}, {os.path.getsize(P("data", "simcity", "maaiveld.png")) / 1e3:.0f} kB')
