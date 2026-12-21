"""Catalogus van alle databronnen van de Regiokaart: één plek voor de datacheck (rapport_datakwaliteit.py)
en de pagina voor de data-expert (rapport_expert.py).

Per bron: wie levert het, welke tabel of welk adres, welk jaar, welk script haalt het op, waar staat het ruwe
bestand, welk bestand in data/ komt eruit, hoe vaak verversen, en bij welke thema's (sleutels of voorvoegsels) hoort het.
Bij een nieuwe bron: hier toevoegen, dan kloppen de datacheck en de expertpagina vanzelf weer.
"""
import gzip, json, os, subprocess

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))

BRONNEN = [
 dict(id='kwb', naam='Kerncijfers Wijken en Buurten', lev='CBS', wat='Bevolking, huishoudens, wonen, WOZ, bedrijven, uitkeringen, energie, afstanden tot voorzieningen; buurtgrenzen',
      tabel='PDOK wijken-en-buurten-2025 en -2024 (OGC API); CBS OData 86165NED (2025) en 85984NED (2024)', jaar='2025 (deels 2024)',
      script='kwb_jaar.py', ruw=['pdok-buurten-2025-regio.json.gz', 'pdok-gemeenten-2025-nederland.json.gz', 'cbs-kwb-86165NED-regio-en-gemeenten.json.gz', 'cbs-kwb-85984NED-regio-en-gemeenten.json.gz', 'cbs-gemeenten-2024-nederland.geojson'],
      uit=['buurten.json', 'kwb_jaar.json', 'ref.json'], ververs='jaarlijks; het CBS vult de tabel in de loop van het jaar aan (inkomen en zorg komen later)', url='https://www.cbs.nl/nl-nl/reeksen/kerncijfers-wijken-en-buurten'),
 dict(id='sociaal', naam='Sociaal domein en inkomen', lev='CBS', wat='Wmo-cliënten, jeugdzorg, armoede, laag inkomen, inkomen per inwoner',
      tabel='CBS OData 85984NED (2024) en 85618NED (2023)', jaar='2023–2024', script='extra_data.py sociaal', ruw=['cbs-sociaal-2023-2024.json.gz'], uit=['sociaal.json'],
      ververs='jaarlijks', url='https://opendata.cbs.nl/statline/#/CBS/nl/dataset/85984NED/table', voor=['soc_wmo_per_1000', 'soc_jeugdzorg_pct', 'soc_armoede_pct', 'soc_laag_inkomen_pct', 'soc_inkomen_inw']),
 dict(id='bwextra', naam='Vermogen, arbeidsongeschiktheid, broze gezondheid', lev='CBS en RIVM', wat='Mediaan vermogen, arbeidsongeschiktheidsuitkeringen, broze gezondheid 65+ en indicatoren voor brede welvaart op gemeenteniveau',
      tabel='KWB 85984NED/86165NED, GGD 50150NED (leeftijd 65+), 84780NED, 85481NED, 86211NED, 86347NED', jaar='2022–2025', script='bw_extra.py', ruw=['bw-extra-2026.json.gz'], uit=['bwextra.json', 'afgeleid/bwextra_gemeenten.json'],
      ververs='jaarlijks', url='https://opendata.cbs.nl', voor=['soc_vermogen', 'soc_ao_per_1000', 'ggd_broos65']),
 dict(id='ggd', naam='Gezondheidsmonitor Volwassenen en Ouderen', lev='RIVM en GGD’en (via CBS)', wat='Gezondheid, eenzaamheid, stress, leefstijl, woonomgeving (18+, modelschattingen per buurt)',
      tabel='50150NED op dataderden.cbs.nl', jaar='2024', script='extra_data.py gezondheid', ruw=['rivm-ggd-gezondheid-2024.json.gz'], uit=['gezondheid.json'],
      ververs='niet jaarlijks (de meest recente meting is van 2024)', url='https://www.rivm.nl/gezondheidsmonitors', pre=['ggd_']),
 dict(id='politie', naam='Geregistreerde misdrijven en overlast', lev='Politie (via CBS)', wat='Misdrijven en overlast per 1.000 inwoners',
      tabel='47018NED en 47024NED op dataderden.cbs.nl', jaar='2025', script='extra_data.py politie', ruw=['politie-misdrijven-overlast-2025.json.gz'], uit=['politie.json'],
      ververs='jaarlijks (maandcijfers beschikbaar)', url='https://data.politie.nl', pre=['pol_']),
 dict(id='statline', naam='Opleiding, arbeid en energie', lev='CBS', wat='Opleidingsniveau, nettoarbeidsparticipatie, zelfstandigen, stroomverbruik',
      tabel='86232NED, KWB 2024, 86159NED', jaar='2024', script='extra_data.py statline', ruw=['cbs-statline-extra-2024.json.gz', 'cbs-kwb-2024-gewichten.json.gz'], uit=['statline.json'],
      ververs='jaarlijks', url='https://opendata.cbs.nl', pre=['sl_']),
 dict(id='trend', naam='Verandering in vijf jaar', lev='CBS', wat='Verandering per buurt en gemeente tussen 2020 en het jaar van de kaart',
      tabel='CBS OData 84799NED (KWB 2020)', jaar='2020 → 2025', script='trend.py', ruw=['cbs-kwb-2020-regio.json.gz'], uit=['trend.json'], ververs='jaarlijks mee met de kerncijfers', url='https://opendata.cbs.nl/statline/#/CBS/nl/dataset/84799NED/table', pre=['tr_']),
 dict(id='trends', naam='Lange reeksen per gemeente', lev='CBS', wat='Reeksen 1995–nu voor 31 thema’s (blok Trend per thema)',
      tabel='CBS 70072ned Regionale kerncijfers Nederland', jaar='1995–2026', script='trends_gemeenten.py', ruw=['trends-2026/cbs-70072ned-midden-holland.json.gz'], uit=['trends.json'], ververs='jaarlijks', url='https://opendata.cbs.nl/statline/#/CBS/nl/dataset/70072ned/table', geen_thema=True),
 dict(id='prognose', naam='Regionale bevolkingsprognose', lev='CBS en PBL', wat='Inwoners per gemeente 2024–2050 met 67%-interval', tabel='85173NED', jaar='prognose 2023–2050',
      script='extra_data.py prognose', ruw=['cbs-prognose-2023-2050.json.gz'], uit=['prognose.json'], ververs='eens in de paar jaar', url='https://opendata.cbs.nl/statline/#/CBS/nl/dataset/85173NED/table', geen_thema=True),
 dict(id='pendel', naam='Woon-werkverkeer en studerende inwoners', lev='CBS', wat='Banen naar woon- en werkgemeente; leerlingen en studenten naar woongemeente',
      tabel='83628NED, 85481NED, 85701NED', jaar='pendel 2014–2024, studenten t/m 2025/26', script='pendel_onderwijs.py', ruw=[], uit=['pendel.json'], ververs='jaarlijks', url='https://opendata.cbs.nl', geen_thema=True),
 dict(id='kernen', naam='Voorzieningen per kern', lev='CBS', wat='Afstand tot en aantal voorzieningen binnen bereik per kern (CBS-wijk), gemeente, Zuid-Holland en Nederland; reeks per gemeente 2006–2025',
      tabel='86270NED (Nabijheid voorzieningen 2025, wijkcijfers) en 80305ned (Nabijheid, regionale cijfers)', jaar='2025', script='voorzieningen_kernen.py',
      ruw=['voorzieningen-2026/cbs-86270NED-wijken.json', 'voorzieningen-2026/cbs-80305ned-gemeenten.json'], uit=['kernen.json'], ververs='jaarlijks (het CBS publiceert de nabijheid rond oktober)',
      url='https://opendata.cbs.nl/statline/#/CBS/nl/dataset/86270NED/table', geen_thema=True),
 dict(id='kosten', naam='Kosten van bodemdaling (rekenhulp)', lev='Klimaateffectatlas (Deltares), Provincie Zuid-Holland, Platform Slappe Bodem, AFM, NOBV, CPB/PBL',
      wat='Funderingsscore per buurt (paalrot en verschilzetting, nu en 2050), bodemdaling uit satellietmetingen, veen gevoelig voor veenoxidatie per gemeente, geplande woningen 2026–2035 en kengetallen voor de kosten',
      tabel='WFS kea_public:BD_buurtdashboard_20260312 en nl_bodemdaling_*_v20260623; WFS geodata.zuid-holland.nl bodem:SK_BODEMDALING_VEENOXIDATIE en omgevingsbeleid:VEENWEIDEN; woningbouwprogramma 2025 (GS 3-3-2026)',
      jaar='2026', script='bodemdaling_kosten.py', ruw=['bodemdaling-2026/kea-bodemdaling-fundering-2026.json.gz', 'bodemdaling-2026/pzh-veen-regio-2026.json.gz'], uit=['kosten.json'],
      ververs='jaarlijks (nieuw woningbouwprogramma in maart; Klimaateffectatlas onregelmatig)', url='https://www.klimaateffectatlas.nl', geen_thema=True),
 dict(id='cbsmbw', naam='CBS Regionale Monitor Brede Welvaart', lev='CBS (in opdracht van BZK)',
      wat='40 indicatoren in de dimensies Hier en nu en Later per gemeente, Zuid-Holland en Nederland: waarde, marge, reeks, trend 2018–2025 en laatste verandering volgens het CBS, plaats op de ranglijst van gemeenten',
      tabel='cbs.nl/-/media/cbs/infographics/Regionale-MBW/data/ (indicator_data.csv, wiel_data.json, thema_data.json, metadata)', jaar='editie december 2026 (gegevens tot 9-11-2026)',
      script='cbs_mbw.py', ruw=['cbs-mbw-2026/cbs-regionale-mbw-2026.json.gz', 'cbs-mbw-2026/cbs-regionale-mbw-wiel-2026.json.gz', 'cbs-mbw-2026/cbs-regionale-mbw-thema-2026.json.gz'], uit=['cbsmbw.json'],
      ververs='jaarlijks (december)', url='https://www.cbs.nl/nl-nl/visualisaties/regionale-monitor-brede-welvaart', geen_thema=True),
 dict(id='lbm', naam='Leefbaarometer', lev='Rijksoverheid (via Provincie Zuid-Holland)', wat='Leefbaarheid per buurt, afwijking van het landelijk gemiddelde, en vijf dimensies',
      tabel='WFS geodata.zuid-holland.nl samenleving:GEZONDZH_LEEFBAARHEID_BUURT', jaar='2024', script='extra_data.py leefbaarometer', ruw=['leefbaarometer-2024-zh.json.gz'], uit=['leefbaarometer.json'],
      ververs='elke twee jaar', url='https://www.leefbaarometer.nl', pre=['lbm_']),
 dict(id='osrm', naam='Reistijden fiets en auto', lev='Eigen berekening op OpenStreetMap (OSRM)', wat='Fietstijd naar station en middelbare school, autotijd naar ziekenhuis, vanaf een vast punt binnen elke buurt',
      tabel='routing.openstreetmap.de (OSRM table-API)', jaar='2026', script='extra_data.py reistijd', ruw=['osrm-reistijden.json.gz'], uit=['reistijd.json'], ververs='bij grote veranderingen in het wegennet',
      url='https://routing.openstreetmap.de', voor=['rt_station', 'rt_ziekenhuis', 'rt_vo']),
 dict(id='ov', naam='OV-reistijden', lev='Eigen berekening op de dienstregeling (GTFS, OVapi)', wat='Minuten reizen naar station Gouda, Rotterdam Centraal en Utrecht Centraal om 9:00 op een dinsdag',
      tabel='gtfs.ovapi.nl/nl/gtfs-nl.zip', jaar='dienstregeling 2026', script='ov_reistijd.py', ruw=['meer-2026/gtfs-verbindingen.json.gz'], uit=['ovreis.json'], ververs='jaarlijks (nieuwe dienstregeling in december)',
      url='https://gtfs.ovapi.nl', pre=['rt_ov_']),
 dict(id='ongevallen', naam='Verkeersongevallen', lev='Rijkswaterstaat (BRON)', wat='Ongevallen met letsel of dodelijke afloop 2022–2024', tabel='WFS RWS ongevallen_2022_2024', jaar='2022–2024',
      script='extra_data.py ongevallen', ruw=['bron-ongevallen-2022-2024-regio.json.gz'], uit=['ongevallen.json'], ververs='jaarlijks', url='https://www.rijkswaterstaat.nl', pre=['ong_']),
 dict(id='pzh', naam='Thema’s van de Provincie Zuid-Holland', lev='Provincie Zuid-Holland (bron per thema: ABF/Woonzorgwijzer, TNO, SCP, Goudappel)', wat='Woonzorgwijzer, energiearmoede, SES-WOA, sociale kwetsbaarheid bij hitte, banen binnen bereik',
      tabel='WFS geodata.zuid-holland.nl (werkruimtes samenleving, energie, ruimte)', jaar='2019–2024', script='provincie_lagen.py', ruw=['provincie-2026/*.json.gz'], uit=['prov.json'], ververs='wisselend per thema',
      url='https://geodata.zuid-holland.nl', pre=['wzw_', 'ea_', 'ses_', 'hitte_', 'bereik_']),
 dict(id='pbl', naam='Startanalyse aardgasvrije buurten', lev='PBL', wat='Meerkosten van de goedkoopste warmteoplossing, energielabels van woningen (EP-online)',
      tabel='dataportaal.pbl.nl Startanalyse 2026, gemeentedata op buurtniveau', jaar='2026 (buurtindeling 2024)', script='nieuwe_lagen.py', ruw=['pbl-startanalyse-2026/*.zip'], uit=['nieuw.json'], ververs='jaarlijks',
      url='https://www.pbl.nl/startanalyse', pre=['pbl_', 'el_']),
 dict(id='net', naam='Netcongestie', lev='Netbeheer Nederland (capaciteitskaart)', wat='Ruimte op het elektriciteitsnet voor afname en invoeding per voedingsgebied', tabel='ArcGIS FeatureServer Capaciteitskaart_elektriciteitsnet_v2_afname',
      jaar='momentopname', script='netcongestie.py', ruw=['netcongestie-regio.json.gz'], uit=['net.json'], ververs='elk kwartaal', url='https://capaciteitskaart.netbeheernederland.nl', geen_thema=True),
 dict(id='osm', naam='OpenStreetMap', lev='OpenStreetMap-bijdragers (Overpass API)', wat='Wegen, spoor, stations, voorzieningen, energie-infrastructuur, laadpunten, fiets en toerisme',
      tabel='overpass-api.de', jaar='2026', script='maak_data.py, locaties.py, voorz.py, regio_lagen.py', ruw=['osm-*.json'], uit=['roads.json', 'rail.json', 'stations.json', 'locaties.json', 'voorz.json', 'energie.json'],
      ververs='naar behoefte; niet volledig', url='https://www.openstreetmap.org', geen_thema=True),
 dict(id='zorgkaart', naam='Huisartsen en apotheken', lev='ZorgkaartNederland (Patiëntenfederatie Nederland); adressen via PDOK Locatieserver', wat='Huisartsenpraktijken en apotheken in de regio voor de laag Voorzieningen, met correcties na controle op het web',
      tabel='zorgkaartnederland.nl/huisartsenpraktijk/<plaats> en /apotheek/<plaats>', jaar='december 2026', script='voorz.py', ruw=['voorzieningen-check-2026/zorg-huisartsen-apotheken.json'], uit=['voorz.json'],
      ververs='jaarlijks (via de browser ophalen; de sandbox kan Zorgkaart niet bereiken)', url='https://www.zorgkaartnederland.nl', geen_thema=True),
 dict(id='overig', naam='Overige kaartlagen', lev='RCE, waterschappen, RVO, provincie, Klimaateffectatlas, RIVM, PDOK', wat='Erfgoed, dijken, natuur, bedrijventerreinen, bodem, klimaat, leefomgeving, bestemmingsplannen (deels live als WMS)',
      tabel='PDOK, WFS/WMS van de bronhouders', jaar='wisselend', script='erfgoed.py, waterkeringen.py, regio_lagen.py, meer_lagen.py, legendas.py', ruw=[], uit=['erfgoed.json', 'keringen.json', 'bedrijventerreinen.json', 'bodem.json', 'klimaat.json', 'meer.json', 'legendas.json'],
      ververs='naar behoefte', url='https://www.pdok.nl', geen_thema=True),
]

def bron_van(key, kwb_velden=()):
    """Bij welke bron hoort een thema-sleutel?"""
    for b in BRONNEN:
        if key in b.get('voor', []): return b
    for b in BRONNEN:
        if any(key.startswith(p) for p in b.get('pre', [])): return b
    return BRONNEN[0]   # de rest komt uit de kerncijfers wijken en buurten (of is daaruit afgeleid)

def opgehaald(b):
    """Datum waarop de ruwe bestanden zijn opgehaald: het veld 'opgehaald' in het bestand, anders de laatste commit."""
    data = []
    for r in b['ruw']:
        p = os.path.join(ROOT, 'bron-downloads', r)
        if '*' in r or not os.path.exists(p): continue
        try:
            d = json.load(gzip.open(p, 'rt')) if p.endswith('.gz') else None
            if isinstance(d, dict) and d.get('opgehaald'): data.append(str(d['opgehaald'])[:10]); continue
        except Exception: pass
        try:
            s = subprocess.run(['git', 'log', '-1', '--format=%cs', '--', p], cwd=ROOT, capture_output=True, text=True).stdout.strip()
            if s: data.append(s)
        except Exception: pass
    if not data:
        for u in b['uit']:
            p = os.path.join(ROOT, 'data', u)
            try:
                s = subprocess.run(['git', 'log', '-1', '--format=%cs', '--', p], cwd=ROOT, capture_output=True, text=True).stdout.strip()
                if s: data.append(s)
            except Exception: pass
    return max(data) if data else None
