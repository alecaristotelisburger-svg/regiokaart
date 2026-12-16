"""Kosten van bodemdaling per buurt en gemeente -> data/kosten.json (DATA.kosten).

Een rekenhulp voor de orde van grootte, geen raming per pand. De pagina 'Kosten van bodemdaling'
rekent met schuifjes zelf verder; dit script levert de bouwstenen en rekent de standaardstanden
voor de controle (valideer/datacheck en tests).

Vier posten, steeds met een bandbreedte (laag - hoog) en een bron per getal:
1. Openbare ruimte (per jaar): inwoners x extra beheer- en onderhoudskosten van wegen en riolering
   op slappe bodem. Platform Slappe Bodem / Sweco: gemiddeld EUR 100, oplopend tot EUR 400 per
   inwoner per jaar. Er is geen cijfer per gemeente gepubliceerd.
2. Funderingen (eenmalig, cumulatief tot 2050): per buurt woningen x schadescore / 100.
   De schadescore van de Klimaateffectatlas (Deltares) is per buurt
   SUM(panden per schadeklasse x weging) / alle panden, met weging D5 (herstel fundering) = 100
   en lagere klassen naar hun herstelkosten (D0 1, D1 1, D2 4, D3 5, D4 47). Score / 100 is dus het
   aantal 'volledige funderingsherstellen' per pand in de buurt. Paalrot (houten palen) en
   verschilzetting (op staal) gaan over verschillende panden en worden opgeteld.
   Kosten per herstel: AFM (april 2026, FunderMaps/KCAF): mediaan EUR 54.000, gemiddeld EUR 92.000.
3. Nieuwbouw (eenmalig): bruto geplande woningen 2026-2035 (vastgesteld regionaal
   woningbouwprogramma 2025, GS Zuid-Holland 3 maart 2026) x meerkosten bodemdalingsbestendig
   bouwen, tot EUR 47.500 per woning (Platform Slappe Bodem / Sweco). Geen ondergrens gepubliceerd.
4. Veenweide (per jaar, maatschappelijke waarde): hectare veen gevoelig voor veenoxidatie
   (Provincie Zuid-Holland) x uitstoot (NOBV 2024: 10,5 t CO2/ha alleen CO2 uit grasland via
   SOMERS, 16,2 t CO2-eq/ha gemiddeld incl. methaan en sloten) x CO2-waarde
   (CPB/PBL WLO 2025, efficiente prijs 2030: EUR 119 - 346 per ton, prijspeil 2021).
   Dit zijn geen uitgaven van de gemeente, maar de maatschappelijke waarde van de uitstoot.

Daarnaast per buurt de gemeten bodemdaling uit satellietmetingen (Klimaateffectatlas, 2026:
mediaan van de 'snelheid' in mm/jaar van de zeshoeken waarvan het midden in de buurt ligt).

Ruw (opgehaald via de browser van de gebruiker, deze werkomgeving bereikt KEA en de provincie niet):
- bron-downloads/bodemdaling-2026/kea-bodemdaling-fundering-2026.json.gz
  (WFS kea_public: BD_buurtdashboard_20260312 heel NL, buurtindeling 2024; nl_bodemdaling_totaal
  en _ondiep_v20260623 in de regio, middelpunten van de zeshoeken in RD)
- bron-downloads/bodemdaling-2026/pzh-veen-regio-2026.json.gz
  (WFS geodata.zuid-holland.nl: bodem:SK_BODEMDALING_VEENOXIDATIE, omgevingsbeleid:VEENWEIDEN,
  bodem:BODEMKUNDIGE_GRONDSOORTEN; RD)
Gebruik: python3 scripts/bodemdaling_kosten.py
"""
import json, gzip, os, statistics
import numpy as np
from shapely.geometry import shape, Point
from shapely.ops import unary_union
from shapely.strtree import STRtree
from shapely import transform as shp_transform
from pyproj import Transformer

D = os.path.join(os.path.dirname(__file__), '..')
P = lambda *a: os.path.join(D, *a)
RUW = P('bron-downloads', 'bodemdaling-2026')

GMS = {'GM1901': 'Bodegraven-Reeuwijk', 'GM0513': 'Gouda', 'GM1931': 'Krimpenerwaard',
       'GM0627': 'Waddinxveen', 'GM1892': 'Zuidplas'}

# Bruto geplande woningen 2026-2035, vastgesteld regionaal woningbouwprogramma 2025
NIEUWBOUW = {'GM1901': 1860, 'GM0513': 4879, 'GM1931': 2380, 'GM0627': 2748, 'GM1892': 4514}

BRON = {
  'psb': ['Platform Slappe Bodem: onderhoud door bodemdaling kost meer dan 1,7 miljard euro per jaar (onderzoek Sweco)',
          'https://slappebodem.nl/nieuws/onderhoud-door-bodemdaling-kost-meer-dan-17-miljard-euro-per-jaar-extra-investeringen-nodig-voor-nieuwbouw-tot-eur47500-per-woning'],
  'psbInfo': ['Platform Slappe Bodem: infographic onderhoud infrastructuur (gemiddeld € 100, tot € 400 per inwoner)',
              'https://slappebodem.nl/media/download/721_PSBInfographicOnderhoudinfrastructuur17mrd.pdf'],
  'afm': ['AFM: Funderingsherstel financierbaar voor woningeigenaren? (april 2026)',
          'https://www.afm.nl/~/profmedia/files/rapporten/2026/funderingsherstel-financierbaar-voor-woningeigenaren.pdf'],
  'keaFund': ['Klimaateffectatlas: technische toelichting risicokaarten funderingen (Deltares, 2021)',
              'https://www.klimaateffectatlas.nl/l/nl/library/download/urn:uuid:eaaa6c87-0576-47b2-a1bc-dbf84d532c5e/technische+toelichting+kaartverhaal+risico+funderingen+incl+bijlage.pdf?format=save_to_disk'],
  'ngrFund': ['Nationaal Georegister: Risicokaarten fundering (gebruiksbeperking)',
              'https://www.nationaalgeoregister.nl/geonetwork/srv/api/records/cf208d1b-3c0d-402a-87c8-5b5ed6e2ed78'],
  'keaSat': ['Klimaateffectatlas: bodemdaling uit satellietmetingen (versie juni 2026)',
             'https://www.klimaateffectatlas.nl/'],
  'pzhWbp': ['Provincie Zuid-Holland: aantallen woningen per gemeente in het vastgestelde woningbouwprogramma 2025 (2026 t/m 2035)',
             'https://www.zuid-holland.nl/publish/besluitenattachments/vaststellen-woningbouwprogrammering-2025/aantallen-woningen-en-percentages-per-gemeente.pdf'],
  'pzhVeen': ['Provincie Zuid-Holland: kaart gevoeligheid voor veenoxidatie (bodem:SK_BODEMDALING_VEENOXIDATIE)',
              'https://geodata.zuid-holland.nl/geoserver/bodem/wfs'],
  'nobv': ['NOBV: rapportage 2024, kernvragen broeikasgassen veenweiden',
           'https://www.nobveenweiden.nl/wp-content/uploads/2024/12/NOBV-Rapportage-2024-Broeikasgassen-Kernvragen.pdf'],
  'wloCo2': ['CPB en PBL: Toekomstverkenning WLO, efficiënte CO₂-prijzen (juli 2025)',
             'https://www.wlo2025.nl/system/files/document/2025-07/cpb-pbl-2025-toekomstverkenning-wlo-efficiente-co2-prijzen-5916.pdf'],
}

# kengetal: [laag, hoog, eenheid, bronnen, toelichting]
KENGETAL = {
  'openbaar':  {'laag': 100, 'hoog': 400, 'eenheid': '€ per inwoner per jaar', 'bron': ['psb', 'psbInfo'],
                'uitleg': 'Extra beheer en onderhoud van wegen en riolering door bodemdaling. € 100 is het gemiddelde van gemeenten op slappe bodem, € 400 het hoogste. Er is geen bedrag per gemeente gepubliceerd.'},
  'herstel':   {'laag': 54000, 'hoog': 92000, 'eenheid': '€ per woning (volledig funderingsherstel)', 'bron': ['afm'],
                'uitleg': '€ 54.000 is de mediaan, € 92.000 het gemiddelde van de herstelkosten voor woningen met het hoogste risico (AFM, op basis van FunderMaps/KCAF). Een op de tien zit boven € 200.000.'},
  'nieuwbouw': {'laag': 0, 'hoog': 47500, 'eenheid': '€ extra per nieuwe woning', 'bron': ['psb'],
                'uitleg': 'Bodemdalingsbestendig aanleggen van een nieuwe wijk kost nu meer, tot € 47.500 per woning, en verdient zich later terug in lager beheer. Een ondergrens is niet gepubliceerd.'},
  'co2ha':     {'laag': 10.5, 'hoog': 16.2, 'eenheid': 'ton CO₂ per hectare per jaar', 'bron': ['nobv'],
                'uitleg': '10,5 ton: alleen CO₂ uit grasland op veen (model SOMERS). 16,2 ton: gemiddelde van het hele veenweidegebied inclusief methaan en sloten. Landelijke gemiddelden, geen meting in de regio.'},
  'co2prijs':  {'laag': 119, 'hoog': 346, 'eenheid': '€ per ton CO₂ (2030, prijspeil 2021)', 'bron': ['wloCo2'],
                'uitleg': 'De waarde die CPB en PBL voorschrijven voor maatschappelijke kosten-batenanalyses (efficiënte prijs 2030, laagste en hoogste WLO-scenario).'},
}

SCEN = {  # klimaatscenario funderingen -> velden buurtdashboard (paalrot, verschilzetting)
  'nu':   ('Paal_Huidig', None),
  'laag': ('Paal_2050_Laag', 'Verschilzetting_2050_Laag'),
  'hoog': ('Paalrot_2050_Hoog', 'Verschilzetting_2050_Hoog'),
}


def r(x, n=1):
  return None if x is None else round(x, n)


def main():
  kea = json.load(gzip.open(os.path.join(RUW, 'kea-bodemdaling-fundering-2026.json.gz')))
  veen = json.load(gzip.open(os.path.join(RUW, 'pzh-veen-regio-2026.json.gz')))
  buurten = json.load(open(P('data', 'buurten.json')))
  gemeenten = json.load(open(P('data', 'gemeenten.json')))
  T = Transformer.from_crs(4326, 28992, always_xy=True)
  rd = lambda g: shp_transform(g, lambda a: np.column_stack(T.transform(a[:, 0], a[:, 1])))

  bd = {p['buurtcode']: p for p in kea['buurtdashboard']}
  ok = lambda v: v is not None and v > -9000

  # --- satellietmetingen per buurt
  polys = [rd(shape(f['geometry'])) for f in buurten['features']]
  codes = [f['properties']['buurtcode'] for f in buurten['features']]
  tree = STRtree(polys)
  sat = {}
  for naam, kort in (('bodemdaling_totaal_hex', 'tot'), ('bodemdaling_ondiep_hex', 'ond')):
    pts = kea[naam]
    idx = tree.query([Point(x, y) for x, y, _ in pts], predicate='within')
    for pi, bi in zip(*idx):
      sat.setdefault(codes[bi], {}).setdefault(kort, []).append(pts[pi][2])

  # --- per buurt
  uit_b = {}
  for f in buurten['features']:
    q = f['properties']; c = q['buurtcode']
    k = bd.get(c)
    rij = {'w': q.get('woningvoorraad') or 0}
    if k:
      rij['panden'] = k.get('Aantal_Panden')
      for s, (pa, vz) in SCEN.items():
        a = k.get(pa); b = k.get(vz) if vz else None
        rij['p_' + s] = r(a, 2) if ok(a) else None
        if vz: rij['v_' + s] = r(b, 2) if ok(b) else None
    else:
      rij['nieuw'] = True   # buurt van na 2024 (nieuwbouw), geen score in de Klimaateffectatlas
    s = sat.get(c, {})
    if s.get('tot'):
      rij['dal'] = r(statistics.median(s['tot']), 1); rij['dal_n'] = len(s['tot'])
    if s.get('ond'):
      rij['dal_ond'] = r(statistics.median(s['ond']), 1)
    uit_b[c] = rij

  # --- veen per gemeente (RD)
  vo = {}
  for f in veen['bodem:SK_BODEMDALING_VEENOXIDATIE']['features']:
    vo[f['properties']['Klasse']] = shape(f['geometry']).buffer(0)
  vw = unary_union([shape(f['geometry']) for f in veen['omgevingsbeleid:VEENWEIDEN']['features']]).buffer(0)
  gsrt = {}
  for f in veen['bodem:BODEMKUNDIGE_GRONDSOORTEN']['features']:
    h = f['properties']['Hoofdgrondsoort']
    soort = 'veen' if ('VEEN' in h or 'MOERIG' in h) else ('klei' if 'KLEI' in h else 'zand')
    gsrt.setdefault(soort, []).append(shape(f['geometry']).buffer(0))
  gsrt = {k: unary_union(v) for k, v in gsrt.items()}

  uit_g = {}
  for f in gemeenten['features']:
    g = f['properties'].get('gemeentecode') or f['properties'].get('code')
    if g not in GMS: continue
    pol = rd(shape(f['geometry']))
    land = pol.area
    ha = lambda geo: round(pol.intersection(geo).area / 1e4)
    uit_g[g] = {
      'naam': GMS[g],
      'inw': sum(b['properties'].get('aantal_inwoners') or 0 for b in buurten['features'] if b['properties']['gemeentecode'] == g),
      'won': sum(b['properties'].get('woningvoorraad') or 0 for b in buurten['features'] if b['properties']['gemeentecode'] == g),
      'ha': round(land / 1e4),
      'veen_ox': ha(vo.get('Gevoelig voor veenoxidatie')) + ha(vo.get('Sterk gevoelig voor veenoxidatie')),
      'veen_ox_sterk': ha(vo.get('Sterk gevoelig voor veenoxidatie')),
      'veenweide': ha(vw),
      'grond': {k: ha(v) for k, v in gsrt.items()},
      'nieuwbouw': NIEUWBOUW[g],
    }
    alle = [x for c, s in sat.items() if c[2:6] == g[2:] for x in s.get('tot', [])]
    uit_g[g]['dal'] = r(statistics.median(alle), 1) if alle else None

  alle_regio = [x for c, s_ in sat.items() for x in s_.get('tot', [])]
  regio_dal = r(statistics.median(alle_regio), 1) if alle_regio else None

  # --- standaardberekening (laag/hoog) voor controle en CSV
  def herstellen(g, s):
    t = 0.0
    for c, b in uit_b.items():
      if c[2:6] != g[2:]: continue
      sc = (b.get('p_' + s) or 0) + (b.get('v_' + s) or 0)
      t += b['w'] * sc / 100
    return t
  K = KENGETAL
  for g, x in uit_g.items():
    x['herstel'] = {s: round(herstellen(g, s)) for s in SCEN}
    x['kosten'] = {
      'openbaar': [x['inw'] * K['openbaar']['laag'], x['inw'] * K['openbaar']['hoog']],
      'fundering': [herstellen(g, 'laag') * K['herstel']['laag'], herstellen(g, 'hoog') * K['herstel']['hoog']],
      'nieuwbouw': [0, x['nieuwbouw'] * K['nieuwbouw']['hoog']],
      'veenweide': [x['veen_ox'] * K['co2ha']['laag'] * K['co2prijs']['laag'], x['veen_ox'] * K['co2ha']['hoog'] * K['co2prijs']['hoog']],
    }
    x['kosten'] = {k: [round(a), round(b)] for k, (a, b) in x['kosten'].items()}

  # Nederland ter vergelijking: aandeel buurten met (zeer) hoge score in 2050 hoog
  nl = [p for p in kea['buurtdashboard'] if ok(p.get('Paalrot_2050_Hoog')) or ok(p.get('Verschilzetting_2050_Hoog'))]

  uit = {
    'opgehaald': kea.get('opgehaald', '')[:10],
    'bron': BRON, 'kengetal': KENGETAL,
    'klassen': {'paalrot': [1, 3, 6, 15], 'verschilzetting': [1, 5, 10, 25]},
    'buurten': uit_b, 'gemeenten': uit_g, 'regio_dal': regio_dal,
    'nl_buurten_met_score': len(nl),
  }
  json.dump(uit, open(P('data', 'kosten.json'), 'w'), ensure_ascii=False, separators=(',', ':'))
  print('buurten', len(uit_b), 'zonder score', sum(1 for b in uit_b.values() if b.get('nieuw')),
        'met satelliet', sum(1 for b in uit_b.values() if 'dal' in b))
  for g, x in uit_g.items():
    print(x['naam'], 'herstel', x['herstel'], 'veen ha', x['veen_ox'], 'dal', x['dal'],
          {k: f'{a/1e6:.1f}-{b/1e6:.1f} mln' for k, (a, b) in x['kosten'].items()})


if __name__ == '__main__':
  main()
