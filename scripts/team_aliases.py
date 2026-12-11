"""
team_aliases.py — Fælles holdnavne-aliasser for 02 (odds/rankings), 04 (resultater)
og 06 (hold_mapping). Én kanonisk nøgle pr. hold med alle kendte stavemåder.

Før lå listen kun i 02, så 04 og 06 kendte ikke fx "Athl. Bilbao" = Athletic Bilbao
(resultat manglede for Malaga-Athletic, R41).
"""
from unidecode import unidecode

# Dansk → engelsk for de mest almindelige landshold-navne.
# Bruges som elo_name på nye entries, så TheSportsDB kan finde dem.
# Tilføj nye lande her hvis nødvendigt.
DAN_TO_ENG_LAND: dict[str, str] = {
    'Albanien': 'Albania', 'Algeriet': 'Algeria', 'Angola': 'Angola',
    'Argentina': 'Argentina', 'Armenien': 'Armenia', 'Australien': 'Australia',
    'Belgien': 'Belgium', 'Bolivia': 'Bolivia', 'Bosnien': 'Bosnia and Herzegovina',
    'Brasilien': 'Brazil', 'Bulgarien': 'Bulgaria', 'Canada': 'Canada',
    'Chile': 'Chile', 'Colombia': 'Colombia', 'Costa Rica': 'Costa Rica',
    'Cypern': 'Cyprus', 'Danmark': 'Denmark', 'Ecuador': 'Ecuador',
    'Egypten': 'Egypt', 'El Salvador': 'El Salvador', 'England': 'England',
    'Estland': 'Estonia', 'Finland': 'Finland', 'Frankrig': 'France',
    'Georgien': 'Georgia', 'Ghana': 'Ghana', 'Gibraltar': 'Gibraltar',
    'Grækenland': 'Greece', 'Holland': 'Netherlands', 'Honduras': 'Honduras',
    'Ungarn': 'Hungary', 'Irland': 'Ireland', 'Island': 'Iceland',
    'Israel': 'Israel', 'Italien': 'Italy', 'Elfenbenskysten': 'Ivory Coast',
    'Jamaica': 'Jamaica', 'Japan': 'Japan', 'Jordan': 'Jordan',
    'Kazakhstan': 'Kazakhstan', 'Kenya': 'Kenya', 'Kroatien': 'Croatia',
    'Letland': 'Latvia', 'Litauen': 'Lithuania', 'Lituaen': 'Lithuania',
    'Luxembourg': 'Luxembourg', 'Mali': 'Mali', 'Mexico': 'Mexico',
    'Moldova': 'Moldova', 'Montenegro': 'Montenegro', 'Marokko': 'Morocco',
    'Mozambique': 'Mozambique', 'New Zealand': 'New Zealand', 'Nicaragua': 'Nicaragua',
    'Nigeria': 'Nigeria', 'Nordirland': 'Northern Ireland',
    'Nordmakedonien': 'North Macedonia', 'Norge': 'Norway',
    'Panama': 'Panama', 'Paraguay': 'Paraguay', 'Peru': 'Peru',
    'Polen': 'Poland', 'Portugal': 'Portugal', 'Qatar': 'Qatar',
    'Rumænien': 'Romania', 'Rusland': 'Russia', 'San Marino': 'San Marino',
    'Saudi Arabien': 'Saudi Arabia', 'Senegal': 'Senegal',
    'Serbien': 'Serbia', 'Skotland': 'Scotland', 'Slovakiet': 'Slovakia',
    'Slovenien': 'Slovenia', 'Spanien': 'Spain', 'Sverige': 'Sweden',
    'Schweiz': 'Switzerland', 'Sydafrika': 'South Africa', 'Sydkorea': 'South Korea',
    'Tjekkiet': 'Czech Republic', 'Tunesien': 'Tunisia', 'Tyrkiet': 'Turkey',
    'Tyskland': 'Germany', 'USA': 'USA', 'Ukraine': 'Ukraine',
    'Uruguay': 'Uruguay', 'Uzbekistan': 'Uzbekistan', 'Venezuela': 'Venezuela',
    'Wales': 'Wales', 'Østrig': 'Austria',
    # Afkortede/alternative stavemåder
    'Bosnien-Hercegovina': 'Bosnia and Herzegovina',
    'Nordmakedonien': 'North Macedonia', 'Makedonien': 'North Macedonia',
    'Elfenbenskysten': 'Ivory Coast', 'Côte d\'Ivoire': 'Ivory Coast',
}

TEAM_ALIASES = {
    'FC København':       ['FC København','F.C. København','FC Copenhagen','Copenhagen','FCK','FC Kbh'],
    'Brøndby':            ['Brøndby IF','Brøndby','Brondby IF','Brondby','BIF'],
    'FC Midtjylland':     ['FC Midtjylland','Midtjylland','FCM'],
    'FC Nordsjælland':    ['FC Nordsjælland','Nordsjælland','FC Nordsjaelland','FCN'],
    'AGF':                ['AGF','Aarhus GF','Aarhus','AGF Aarhus'],
    'OB':                 ['OB','Odense Boldklub','Odense BK'],
    'Silkeborg IF':       ['Silkeborg IF','Silkeborg'],
    'Randers FC':         ['Randers FC','Randers'],
    'Sønderjyske':        ['Sønderjyske','SønderjyskE','Sonderjyske'],
    'Viborg FF':          ['Viborg FF','Viborg'],
    'Lyngby BK':          ['Lyngby BK','Lyngby'],
    'Vejle BK':           ['Vejle BK','Vejle'],
    'HB Køge':            ['HB Køge'],
    'Hvidovre IF':        ['Hvidovre IF','Hvidovre'],
    'AaB':                ['AaB','Aalborg BK','Aalborg'],
    'AC Horsens':         ['AC Horsens','Horsens'],
    'Esbjerg':            ['Esbjerg','Esbjerg FB'],
    'Manchester City':    ['Manchester City','Man City','ManCity'],
    'Manchester United':  ['Manchester United','Man Utd','Man United','Manchester Utd'],
    # Klubnavne der afviger fra ranking-kilderne (Opta / ClubElo) — fundet ved
    # gennemgang af alle sæson 4-klubhold mod Opta Power Rankings (okt. 2026).
    'Mönchengladbach':    ['Mönchengladbach','Gladbach','Borussia Mönchengladbach',"Borussia M'gladbach",'Borussia VfL Mönchengladbach'],
    'Røde Stjerne':       ['Røde Stjerne','Crvena Zvezda','Crvena zvezda','FK Crvena Zvezda','Red Star Belgrade','FK Crvena zvezda Beograd'],
    'La Coruña':          ['La Coruña','Deportivo La Coruña','Deportivo de A Coruña','RC Deportivo de A Coruña','Deportivo'],
    'AIK Stockholm':      ['AIK Stockholm','AIK','AIK Fotboll'],
    'AZ Alkmaar':         ['AZ Alkmaar','AZ'],
    'Nijmegen':           ['Nijmegen','NEC','NEC Nijmegen'],
    'Royale Union SG':    ['Royale Union SG','Union Saint-Gilloise','Royale Union Saint-Gilloise','R. Union SG','Union SG'],
    'Sherif Tiraspol':    ['Sherif Tiraspol','Sheriff Tiraspol','FK Sheriff Tiraspol'],
    'Arsenal':            ['Arsenal','Arsenal FC'],
    'Chelsea':            ['Chelsea','Chelsea FC'],
    'Liverpool':          ['Liverpool','Liverpool FC'],
    'Tottenham':          ['Tottenham','Tottenham Hotspur','Spurs'],
    'Newcastle United':   ['Newcastle United','Newcastle'],
    'Brighton':           ['Brighton','Brighton and Hove Albion'],
    'West Ham':           ['West Ham','West Ham United'],
    'Nottingham Forest':  ['Nottingham Forest','Nottm Forest','Forest','Nottingham'],
    'Bournemouth':        ['Bournemouth','AFC Bournemouth'],
    'Fulham':             ['Fulham','Fulham FC'],
    'Crystal Palace':     ['Crystal Palace','Palace'],
    'Leicester City':     ['Leicester City','Leicester'],
    'Aston Villa':        ['Aston Villa','Villa'],
    'Leeds United':       ['Leeds United','Leeds'],
    'Sheffield United':   ['Sheffield United','Sheffield Utd'],
    'Sheffield Wednesday':['Sheffield Wednesday','Sheffield Wed','Sheffield Weds'],
    'Cambridge Utd.':     ['Cambridge Utd.','Cambridge United','Cambridge Utd','Cambridge'],
    'Fenerbahce':         ['Fenerbahce','Fenerbahçe','Fenerbahce SK'],
    'Wolverhampton':      ['Wolverhampton','Wolves','Wolverhampton Wanderers'],
    'Everton':            ['Everton'],
    'Brentford':          ['Brentford'],
    'Southampton':        ['Southampton'],
    'Real Madrid':        ['Real Madrid','Real Madrid CF'],
    'Barcelona':          ['Barcelona','FC Barcelona'],
    'Atlético Madrid':    ['Atlético Madrid','Atletico Madrid','Atletico de Madrid','Atletico'],
    'Athletic Bilbao':    ['Athletic Bilbao','Athletic Club','Athletic Club Bilbao','Athl. Club','Athl. Bilbao'],
    'Real Betis':         ['Real Betis','Betis'],
    'Villarreal':         ['Villarreal','Villarreal CF'],
    'Real Sociedad':      ['Real Sociedad'],
    'Sevilla':            ['Sevilla','Sevilla FC'],
    'Valencia':           ['Valencia','Valencia CF'],
    'Girona':             ['Girona','Girona FC'],
    'Osasuna':            ['Osasuna','CA Osasuna'],
    'Espanyol':           ['Espanyol','RCD Espanyol'],
    'Celta Vigo':         ['Celta Vigo','Celta de Vigo','Celta'],
    'Vallecano':          ['Rayo Vallecano','Rayo','Vallecano'],
    'Mallorca':           ['Mallorca','Mallorca FC'],
    'Bayern München':     ['Bayern München','Bayern Munich','FC Bayern München','FC Bayern Munich','Bayern'],
    'Borussia Dortmund':  ['Borussia Dortmund','Dortmund','BVB'],
    'RB Leipzig':         ['RB Leipzig','Leipzig','RasenBallsport Leipzig'],
    'Leverkusen':         ['Bayer Leverkusen','Leverkusen','Bayer 04 Leverkusen'],
    'Eintracht Frankfurt':['Eintracht Frankfurt','Frankfurt','Eintracht'],
    'Stuttgart':          ['VfB Stuttgart','Stuttgart'],
    'Werder Bremen':      ['Werder Bremen','Werder','SV Werder Bremen','Bremen'],
    'FC Köln':            ['FC Köln','Köln','1. FC Köln'],
    'Union Berlin':       ['Union Berlin','1. FC Union Berlin'],
    'Mainz':              ['Mainz','Mainz 05','1. FSV Mainz 05'],
    'HSV Hamburg':        ['HSV Hamburg','Hamburger SV','HSV','Hamburg'],
    'FC St. Pauli':       ['FC St. Pauli','St. Pauli'],
    'Freiburg':           ['Freiburg','SC Freiburg'],
    'Hoffenheim':         ['TSG Hoffenheim','Hoffenheim','1899 Hoffenheim'],
    'Wolfsburg':          ['Wolfsburg','VFL Wolfsburg'],
    'AC Milan':           ['AC Milan','Milan'],
    'Inter':              ['Inter Milan','Inter','Internazionale','FC Internazionale'],
    'Juventus':           ['Juventus','Juventus FC'],
    'Napoli':             ['Napoli','SSC Napoli'],
    'Roma':               ['Roma','AS Roma'],
    'Lazio':              ['Lazio','SS Lazio'],
    'Atalanta':           ['Atalanta','Atalanta BC'],
    'Fiorentina':         ['Fiorentina','ACF Fiorentina'],
    'Paris Saint-Germain':['Paris Saint-Germain','PSG','Paris SG','Paris Saint Germain'],
    'Marseille':          ['Marseille','Olympique Marseille','Olympique de Marseille'],
    'Lyon':               ['Lyon','Olympique Lyonnais'],
    'Monaco':             ['Monaco','AS Monaco'],
    'Lille':              ['Lille','Lille OSC','LOSC Lille'],
    'Benfica':            ['Benfica','SL Benfica'],
    'Sporting CP':        ['Sporting CP','Sporting Lisbon','Sporting'],
    'Porto':              ['Porto','FC Porto'],
    'Ajax':               ['Ajax','AFC Ajax'],
    'Feyenoord':          ['Feyenoord','Feyenoord Rotterdam'],
    'PSV':                ['PSV','PSV Eindhoven'],
    'Club Brugge':        ['Club Brugge','Club Brugge KV','Brugge'],
    'Celtic':             ['Celtic','Celtic FC'],
    'Rangers':            ['Rangers','Rangers FC'],
    'Galatasaray':        ['Galatasaray','Galatasaray SK'],
    'Fenerbahçe':         ['Fenerbahçe','Fenerbahce'],
    'Bodø/Glimt':         ['Bodø/Glimt','Bodo/Glimt','FK Bodø/Glimt'],
    'Danmark':            ['Danmark','Denmark','DEN'],
    'England':            ['England','ENG'],
    'Frankrig':           ['Frankrig','France','FRA'],
    'Tyskland':           ['Tyskland','Germany','GER'],
    'Spanien':            ['Spanien','Spain','ESP'],
    'Italien':            ['Italien','Italy','ITA'],
    'Holland':            ['Holland','Netherlands','NED'],
    'Grækenland':         ['Grækenland','Greece','GRE'],
    'Færøerne':           ['Færøerne','Faroe Islands','Faroes','Faeroerne'],
    'Sydkorea':           ['Sydkorea','South Korea','Korea Republic'],
    'Portugal':           ['Portugal','POR'],
    'Belgien':            ['Belgien','Belgium','BEL'],
    'Sverige':            ['Sverige','Sweden','SWE'],
    'Norge':              ['Norge','Norway','NOR'],
    'Schweiz':            ['Schweiz','Switzerland','SUI'],
    'Østrig':             ['Østrig','Austria','AUT'],
    # VM-hold (daniserede navne)
    'Kroatien':           ['Kroatien','Croatia','CRO'],
    'Ghana':              ['Ghana','GHA'],
    'Panama':             ['Panama','PAN'],
    'Colombia':           ['Colombia','COL'],
    'Algeriet':           ['Algeriet','Algeria','ALG','Algeria'],
    'Brasilien':          ['Brasilien','Brazil','BRA','Brasil'],
    'Japan':              ['Japan','JPN'],
    'Sydafrika':          ['Sydafrika','South Africa','RSA'],
    'Canada':             ['Canada','CAN'],
    'Senegal':            ['Senegal','SEN'],
    'Tunesien':           ['Tunesien','Tunisia','TUN'],
    'Egypten':            ['Egypten','Egypt','EGY'],
    'Iran':               ['Iran','IRN'],
    'Australien':         ['Australien','Australia','AUS'],
    'Marokko':            ['Marokko','Morocco','MAR'],
    'Cameroun':           ['Cameroun','Cameroon','CMR'],
    'Elfenbenskysten':    ['Elfenbenskysten','Ivory Coast','Côte d\'Ivoire','CIV'],
    'USA':                ['USA','United States','United States of America','USMNT'],
    'Mexico':             ['Mexico','MEX'],
    'Ecuador':            ['Ecuador','ECU'],
    'Qatar':              ['Qatar','Katar','QAT'],
    'Saudi-Arabien':      ['Saudi-Arabien','Saudi Arabia','KSA','KSA'],
    'Bosnien':            ['Bosnien','Bosnia and Herzegovina','Bosnia','BIH'],
    'Uzbekistan':         ['Uzbekistan','UZB'],
    'Argentina':          ['Argentina','ARG'],
    'Østrig':             ['Østrig','Austria','AUT'],
    'Tjekkiet':           ['Tjekkiet','Czech Republic','Czechia','CZE'],
    'Tyrkiet':            ['Tyrkiet','Turkey','Türkiye','Turkiye','TUR'],
    # Nordiske klub-hold (Superettan, Veikkausliiga, OBOS-ligaen, Meistriliiga)
    'Varbergs BOIS':      ['Varbergs BOIS','Varberg','Varbergs BoIS'],
    'Östers IF':          ['Östers IF','Osters IF','Öster'],
    'HJK Helsinki':       ['HJK Helsinki','HJK','Helsingin Jalkapalloklubi'],
    'KuPS':               ['KuPS','Kuopion Palloseura','FC KuPS','KuPS Kuopio','Kuopio'],
    'Strømsgodset':       ['Strømsgodset','Stroemsgodset','IK Strømsgodset','Stromsgodset'],
    'Odds BK':            ['Odds BK','Odds','SK Odd','Odd Grenland','Odd'],
    'Levadia Tallinn':    ['Levadia Tallinn','FCI Levadia','Levadia','FC Levadia','FCI Levadia Tallinn'],
    'Flora Tallinn':      ['Flora Tallinn','FC Flora','Flora','FC Flora Tallinn'],
    'Malaga':             ['Malaga','Málaga','Málaga CF','Malaga CF'],
    'Universitatea Craiova': ['Universitatea Craiova','Univ. Craiova','U Craiova','CS Universitatea Craiova','Universitatea Craiova 1948'],
}

# Forkortelser i kuponens/feeds' holdnavne ("Athl. Club", "Atl. Madrid", "Manchester Utd.")
ABBR = {'athl': 'athletic', 'atl': 'atletico', 'utd': 'united'}


def norm(s):
    s = unidecode(str(s)).lower().replace('\u200b', '')
    for ch in ('-', '/', '.'):
        s = s.replace(ch, ' ')
    s = s.replace("'", '').replace('`', '')
    return ' '.join(s.split())


def expand_abbr(n):
    return ' '.join(ABBR.get(t, t) for t in n.split())


_INDEX = {}
def _build_index():
    _INDEX.clear()
    for canon, al in TEAM_ALIASES.items():
        for v in [canon] + list(al):
            for k in (norm(v), expand_abbr(norm(v))):
                _INDEX.setdefault(k, canon)


def canonical(name):
    """Kanonisk nøgle for et holdnavn (inkl. udvidede forkortelser), ellers None."""
    if not _INDEX:
        _build_index()
    n = norm(name)
    return _INDEX.get(n) or _INDEX.get(expand_abbr(n))


def known_names(name):
    """Alle kendte stavemåder for holdet (tom liste hvis ukendt)."""
    c = canonical(name)
    return list(dict.fromkeys([c] + list(TEAM_ALIASES.get(c, [])))) if c else []


# ── Navnebibliotek (data/team_names.csv) ─────────────────────────────────
# Én række pr. kuponnavn, én kolonne pr. kilde med kildens eget navn for holdet.
# Bygges af tools/build_team_names.py; pipelinen lærer selv nye navne ved sikre
# kampmatch (begge hold i samme kamp). "-" = findes ikke hos kilden.
# Manuelle rettelser i filen vinder altid (udfyldte celler overskrives aldrig).
import os as _os
LIB_PATH = _os.path.join(_os.path.dirname(_os.path.dirname(_os.path.abspath(__file__))),
                         'data', 'team_names.csv')
SOURCES = ['clubelo', 'opta', 'oddsapi', 'bzzoiro', 'n20', 'natelo']
LIB_COLS = ['navn', 'type', 'sidst_set'] + SOURCES + ['opta_id', 'note']
_LIB = None
_LEARNED = {}   # (navn, kilde) -> kildenavn


def _load_lib():
    global _LIB
    if _LIB is not None:
        return _LIB
    _LIB = {}
    try:
        import csv
        with open(LIB_PATH, encoding='utf-8', newline='') as f:
            for r in csv.DictReader(f):
                if r.get('navn'):
                    _LIB[r['navn']] = r
    except FileNotFoundError:
        pass
    # Bibliotekets navne bliver også almindelige aliaser (så 02/04/06 kender dem)
    for navn, r in _LIB.items():
        names = [r.get(s, '') for s in SOURCES]
        names = [x for x in names if x and x != '-']
        if not names:
            continue
        key = canonical(navn) or navn
        al = TEAM_ALIASES.setdefault(key, [key])
        for x in [navn] + names:
            if x not in al:
                al.append(x)
    _build_index()
    return _LIB


def source_name(name, source):
    """Kildens navn for holdet: str, '-' (findes ikke hos kilden) eller None (ukendt)."""
    lib = _load_lib()
    r = lib.get(str(name).strip())
    if r is None:
        c = canonical(name)
        r = lib.get(c) if c else None
    v = (r or {}).get(source, '') or _LEARNED.get((name, source), '')
    return v or None


def source_value(name, col):
    r = _load_lib().get(str(name).strip()) or {}
    return r.get(col) or None


def learn(name, source, src_name):
    """Gem kildens navn for holdet (kun hvis cellen er tom). Kaldes ved sikre kampmatch."""
    name, src_name = str(name).strip(), str(src_name).strip()
    if not name or not src_name or source not in SOURCES:
        return
    r = _load_lib().get(name)
    if r and r.get(source):
        return
    _LEARNED.setdefault((name, source), src_name)


def save_learned(log=print):
    """Skriv lærte navne til biblioteket (nye rækker oprettes efter behov)."""
    if not _LEARNED:
        return 0
    import csv
    lib = _load_lib()
    n = 0
    for (name, source), v in _LEARNED.items():
        r = lib.setdefault(name, {c: '' for c in LIB_COLS} | {'navn': name})
        if not r.get(source):
            r[source] = v
            n += 1
            log(f'  📚 Navnebibliotek: {name} -> {source}: {v}')
    rows = list(lib.values())
    with open(LIB_PATH, 'w', encoding='utf-8', newline='') as f:
        w = csv.DictWriter(f, fieldnames=LIB_COLS, extrasaction='ignore')
        w.writeheader()
        for r in rows:
            w.writerow({c: r.get(c, '') for c in LIB_COLS})
    _LEARNED.clear()
    return n

_load_lib()   # berig TEAM_ALIASES med navnebiblioteket ved import
