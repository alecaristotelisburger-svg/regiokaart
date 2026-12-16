# Regiokaart Midden-Holland

Interactieve kaart en kennisbank voor Bodegraven-Reeuwijk, Gouda, Krimpenerwaard, Waddinxveen en Zuidplas.

**Direct bekijken:** open `regiokaart-midden-holland.html` in Chrome of Edge.

**Verder bouwen met Claude Code:**
**Online:** https://alecaristotelisburger-svg.github.io/regiokaart/

1. Haal de map op van https://github.com/alecaristotelisburger-svg/regiokaart (of pak een zip uit), bijvoorbeeld in `Documenten/regiokaart`.
2. Open een terminal in die map en start `claude`.
3. Claude Code leest `CLAUDE.md` met de volledige overdracht. Zeg bijvoorbeeld: "Lees CLAUDE.md en bouw de kaart opnieuw."

Voor wie het zelf wil doen:

```
npm install
pip install shapely pyproj playwright && playwright install chromium
python3 scripts/maak_data.py    # ruwe downloads -> data/
python3 scripts/bouw_kaart.py   # data -> regiokaart-midden-holland.html
python3 tests/test_kaart.py     # controle
```

## Kopieer deze kaart

De regiokaart is open source onder de **EUPL-1.2** (zie `LICENSE` en `LICENTIES.md`). Elke regio of gemeente mag hem gratis kopiëren en aanpassen. Uitleg: https://alecaristotelisburger-svg.github.io/regiokaart/kopieer.html

Contact: Alec Burger, Regio Midden-Holland, aburger@regiomiddenholland.nl

Bronnen: CBS (CC BY 4.0) via PDOK, Provincie Zuid-Holland, RVO, Rijkswaterstaat (AHN), Kadaster/PDOK, © OpenStreetMap-bijdragers (ODbL).
