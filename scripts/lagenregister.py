"""Register per kaartlaag, pagina en themagroep: bron, peildatum, laatst verwerkt, volgende update, script, beheerder.

Dit is het overzicht om de kaart bij te houden (voor de data-analist). Eén regel per onderdeel dat de gebruiker
ziet. Het register wordt gelezen door:
- scripts/bouw_kaart.py  -> data/lagenregister.json (in de kaart: paneel Info, 'Actualiteit per laag')
- scripts/rapport_expert.py -> rapporten/data-expert.html (sectie 'Beheer per laag') en downloads/lagenregister.csv

Velden per regel:
  id        sleutel (kaartlaag-id, pagina of themagroep)
  soort     'laag' (kaartlaag), 'thema' (cijfers per buurt), 'pagina' (eigen pagina of tabblad)
  naam      zoals in de kaart
  bron      bronhouder (wie levert het)
  peil      waar de gegevens over gaan (jaar of datum van de gegevens zelf)
  cyclus    hoe vaak er nieuwe gegevens komen: 'live', 'kwartaal', 'jaarlijks', 'tweejaarlijks', 'driejaarlijks',
            'vierjaarlijks', 'naar behoefte' of 'vast'
  maand     (optioneel) maand waarin nieuwe gegevens meestal verschijnen; dan valt de volgende update in die maand
  verwacht  (optioneel) tekst als de volgende update niet uit de cyclus volgt (bijv. 'na de meting van 2028')
  bronnen   id's uit scripts/bronnen.py (voor de datum van ophalen) en/of
  uit       bestanden in data/ (laatst verwerkt = laatste commit van dat bestand)
  script    hoe verversen
  url       waar de bron staat
  beheerder wie bij de regio dit bijhoudt (leeg = nog toe te wijzen)
  noot      (optioneel) bijzonderheden

'Laatst verwerkt' is de datum waarop de ruwe gegevens zijn opgehaald (veld 'opgehaald' in het ruwe bestand) of,
als die er niet is, de laatste commit van het bestand in data/. De volgende update is een verwachting:
laatst verwerkt + de cyclus, of de eerstvolgende 'maand' daarna. Live-lagen worden rechtstreeks bij de bron
opgevraagd en hoeven niet ververst te worden (wel controleren of de dienst nog werkt).
"""
import datetime, os, subprocess, sys
sys.path.insert(0, os.path.dirname(__file__))
from bronnen import BRONNEN, opgehaald

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
MAANDEN = {'kwartaal': 3, 'jaarlijks': 12, 'tweejaarlijks': 24, 'driejaarlijks': 36, 'vierjaarlijks': 48}
MAANDNAAM = ['januari', 'februari', 'maart', 'april', 'mei', 'juni', 'juli', 'augustus', 'september', 'oktober', 'november', 'december']

def R(id, soort, naam, bron, peil, cyclus, script, url, bronnen=(), uit=(), maand=None, noot='', beheerder='', verwacht=''):
  return dict(id=id, soort=soort, naam=naam, bron=bron, peil=peil, cyclus=cyclus, maand=maand, bronnen=list(bronnen), uit=list(uit),
              script=script, url=url, beheerder=beheerder, noot=noot, verwacht=verwacht)

PZH = 'https://geodata.zuid-holland.nl'
KEA = 'https://www.klimaateffectatlas.nl'
LAGEN = [
  # ---- cijfers per buurt (thema's) ----
  R('kwb', 'thema', 'Buurtcijfers: bevolking, wonen, WOZ, bedrijven, uitkeringen, energie, afstanden', 'CBS', '2025, deels 2024', 'jaarlijks',
    'kwb_jaar.py --opnieuw (NIEUW/VORIG bovenin aanpassen), daarna valideer.py', 'https://www.cbs.nl/nl-nl/reeksen/kerncijfers-wijken-en-buurten', bronnen=['kwb'],
    noot='Het CBS vult een jaargang in stappen: eerst bevolking en wonen, later inkomen, zorg en afstanden. Ook tussendoor nakijken.'),
  R('sociaal', 'thema', 'Zorg en inkomen: Wmo, jeugdzorg, armoede, laag inkomen', 'CBS', '2023–2024', 'jaarlijks', 'extra_data.py sociaal --opnieuw', 'https://opendata.cbs.nl/statline/#/CBS/nl/dataset/85984NED/table', bronnen=['sociaal']),
  R('ggd', 'thema', 'Gezondheid en welzijn (Gezondheidsmonitor)', 'RIVM en GGD’en', '2024', 'vierjaarlijks', 'extra_data.py gezondheid --opnieuw', 'https://www.rivm.nl/gezondheidsmonitors', bronnen=['ggd'],
    verwacht='na de meting van 2028', noot='De monitor wordt om de vier jaar gehouden; de volgende meting is in 2028.'),
  R('politie', 'thema', 'Misdrijven en overlast', 'Politie (via CBS)', '2025', 'jaarlijks', 'extra_data.py politie --opnieuw', 'https://data.politie.nl', bronnen=['politie'], maand=3),
  R('statline', 'thema', 'Opleiding, arbeid en stroomverbruik', 'CBS', '2024', 'jaarlijks', 'extra_data.py statline --opnieuw', 'https://opendata.cbs.nl', bronnen=['statline']),
  R('lbm', 'thema', 'Leefbaarometer', 'Rijksoverheid (via Provincie Zuid-Holland)', '2024', 'tweejaarlijks', 'extra_data.py leefbaarometer --opnieuw', 'https://www.leefbaarometer.nl', bronnen=['lbm']),
  R('pzh', 'thema', 'Thema’s van de provincie: Woonzorgwijzer, energiearmoede, SES, hitte, banen binnen bereik', 'Provincie Zuid-Holland', '2022–2024 (per thema anders)', 'naar behoefte',
    'provincie_lagen.py --opnieuw', PZH, bronnen=['pzh'], noot='De provincie ververst deze kaarten onregelmatig; nakijken bij de jaarlijkse ronde.'),
  R('pbl', 'thema', 'Aardgasvrij en energielabels', 'PBL', 'Startanalyse 2026', 'jaarlijks', 'nieuwe_lagen.py pbl --opnieuw (zips per gemeente in bron-downloads/pbl-startanalyse-2026)', 'https://www.pbl.nl/startanalyse', bronnen=['pbl']),
  R('reistijd', 'thema', 'Reistijden fiets en auto', 'Eigen berekening (OpenStreetMap, OSRM)', 'wegennet 2026', 'naar behoefte', 'extra_data.py reistijd --opnieuw', 'https://routing.openstreetmap.de', bronnen=['osrm'],
    noot='Alleen opnieuw bij grote veranderingen in het wegennet of nieuwe stations.'),
  R('ovreis', 'thema', 'OV-reistijden naar Gouda, Rotterdam en Utrecht', 'Eigen berekening (GTFS van OVapi)', 'dienstregeling 2026', 'jaarlijks', 'ov_reistijd.py (GTFS_ZIP=… neerzetten)', 'https://gtfs.ovapi.nl', bronnen=['ov'], maand=12,
    noot='Nieuwe dienstregeling in december.'),
  R('trend', 'thema', 'Verandering in vijf jaar en lange reeksen per gemeente', 'CBS', '2020 → 2025; 1995–2026', 'jaarlijks', 'trend.py en trends_gemeenten.py --opnieuw (na kwb_jaar.py)', 'https://opendata.cbs.nl', bronnen=['trend', 'trends']),
  R('prognose', 'thema', 'Bevolkingsprognose per gemeente', 'CBS en PBL', 'prognose 2023–2050', 'vast', 'extra_data.py prognose (alleen als er een opvolger komt)', 'https://www.pbl.nl/actueel/nieuws/pbl-en-cbs-publiceren-geen-nieuwe-regionale-bevolkings-en-huishoudensprognoses-meer', bronnen=['prognose'],
    verwacht='geen: PBL en CBS stoppen met deze prognose', noot='PBL en CBS publiceren geen nieuwe regionale prognose meer. Mogelijke opvolgers: de Primos-prognose (ABF Research) of een prognose van de provincie; kiezen en vastleggen.'),
  R('ongevallen', 'thema', 'Verkeersongevallen', 'Rijkswaterstaat (BRON)', '2022–2024', 'jaarlijks', 'extra_data.py ongevallen --opnieuw', 'https://www.rijkswaterstaat.nl', bronnen=['ongevallen']),
  # ---- pagina's en tabbladen ----
  R('pag-gemeenten', 'pagina', 'Gemeentepagina: pendel, studenten, werk, jeugd, banen per sector', 'CBS', '2023–2025', 'jaarlijks', 'pendel_onderwijs.py, meer_lagen.py, nieuwe_lagen.py banen (--opnieuw)', 'https://opendata.cbs.nl', bronnen=['pendel']),
  R('pag-voorzieningen', 'pagina', 'Voorzieningen per kern', 'CBS', '2025', 'jaarlijks', 'voorzieningen_kernen.py (tabellen 86270NED en 80305ned opnieuw ophalen)', 'https://opendata.cbs.nl/statline/#/CBS/nl/dataset/86270NED/table', bronnen=['kernen'], maand=10),
  R('pag-kosten', 'pagina', 'Kosten van bodemdaling', 'Klimaateffectatlas, provincie, Platform Slappe Bodem, AFM, NOBV, CPB/PBL', '2026', 'jaarlijks', 'bodemdaling_kosten.py (aantal woningen uit het nieuwe woningbouwprogramma in NIEUWBOUW zetten)', KEA, bronnen=['kosten'], maand=3,
    noot='Nieuw woningbouwprogramma van de provincie in maart. De kengetallen staan in KENGETAL in het script; nakijken als het Platform of de AFM nieuwe cijfers publiceert.'),
  R('pag-cbsmbw', 'pagina', 'Brede welvaart: CBS-monitor', 'CBS (in opdracht van BZK)', 'editie december 2026', 'jaarlijks', 'cbs_mbw.py (bestanden van de CBS-visualisatie opnieuw ophalen)', 'https://www.cbs.nl/nl-nl/visualisaties/regionale-monitor-brede-welvaart', bronnen=['cbsmbw'], maand=12),
  R('pag-thermometer', 'pagina', 'Brede welvaart: thermometer', 'Eigen berekening (CBS, RIVM en andere)', 'gegevens 2022–2025', 'jaarlijks', 'bw_extra.py --opnieuw, daarna brede_welvaart.py', 'https://opendata.cbs.nl', bronnen=['bwextra'], uit=['bw.json'],
    noot='Verversen nadat de onderliggende thema’s zijn bijgewerkt; de trend begint bij de tweede meting.'),
  # ---- kaartlagen uit bestanden ----
  R('lyrKern', 'laag', 'Kernen en wijken', 'CBS (wijkindeling)', '2025', 'jaarlijks', 'voorzieningen_kernen.py', 'https://www.cbs.nl', uit=['kernen.json']),
  R('lyrNet', 'laag', 'Netcongestie', 'Netbeheer Nederland (capaciteitskaart)', 'stand bij ophalen', 'kwartaal', 'netcongestie.py --opnieuw', 'https://capaciteitskaart.netbeheernederland.nl', bronnen=['net'], uit=['net.json']),
  R('lyrNetPlan', 'laag', 'Uitbreiding van het stroomnet', 'Stedin, Liander, TenneT (via provincie)', 'investeringsplannen 2025–2026', 'tweejaarlijks', 'provincie_lagen.py netuitbreiding --opnieuw', PZH, uit=['prov.json']),
  R('lyrEn', 'laag', 'Energie: hoogspanning, zon en wind', 'OpenStreetMap', 'stand bij ophalen', 'naar behoefte', 'regio_lagen.py energie --opnieuw', 'https://www.openstreetmap.org', uit=['energie.json']),
  R('lyrWarmte', 'laag', 'Goedkoopste warmteoplossing', 'PBL', 'Startanalyse 2026', 'jaarlijks', 'nieuwe_lagen.py pbl --opnieuw', 'https://www.pbl.nl/startanalyse', bronnen=['pbl']),
  R('lyrWarmNet', 'laag', 'Warmtenetten en warmtebronnen', 'Provincie Zuid-Holland', 'stand bij ophalen', 'naar behoefte', 'meer_lagen.py warmte --opnieuw', PZH, uit=['meer.json']),
  R('lyrErf', 'laag', 'Erfgoed', 'Rijksdienst voor het Cultureel Erfgoed (via PDOK)', 'stand bij ophalen', 'jaarlijks', 'erfgoed.py --opnieuw', 'https://www.pdok.nl', uit=['erfgoed.json']),
  R('lyrKer', 'laag', 'Dijken en waterkeringen', 'Waterschappen (via PDOK)', 'stand bij ophalen', 'naar behoefte', 'waterkeringen.py --opnieuw', 'https://www.pdok.nl', uit=['keringen.json'],
    noot='Niet elk waterschap levert alles aan; nakijken bij de waterschappen als er vragen komen.'),
  R('lyrBedr', 'laag', 'Bedrijventerreinen', 'Provincie Zuid-Holland (IBIS en monitor)', 'stand bij ophalen', 'jaarlijks', 'regio_lagen.py bedrijven en provincie_lagen.py bedrijven --opnieuw', PZH, uit=['bedrijventerreinen.json']),
  R('lyrNnn', 'laag', 'Natuurnetwerk Nederland', 'Provincie Zuid-Holland', 'omgevingsbeleid', 'naar behoefte', 'maak_data.py (natuur)', PZH, uit=['nnn.json'], noot='Verandert bij een herziening van het omgevingsbeleid.'),
  R('lyrN2k', 'laag', 'Natura 2000', 'RVO (via PDOK)', 'aanwijzingsbesluiten', 'naar behoefte', 'maak_data.py (natuur)', 'https://www.pdok.nl', uit=['n2k.json']),
  R('lyrOng', 'laag', 'Verkeersongevallen', 'Rijkswaterstaat (BRON)', '2022–2024', 'jaarlijks', 'extra_data.py ongevallen --opnieuw', 'https://www.rijkswaterstaat.nl', bronnen=['ongevallen']),
  R('lyrOv', 'laag', 'Buslijnen en haltes', 'Provincie Zuid-Holland (OV-lijnen en -haltes)', 'dienstregeling bij ophalen', 'jaarlijks', 'provincie_lagen.py ov --opnieuw', PZH, uit=['buslines.json', 'busstops.json'], maand=12),
  R('lyrOvV', 'laag', 'Vertrekken per halte', 'Eigen telling (GTFS van OVapi)', 'dienstregeling 2026', 'jaarlijks', 'nieuwe_lagen.py ov (GTFS_ZIP=… neerzetten)', 'https://gtfs.ovapi.nl', uit=['nieuw.json'], maand=12),
  R('lyrRail', 'laag', 'Treinverbindingen en stations', 'OpenStreetMap', 'stand bij ophalen', 'naar behoefte', 'maak_data.py (trains.py)', 'https://www.openstreetmap.org', uit=['rail.json', 'stations.json']),
  R('lyrRoads', 'laag', 'Hoofdwegennet', 'OpenStreetMap', 'stand bij ophalen', 'naar behoefte', 'maak_data.py', 'https://www.openstreetmap.org', uit=['roads.json']),
  R('lyrVz', 'laag', 'Voorzieningen (punten)', 'DUO (scholen), ZorgkaartNederland (huisartsen, apotheken), OpenStreetMap (overige)', 'december 2026', 'jaarlijks', 'voorz.py (zorg: bron-downloads/voorzieningen-check-2026/zorg-huisartsen-apotheken.json opnieuw maken; scholen: nieuwe_lagen.py school)', 'https://www.zorgkaartnederland.nl', bronnen=['zorgkaart'], uit=['voorz.json'],
    noot='Elk punt nagelopen op 21-12-2026. OpenStreetMap blijft onvolledig voor sport en buurthuizen.'),
  R('lyrLoc', 'laag', 'Locaties bij afstandsthema’s (Toon … op de kaart)', 'OpenStreetMap', 'stand bij ophalen', 'jaarlijks', 'locaties.py (nieuwe Overpass-export)', 'https://www.openstreetmap.org', uit=['locaties.json']),
  R('lyrSchool', 'laag', 'Scholen', 'DUO', 'stand bij ophalen', 'jaarlijks', 'nieuwe_lagen.py scholen --opnieuw', 'https://duo.nl/open_onderwijsdata', uit=['nieuw.json']),
  R('lyrLaad', 'laag', 'Laadpalen', 'OpenStreetMap', 'stand bij ophalen', 'jaarlijks', 'nieuwe_lagen.py laadpalen --opnieuw', 'https://www.openstreetmap.org', uit=['nieuw.json']),
  R('lyrBouw', 'laag', 'Nieuwbouw in uitvoering', 'Kadaster (BAG, via PDOK)', 'stand bij ophalen', 'kwartaal', 'nieuwe_lagen.py bouw --opnieuw', 'https://www.pdok.nl', uit=['nieuw.json']),
  R('lyrWonBouw', 'laag', 'Woningbouwlocaties (provincie)', 'Provincie Zuid-Holland', 'omgevingsbeleid', 'naar behoefte', 'meer_lagen.py woningbouw --opnieuw', PZH, uit=['meer.json']),
  R('lyrWoonBel', 'laag', 'Woonbeleid (provincie)', 'Provincie Zuid-Holland', 'omgevingsbeleid', 'naar behoefte', 'provincie_lagen.py woonbeleid --opnieuw', PZH, uit=['prov.json']),
  R('lyrKwal', 'laag', 'Kwaliteitskaart (landschap)', 'Provincie Zuid-Holland', '2024', 'naar behoefte', 'provincie_lagen.py kwaliteitskaart --opnieuw', PZH, uit=['prov.json']),
  R('lyrMolo', 'laag', 'Knelpunten in de leefomgeving', 'Provincie Zuid-Holland (Monitor Leefomgeving)', '2026', 'jaarlijks', 'provincie_lagen.py knelpunten --opnieuw', PZH, uit=['prov.json']),
  R('lyrWinkel', 'laag', 'Winkelgebieden', 'Provincie Zuid-Holland', 'stand bij ophalen', 'naar behoefte', 'provincie_lagen.py winkels --opnieuw', PZH, uit=['prov.json']),
  R('lyrBodKw', 'laag', 'Bodemkwaliteit', 'Provincie Zuid-Holland', 'stand bij ophalen', 'naar behoefte', 'provincie_lagen.py bodemkwaliteit --opnieuw', PZH, uit=['prov.json'],
    noot='Voor actuele gegevens: Omgevingsdienst Midden-Holland.'),
  R('lyrVerkDruk', 'laag', 'Verkeersdrukte', 'Provincie Zuid-Holland en Rijkswaterstaat', 'nieuwste jaar bij ophalen', 'jaarlijks', 'provincie_lagen.py verkeersdrukte --opnieuw', PZH, uit=['prov.json']),
  R('lyrFiets', 'laag', 'Fietsroutes', 'OpenStreetMap', 'stand bij ophalen', 'naar behoefte', 'meer_lagen.py fiets --opnieuw', 'https://www.openstreetmap.org', uit=['meer.json']),
  R('lyrFietsDruk', 'laag', 'Fietsdrukte', 'Provincie Zuid-Holland (NDW)', '2024', 'jaarlijks', 'meer_lagen.py fiets --opnieuw', PZH, uit=['meer.json']),
  R('lyrToer', 'laag', 'Toerisme en recreatie', 'OpenStreetMap', 'stand bij ophalen', 'naar behoefte', 'meer_lagen.py toerisme --opnieuw', 'https://www.openstreetmap.org', uit=['meer.json']),
  R('lyrSnap', 'laag', 'Regio in één oogopslag', 'Eigen kaart (OpenStreetMap en CBS)', 'november 2026', 'vast', 'geen script: staat als SNAP in src/src.html', 'https://www.openstreetmap.org', uit=[],
    noot='Alleen aanpassen als er een kern, weg of spoorlijn bijkomt.'),
  # ---- kaartlagen die live bij de bron worden opgevraagd ----
  R('achtergrond', 'laag', 'Achtergrondkaart en luchtfoto', 'Kadaster (PDOK)', 'live', 'live', 'geen: live; regiostijl.py alleen voor de kleuren', 'https://www.pdok.nl'),
  R('lyrAhn', 'laag', 'Hoogte t.o.v. NAP', 'Rijkswaterstaat en waterschappen (AHN, via PDOK)', 'live', 'live', 'geen: live', 'https://www.ahn.nl'),
  R('lyrBag', 'laag', 'Bouwjaar van gebouwen', 'Kadaster (BAG, via PDOK)', 'live', 'live', 'geen: live', 'https://www.pdok.nl'),
  R('lyrKlim', 'laag', 'Klimaat: hitte, wateroverlast, overstroming, bodemdaling', 'Klimaateffectatlas', 'live', 'live', 'geen: live; legendas.py bij een nieuwe kaart', KEA),
  R('lyrFund', 'laag', 'Fundering en droogte', 'Klimaateffectatlas (Deltares)', 'live', 'live', 'geen: live', KEA),
  R('lyrBod', 'laag', 'Veenweide en bodem', 'Provincie Zuid-Holland', 'live', 'live', 'geen: live', PZH),
  R('lyrBodBew', 'laag', 'Bodembeweging (satelliet)', 'Provincie Zuid-Holland (EGMS)', 'live (metingen 2019–2023)', 'live', 'geen: live', PZH),
  R('lyrLeef', 'laag', 'Lucht, geluid en groen', 'RIVM (Atlas Leefomgeving)', 'live', 'live', 'geen: live', 'https://www.atlasleefomgeving.nl'),
  R('lyrPlan', 'laag', 'Bestemmingsplannen', 'Ruimtelijkeplannen.nl (via PDOK)', 'bevroren sinds de Omgevingswet (2024)', 'live', 'geen: live', 'https://www.ruimtelijkeplannen.nl',
    noot='Nieuwe plannen staan in het Omgevingsloket; deze laag wordt niet meer aangevuld.'),
]


def _git_datum(pad):
  try:
    return subprocess.run(['git', 'log', '-1', '--format=%cs', '--', pad], cwd=ROOT, capture_output=True, text=True).stdout.strip() or None
  except Exception:
    return None


def verwerkt(r):
  """Laatst verwerkt: datum van ophalen van de genoemde bronnen, anders laatste commit van de bestanden in data/."""
  if r['cyclus'] == 'live': return None
  ds = []
  for b in BRONNEN:
    if b['id'] in r['bronnen']:
      d = opgehaald(b)
      if d: ds.append(d)
  if not ds:
    for u in r['uit']:
      d = _git_datum(os.path.join(ROOT, 'data', u))
      if d: ds.append(d)
  return max(ds) if ds else None


def volgende(r, d):
  """Verwachte volgende update (datum) of None."""
  if not d or r['cyclus'] not in MAANDEN or r.get('verwacht'): return None
  v = datetime.date.fromisoformat(d)
  if r['maand']:   # eerstvolgende keer dat die maand voorbij is na het verwerken
    j = v.year if v.month < r['maand'] else v.year + 1
    return datetime.date(j, r['maand'], 1).isoformat()
  m = v.month - 1 + MAANDEN[r['cyclus']]
  return datetime.date(v.year + m // 12, m % 12 + 1, 1).isoformat()


def status(r, d, vol, vandaag=None):
  vandaag = vandaag or datetime.date.today()
  if r['cyclus'] == 'live': return 'live'
  if r['cyclus'] in ('vast', 'naar behoefte'): return 'naar behoefte'
  if r.get('verwacht'): return 'actueel'
  if not vol: return 'onbekend'
  v = datetime.date.fromisoformat(vol)
  if v <= vandaag: return 'verversen'
  if (v - vandaag).days <= 92: return 'binnenkort'
  return 'actueel'


def register(vandaag=None):
  uit = []
  for r in LAGEN:
    d = verwerkt(r); vol = volgende(r, d)
    uit.append({**{k: r[k] for k in ('id', 'soort', 'naam', 'bron', 'peil', 'cyclus', 'maand', 'script', 'url', 'beheerder', 'noot', 'verwacht')},
                'verwerkt': d, 'volgende': vol, 'status': status(r, d, vol, vandaag)})
  return uit


if __name__ == '__main__':
  import collections, json
  reg = register()
  print(len(reg), 'regels', dict(collections.Counter(r['status'] for r in reg)))
  for r in reg: print(f"{r['status']:13} {r['id']:18} {r['verwerkt'] or '-':10} {r['volgende'] or '-':10} {r['naam'][:50]}")
