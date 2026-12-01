"""Lange tijdreeksen per gemeente voor de thema's -> data/trends.json (DATA.trends).

Bron: CBS 70072ned 'Regionale kerncijfers Nederland' (jaarcijfers 1995 en later),
per gemeente, plus Zuid-Holland (PV28) en Nederland (NL01).

Gemeentelijke herindelingen: vóór het fusiejaar tellen we de oude gemeenten op
(Zuidplas 2010: Moordrecht, Nieuwerkerk a/d IJssel, Zevenhuizen-Moerkapelle;
Bodegraven-Reeuwijk 2011: Bodegraven, Reeuwijk; Krimpenerwaard 2015: Bergambacht,
Nederlek, Ouderkerk, Schoonhoven, Vlist). Kleine grenscorrecties tellen niet mee.

Rekenregels per thema (zie THEMA hieronder):
- 'som'      : optellen (aantallen)
- 'deel'     : teller / noemer x factor, beide uit aantallen (dus optelbaar)
- 'gewogen'  : gemiddelde van een % of gemiddelde, gewogen naar een aantal
                (bijv. afstand naar inwoners, WOZ naar woningen)
- 'mediaan'  : alleen voor gemeenten die toen al bestonden; geen regiocijfer
De regio is op dezelfde manier uit de vijf gemeenten berekend.

Controle: het laatste jaar wordt vergeleken met het gemeentecijfer dat de kaart
nu toont (data/ref.json 'gebied'). Wijkt een thema meer dan TOLERANTIE af, dan
heeft de CBS-reeks een andere definitie en laten we het thema weg.

Eerste keer opgehaald op 1-12-2026 via de browser van de gebruiker (deze sandbox
kon CBS niet bereiken). Gebruik: python3 scripts/trends_gemeenten.py [--opnieuw]
"""
import gzip, json, os, sys, urllib.parse, urllib.request

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
RUW = os.path.join(ROOT, 'bron-downloads', 'trends-2026', 'cbs-70072ned-midden-holland.json.gz')
UIT = os.path.join(ROOT, 'data', 'trends.json')
BASE = 'https://opendata.cbs.nl/ODataApi/odata/70072ned/'
GM = ['GM0513', 'GM0627', 'GM1892', 'GM1901', 'GM1931']
VOORGANGERS = {'GM1892': ['GM0563', 'GM0567', 'GM1666'],
               'GM1901': ['GM0497', 'GM0595'],
               'GM1931': ['GM0491', 'GM0643', 'GM0644', 'GM0608', 'GM0623']}
TOLERANTIE = 0.06   # 6% verschil met het huidige kaartcijfer is te veel

B, W, H = 'TotaleBevolking_1', 'Woningvoorraad_59', 'TotaalParticuliereHuishoudens_51'
# thema-sleutel: (soort, velden, factor/gewicht, korte uitleg)
THEMA = {
    'aantal_inwoners': ('som', [B], None, 'inwoners op 1 januari'),
    'bevolkingsdichtheid_inwoners_per_km2': ('deel', [B], ('Land_218', 1), 'inwoners per km² land'),
    'percentage_personen_0_tot_15_jaar': ('deel', ['k_0Tot15Jaar_4'], (B, 100), ''),
    'percentage_personen_15_tot_25_jaar': ('deel', ['k_15Tot25Jaar_5'], (B, 100), ''),
    'percentage_personen_25_tot_45_jaar': ('deel', ['k_25Tot45Jaar_6'], (B, 100), ''),
    'percentage_personen_45_tot_65_jaar': ('deel', ['k_45Tot65Jaar_7'], (B, 100), ''),
    'percentage_personen_65_jaar_en_ouder': ('deel', ['k_65Tot80Jaar_8', 'k_80JaarOfOuder_9'], (B, 100), ''),
    'percentage_eenpersoonshuishoudens': ('deel', ['Eenpersoonshuishoudens_52'], (H, 100), ''),
    'percentage_huishoudens_met_kinderen': ('deel', ['MeerpersoonshuishoudensMetKinderen_54'], (H, 100), ''),
    'gemiddelde_huishoudsgrootte': ('gewogen', ['GemiddeldeHuishoudensgrootte_58'], H, ''),
    'geboortes_per_1000_inwoners': ('deel', ['LevendGeborenKinderen_28'], ('GemiddeldAantalInwoners_50', 1000), 'levendgeborenen per 1.000 inwoners in het jaar'),
    'omgevingsadressendichtheid': ('gewogen', ['Omgevingsadressendichtheid_222'], 'Land_218', 'gewogen naar landoppervlakte'),
    'percentage_koopwoningen': ('gewogen', ['Koopwoningen_64'], W, ''),
    'perc_huurwoningen_in_bezit_woningcorporaties': ('gewogen', ['InBezitWoningcorporatie_66'], W, ''),
    'perc_huurwoningen_in_bezit_overige_verhuurders': ('gewogen', ['InBezitOverigeVerhuurders_67'], W, ''),
    'percentage_huurwoningen': ('gewogen', ['HuurwoningenTotaal_65'], W, ''),
    'gemiddelde_woningwaarde': ('gewogen', ['GemiddeldeWOZWaardeVanWoningen_63'], W, 'tot 2007 werd de WOZ-waarde eens per vier jaar vastgesteld, vandaar de trappen'),
    'aantal_nieuwbouw_woningen': ('som', ['NieuwbouwWoningen_60'], None, 'nieuwbouwwoningen in het jaar'),
    'nieuwbouw_per_1000_woningen': ('deel', ['NieuwbouwWoningen_60'], (W, 1000), ''),
    'aantal_bedrijfsvestigingen': ('som', ['BedrijfsvestigingenTotaal_137'], None, ''),
    'bedrijven_per_1000_inwoners': ('deel', ['BedrijfsvestigingenTotaal_137'], (B, 1000), ''),
    'ww_per_1000': ('deel', ['Werkloosheid_128'], (B, 1000), ''),
    'bijstand_per_1000': ('deel', ['BijstandTotDeAOWLeeftijd_131'], (B, 1000), ''),
    'soc_ao_per_1000': ('deel', ['ArbeidsongeschiktheidTotaal_132'], (B, 1000), ''),
    'personenautos_per_huishouden': ('deel', ['PersonenautoS_170'], (H, 1), ''),
    'sl_hoog': ('gewogen', ['HboWo_84'], B, ''),
    'sl_laag': ('gewogen', ['BasisonderwijsVmboMbo1_82'], B, ''),
    'soc_vermogen': ('mediaan', ['ParticuliereHuishoudensExclStudenten_115'], None, ''),
    'huisartsenpraktijk_gemiddelde_afstand_in_km': ('gewogen', ['AfstandTotHuisartsenpraktijk_183'], B, ''),
    'huisartsenpost_gemiddelde_afstand_in_km': ('gewogen', ['AfstandTotHuisartsenpost_185'], B, ''),
    'basisonderwijs_gemiddelde_afstand_in_km': ('gewogen', ['AfstandTotSchoolBasisonderwijs_190'], B, ''),
    'kinderdagverblijf_gemiddelde_afstand_in_km': ('gewogen', ['AfstandTotKinderdagverblijf_188'], B, ''),
    'grote_supermarkt_gemiddelde_afstand_in_km': ('gewogen', ['AfstandTotGroteSupermarkt_196'], B, ''),
    'ziekenhuis_incl_buitenpolikliniek_gem_afst_in_km': ('gewogen', ['AfstandTotZiekenhuis_186'], B, ''),
    'treinstation_gemiddelde_afstand_in_km': ('gewogen', ['AfstandTotTreinstation_207'], B, ''),
    'oprit_hoofdverkeersweg_gemiddelde_afstand_in_km': ('gewogen', ['AfstandTotOpritHoofdverkeersweg_206'], B, ''),
    'bibliotheek_gemiddelde_afstand_in_km': ('gewogen', ['AfstandTotBibliotheek_200'], B, ''),
    'zwembad_gemiddelde_afstand_in_km': ('gewogen', ['AfstandTotZwembad_203'], B, ''),
}
SCHAAL = {}   # de kaart rekent WOZ en vermogen ook in 1.000 euro


def ophalen():
    def haal(url):
        with urllib.request.urlopen(url, timeout=120) as r:
            return json.load(r)
    regs = GM + sum(VOORGANGERS.values(), []) + ['PV28', 'NL01']
    filt = ' or '.join(f"RegioS eq '{r:<6}'" for r in regs)
    rijen, url = [], BASE + 'TypedDataSet?' + urllib.parse.urlencode({'$format': 'json', '$filter': filt})
    while url:
        j = haal(url); rijen += j['value']; url = j.get('odata.nextLink')
    return {'bron': 'CBS 70072ned Regionale kerncijfers Nederland', 'opgehaald': __import__('time').strftime('%Y-%m-%d'),
            'dataproperties': haal(BASE + 'DataProperties?$format=json')['value'], 'rijen': rijen}


def bewerk(R):
    T = {}
    for r in R['rijen']:
        T[(r['RegioS'].strip(), int(r['Perioden'][:4]))] = r
    jaren = sorted({j for _, j in T})

    def bron(g, j):
        """Lijst van rijen die samen gemeente g in jaar j vormen (of None)."""
        r = T.get((g, j))
        if r and r.get(B) is not None:
            return [r]
        if g in VOORGANGERS:
            rs = [T.get((v, j)) for v in VOORGANGERS[g]]
            if all(x and x.get(B) is not None for x in rs):
                return rs
        return None

    def waarde(rijen, soort, velden, extra):
        if not rijen:
            return None
        def tel(veld):
            v = [x.get(veld) for x in rijen]
            return None if any(a is None for a in v) else sum(v)
        if soort == 'som':
            return tel(velden[0])
        if soort == 'deel':
            t = [tel(v) for v in velden]
            n = tel(extra[0])
            if None in t or not n:
                return None
            return sum(t) / n * extra[1]
        if soort == 'gewogen':
            s = w = 0
            for x in rijen:
                a, b = x.get(velden[0]), x.get(extra)
                if a is None or b is None:
                    return None
                s += a * b; w += b
            return s / w if w else None
        if soort == 'mediaan':
            return rijen[0].get(velden[0]) if len(rijen) == 1 else None

    out = {'bron': R['bron'] + ' (70072ned)', 'opgehaald': R['opgehaald'], 'jaren': jaren, 'themas': {}}
    for k, (soort, velden, extra, uitleg) in THEMA.items():
        reeks = {}
        f = SCHAAL.get(k, 1)
        for g in GM:
            reeks[g] = [waarde(bron(g, j), soort, velden, extra) for j in jaren]
        # regio uit de vijf gemeenten
        reg = []
        for j in jaren:
            alle = [bron(g, j) for g in GM]
            reg.append(None if soort == 'mediaan' or not all(alle) else waarde(sum(alle, []), soort, velden, extra))
        reeks['regio'] = reg
        reeks['zh'] = [waarde([T[('PV28', j)]] if ('PV28', j) in T else None, soort, velden, extra) for j in jaren]
        reeks['nl'] = [waarde([T[('NL01', j)]] if ('NL01', j) in T else None, soort, velden, extra) for j in jaren]
        for g, v in reeks.items():
            reeks[g] = [None if x is None else round(x * f, 2) for x in v]
        gevuld = [i for i, x in enumerate(reeks['regio'] if soort != 'mediaan' else reeks['GM0513']) if x is not None]
        if len(gevuld) < 3:
            continue
        # knip lege jaren aan het begin en eind
        a, b = gevuld[0], gevuld[-1]
        out['themas'][k] = {'van': jaren[a], 'tot': jaren[b], 'r': {g: v[a:b + 1] for g, v in reeks.items()}, 'soort': soort}
        if uitleg:
            out['themas'][k]['uitleg'] = uitleg
    return out


def controle(out):
    """Vergelijk het laatste jaar met wat de kaart nu toont; te grote afwijking = weglaten."""
    try:
        ref = json.load(open(os.path.join(ROOT, 'data', 'ref.json'), encoding='utf-8')).get('gebied', {})
    except Exception:
        ref = {}
    extra = {}
    for n in ('sociaal', 'statline', 'bwextra'):
        try:
            for g, v in json.load(open(os.path.join(ROOT, 'data', n + '.json'), encoding='utf-8')).get('gebied', {}).items():
                extra.setdefault(g, {}).update(v)
        except Exception:
            pass
    try:
        kj = json.load(open(os.path.join(ROOT, 'data', 'kwb_jaar.json'), encoding='utf-8')).get('jaar', {})
    except Exception:
        kj = {}
    jaarvan = {'soc_vermogen': 2024, 'sl_hoog': 2024, 'sl_laag': 2024, 'soc_ao_per_1000': 2025}
    weg = []
    for k, t in list(out['themas'].items()):
        verschil = []
        jr = jaarvan.get(k) or kj.get(k)          # vergelijk met hetzelfde jaar als de kaart
        for g in GM:
            kaart = (ref.get(g) or {}).get(k, (extra.get(g) or {}).get(k))
            if jr and t['van'] <= jr <= t['tot']:
                laatst = t['r'][g][jr - t['van']]
            else:
                laatst = next((x for x in reversed(t['r'][g]) if x is not None), None)
            if kaart is None or laatst is None or not kaart:
                continue
            verschil.append(abs(laatst - kaart) / abs(kaart))
        t['afwijking'] = round(max(verschil), 3) if verschil else None
        if verschil and max(verschil) > TOLERANTIE:
            weg.append((k, round(max(verschil), 3)))
            del out['themas'][k]
    return weg


def main():
    if '--opnieuw' in sys.argv or not os.path.exists(RUW):
        R = ophalen()
        os.makedirs(os.path.dirname(RUW), exist_ok=True)
        with gzip.open(RUW, 'wt', encoding='utf-8') as f:
            json.dump(R, f, ensure_ascii=False)
    else:
        with gzip.open(RUW, 'rt', encoding='utf-8') as f:
            R = json.load(f)
    out = bewerk(R)
    weg = controle(out)
    with open(UIT, 'w', encoding='utf-8') as f:
        json.dump(out, f, ensure_ascii=False, separators=(',', ':'))
    print(f"data/trends.json: {len(out['themas'])} thema's, {out['jaren'][0]}–{out['jaren'][-1]}")
    for k, t in out['themas'].items():
        print(f"  {k:50s} {t['van']}–{t['tot']}  afwijking laatste jaar t.o.v. kaart: {t['afwijking']}")
    if weg:
        print('weggelaten (andere definitie dan op de kaart):', weg)


if __name__ == '__main__':
    main()
