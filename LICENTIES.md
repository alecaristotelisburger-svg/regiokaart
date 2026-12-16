# Licenties

## De code: EUPL-1.2

De regiokaart is open source onder de **European Union Public Licence 1.2** (EUPL-1.2), de licentie die de Europese Commissie en de Nederlandse overheid aanraden voor publieke code. De volledige tekst staat in [`LICENSE`](LICENSE). De EUPL is in alle officiële talen van de EU even geldig, ook in het Nederlands: <https://eur-lex.europa.eu/legal-content/NL/TXT/?uri=CELEX:32017D0863>.

Kort gezegd: je mag de kaart gratis gebruiken, kopiëren, aanpassen en weer delen, ook voor je eigen regio of gemeente. Deel je een aangepaste versie met anderen, dan doe je dat onder dezelfde licentie (of een daarmee verenigbare), zodat verbeteringen voor iedereen open blijven.

© 2026 Regio Midden-Holland. Initiatiefnemer: Alec Burger.

## Wat níet onder de EUPL valt

- **Logo en naam van Regio Midden-Holland** (`src/logo.jpg`, de naam in de kop en het logo in `og-afbeelding.png`). Die zijn van de regio. Wie de kaart kopieert, zet er een eigen logo en naam in.
- **Lettertypen** Barlow en Barlow Semi Condensed (`src/fonts/`): SIL Open Font License 1.1, zie `src/fonts/OFL.txt`.
- **Meegeleverde bibliotheken** (in het gebouwde bestand): Leaflet (BSD-2-Clause), jsPDF (MIT), MapLibre GL JS (BSD-3-Clause), maplibre-gl-leaflet (ISC).
- **Data**: de cijfers en kaartlagen houden de licentie van de bronhouder (zie hieronder).

## Data

| Bron | Licentie |
|---|---|
| CBS (StatLine, Kerncijfers wijken en buurten, Regionale Monitor Brede Welvaart) | CC BY 4.0 |
| PDOK / Kadaster (BRT, BAG, luchtfoto, gebiedsindelingen) | CC BY 4.0 of CC0 (per dataset) |
| RIVM, GGD/RIVM Gezondheidsmonitor, Atlas Leefomgeving | open data, bronvermelding |
| Klimaateffectatlas | open data, bronvermelding |
| Provincie Zuid-Holland (geodata) | CC0 of CC BY (per dataset) |
| Rijkswaterstaat (AHN, BRON-ongevallen), RVO, RCE, waterschappen | open data, bronvermelding |
| Netbeheer Nederland (capaciteitskaart) | open data, bronvermelding |
| Politie (via CBS) | open data, bronvermelding |
| OpenStreetMap | © OpenStreetMap-bijdragers, ODbL 1.0 |

Per laag staan bronhouder en adres in `scripts/bronnen.py`, `scripts/lagenregister.py` en in de kaart zelf (paneel Info, Bronnen). Controleer bij het hergebruiken de voorwaarden van de bronhouder.
