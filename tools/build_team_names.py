#!/usr/bin/env python3
"""
tools/build_team_names.py — Bygger/udvider navnebiblioteket data/team_names.csv.

Én række pr. holdnavn fra kuponen (alle sæsoner + hold_mapping) og én kolonne
pr. kilde med det navn, kilden selv bruger:

  clubelo  opta (+ opta_id)  oddsapi  bzzoiro  n20  natelo

Udfyldte celler røres ALDRIG (manuelle rettelser vinder). "-" = holdet findes
ikke hos kilden (så pipelinen ikke gætter). Kun sikre fund skrives:
  * kampmatch: begge hold i samme kamp på kampdatoen (N20, Bzzoiro)
  * eksakt navnematch efter normalisering mod kildens holdliste
Usikre forslag (fuzzy, tvetydige Opta-navne) skrives til
data/team_names_tjek.csv til manuel vurdering — de bruges ikke automatisk.

Kilder: --sources clubelo,opta,natelo,n20 (ingen nøgle) og bzzoiro,oddsapi
(kræver BZZOIRO_TOKEN / ODDS_API_KEY — køres via workflowen "Navnebibliotek").
"""
import os, sys, re, json, time, html, argparse, datetime as dt
from collections import Counter, defaultdict

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(ROOT, 'scripts'))
import pandas as pd
import requests
from rapidfuzz import fuzz
from team_aliases import (known_names, expand_abbr, DAN_TO_ENG_LAND,
                          LIB_PATH, LIB_COLS, SOURCES)
from bzzoiro import Bzzoiro

DATA = os.path.join(ROOT, 'data')
TJEK_PATH = os.path.join(DATA, 'team_names_tjek.csv')
UA = {'User-Agent': 'Mozilla/5.0'}
NATIONAL_LEAGUES = {'Landskamp', 'VM', 'Nations League', 'FWC', 'EUR', 'U21', 'INT', 'Int'}
CLUB_ONLY, NAT_ONLY = {'clubelo', 'opta'}, {'natelo'}
nn = Bzzoiro._norm            # fjerner tegn og "fc/afc/cf/..." — samme som Bzzoiro-match


# ── Vores holdnavne ───────────────────────────────────────────────────────
wm = pd.read_csv(os.path.join(DATA, 'weekly_matches.csv'))
hm = json.load(open(os.path.join(DATA, 'hold_mapping.json'), encoding='utf-8'))
HM_ELO = {}
for e in hm:
    if e.get('name') and e.get('elo_name'):
        HM_ELO.setdefault(e['name'], e['elo_name'])
try:
    ODDS_AL = json.load(open(os.path.join(DATA, 'odds_aliases.json'), encoding='utf-8'))
except Exception:
    ODDS_AL = {}
natelo_names = pd.read_csv(os.path.join(DATA, 'national_elo.csv'))['name'].tolist()
_nat_norm = {nn(x) for x in natelo_names}


def cands(name):
    """Alle stavemåder vi kender for et holdnavn (vores navn først)."""
    out = [name, HM_ELO.get(name), ODDS_AL.get(name), DAN_TO_ENG_LAND.get(name)]
    out += known_names(name)
    for x in list(out):
        if x:
            out += known_names(x)
    out = [x for x in dict.fromkeys(o for o in out if o)]
    return out + [expand_abbr(x.lower()) for x in out if expand_abbr(x.lower()) != x.lower()]


teams = {}
for _, r in wm.iterrows():
    for t in (r['home_team'], r['away_team']):
        if isinstance(t, str) and t.strip():
            d = teams.setdefault(t, {'seen': (0, 0), 'leagues': Counter()})
            d['seen'] = max(d['seen'], (int(r['season']), int(r['round'])))
            d['leagues'][str(r.get('league'))] += 1
for e in hm:
    teams.setdefault(e['name'], {'seen': (0, 0), 'leagues': Counter()})


def team_type(name):
    if name in DAN_TO_ENG_LAND or HM_ELO.get(name) in DAN_TO_ENG_LAND.values():
        return 'land'
    if any(nn(c) in _nat_norm for c in cands(name)[:4]):
        lg = teams[name]['leagues']
        if not lg or sum(v for k, v in lg.items() if k in NATIONAL_LEAGUES) >= sum(lg.values()) / 2:
            return 'land'
    return 'klub'


# ── Bibliotek ind/ud ──────────────────────────────────────────────────────
def load_lib():
    if os.path.exists(LIB_PATH):
        df = pd.read_csv(LIB_PATH, dtype=str, keep_default_na=False)
    else:
        df = pd.DataFrame(columns=LIB_COLS)
    for c in LIB_COLS:
        if c not in df.columns:
            df[c] = ''
    lib = {r['navn']: dict(r) for _, r in df.iterrows()}
    for t, d in teams.items():
        row = lib.setdefault(t, {c: '' for c in LIB_COLS} | {'navn': t})
        if not row.get('type'):
            row['type'] = team_type(t)
        if d['seen'][0]:
            row['sidst_set'] = f"S{d['seen'][0]}R{d['seen'][1]}"
    return lib


def save_lib(lib):
    df = pd.DataFrame(list(lib.values()))[LIB_COLS]
    df['_s'] = df['sidst_set'].str.extract(r'S(\d+)R(\d+)').fillna(0).astype(int).apply(
        lambda x: x[0] * 100 + x[1], axis=1)
    df = df.sort_values(['_s', 'navn'], ascending=[False, True]).drop(columns='_s')
    df.to_csv(LIB_PATH, index=False)


tjek = []   # (navn, sidst_set, kilde, forslag, score, alternativer)


def set_cell(lib, name, src, value, how, extra=None):
    row = lib[name]
    if row.get(src):
        return False
    row[src] = value
    if extra:
        for k, v in extra.items():
            if not row.get(k):
                row[k] = v
    stats[src][how] += 1
    return True


stats = defaultdict(Counter)


# ── Navnematch mod en holdliste ───────────────────────────────────────────
def name_match(lib, src, names, scores=None, only=None):
    """Eksakt match (normaliseret) -> skrives; ellers fuzzy-forslag -> tjek-listen.
    scores: valgfri {kildenavn: tal} til at vælge mellem tvetydige navne (Opta)."""
    idx = defaultdict(list)
    for x in names:
        if x and nn(x):
            idx[nn(x)].append(x)
    keys = list(idx)
    for name, row in lib.items():
        if row.get(src):
            continue
        if only and row['type'] != only:
            continue
        cs = [nn(c) for c in cands(name) if nn(c)]
        hit = next((idx[k] for k in cs if k in idx), None)
        if hit:
            uniq = list(dict.fromkeys(hit))
            if len(uniq) == 1:
                set_cell(lib, name, src, uniq[0], 'eksakt')
                continue
            if scores:   # samme navn hos flere hold: vælg det stærkeste, men lad dig se det
                uniq.sort(key=lambda x: -scores.get(x, 0))
            tjek.append((name, row.get('sidst_set', ''), src, uniq[0], 'flere',
                         ' | '.join(uniq[1:4])))
            continue
        best = []
        for c in cs:
            for k in keys:
                s = max(fuzz.token_sort_ratio(c, k), fuzz.ratio(c, k))
                if (c in k or k in c) and min(len(c), len(k)) >= 4:
                    s = max(s, 86)
                if s >= 80:
                    best.append((s, idx[k][0]))
        best = sorted(dict((v, s) for s, v in sorted(best)).items(), key=lambda x: -x[1])
        if best:
            tjek.append((name, row.get('sidst_set', ''), src, best[0][0], round(best[0][1]),
                         ' | '.join(f'{v} ({s:.0f})' for v, s in best[1:3])))


# ── Kampmatch (begge hold på kampdatoen) ─────────────────────────────────
def pair_match(lib, src, events_on):
    """events_on(date) -> [(hjemme, ude)]. Skriver navne fra entydige kampmatch."""
    found = defaultdict(Counter)
    m = wm[wm['date'].astype(str).str.match(r'\d{4}-\d{2}-\d{2}')]
    bz = Bzzoiro('', variants=cands)
    for _, r in m.iterrows():
        h, a = r['home_team'], r['away_team']
        d0 = dt.date.fromisoformat(str(r['date'])[:10])
        best = (0, None)
        for d in (d0, d0 - dt.timedelta(days=1), d0 + dt.timedelta(days=1)):
            for eh, ea in events_on(d.isoformat()):
                direct = min(bz._score(h, eh), bz._score(a, ea))
                swap = min(bz._score(h, ea), bz._score(a, eh))
                if direct >= swap and direct > best[0]:
                    best = (direct, (eh, ea))
                elif swap > direct and swap > best[0]:
                    best = (swap, (ea, eh))
            if best[0] >= 85:
                break
        if best[0] >= 85:
            found[h][best[1][0]] += 1
            found[a][best[1][1]] += 1
    seen = set()
    for t, c in found.items():
        v, n = c.most_common(1)[0]
        seen.add(v)
        if len(c) > 1:
            tjek.append((t, lib[t].get('sidst_set', ''), src, v, f'kamp {n}/{sum(c.values())}',
                         ' | '.join(x for x in c if x != v)))
        elif t in lib:
            set_cell(lib, t, src, v, 'kampmatch')
    return seen


# ── Kilder ────────────────────────────────────────────────────────────────
def src_clubelo(lib):
    r = requests.get('https://clubelo.com/', headers=UA, timeout=40)
    names, scores = [], {}
    for tr in re.findall(r'<tr>(.*?)</tr>', r.text, re.S):
        mm = re.search(r'<a href="/([^"]+)"><span class="NonAst">[^<]*</span><span class="Ast">'
                       r'([^<]+)</span></a></td><td class="r">(\d+)<', tr)
        if mm:
            nm = html.unescape(mm.group(2)).strip()
            names.append(nm)
            scores[nm] = int(mm.group(3))
    print(f'ClubElo: {len(names)} hold')
    name_match(lib, 'clubelo', names, scores, only='klub')


def src_opta(lib):
    d = requests.get('https://dataviz.theanalyst.com/opta-power-rankings/pr-reference.json',
                     headers=UA, timeout=60).json()
    print(f'Opta: {len(d)} hold')
    by = defaultdict(list)      # navn -> [(rating, id, officielt navn)]
    for x in d:
        for k in ('contestantName', 'contestantShortName', 'contestantClubName'):
            if x.get(k):
                by[x[k]].append((x.get('currentRating') or 0, x['contestantId'], x['contestantName']))
    # Ét navn = én klub: tvetydige navne går til tjek-listen med alternativerne
    names = list(by)
    idx = defaultdict(set)
    for nm, lst in by.items():
        for rating, cid, off in lst:
            idx[nn(nm)].add((rating, cid, off))
    for name, row in lib.items():
        if row.get('opta') or row['type'] != 'klub':
            continue
        cs = [nn(c) for c in cands(name) if nn(c)]
        hit = next((idx[k] for k in cs if k in idx), None)
        if not hit:
            continue
        hit = sorted(hit, reverse=True)
        # Samme navn hos flere klubber: tag den klart stærkeste (>= 10 ratingpoint
        # foran, fx Barcelona ESP 99 vs Barcelona SC 81); ellers til manuel tjek.
        if len({h[1] for h in hit}) == 1 or hit[0][0] - hit[1][0] >= 10:
            set_cell(lib, name, 'opta', hit[0][2], 'eksakt', {'opta_id': hit[0][1]})
        else:
            tjek.append((name, row.get('sidst_set', ''), 'opta', f'{hit[0][2]} [{hit[0][1]}] ({hit[0][0]:.0f})',
                         'flere', ' | '.join(f'{h[2]} [{h[1]}] ({h[0]:.0f})' for h in hit[1:4])))
    # resten: fuzzy-forslag
    name_match(lib, 'opta', names, only='klub')


def src_natelo(lib):
    name_match(lib, 'natelo', natelo_names, only='land')


N20_CACHE = os.environ.get('N20_CACHE', '')


def src_n20(lib):
    def ev(day):
        p = os.path.join(N20_CACHE, f'n20_{day}.json') if N20_CACHE else ''
        if p and os.path.exists(p):
            j = json.load(open(p))
        else:
            try:
                r = requests.get(f'https://numbertwenty.io/predict_grouped?date={day}&tz_offset=0',
                                 headers=UA, timeout=30)
                j = r.json() if r.status_code == 200 else {}
            except Exception:
                j = {}
            if p and j:
                json.dump(j, open(p, 'w'))
        items = j if isinstance(j, list) else j.get('matches', [])
        return [(i.get('Team'), i.get('Opponent')) for i in items if i.get('Team') and i.get('Opponent')]
    cache = {}
    seen = pair_match(lib, 'n20', lambda d: cache.setdefault(d, ev(d)))
    allnames = {x for v in cache.values() for p in v for x in p}
    print(f'N20: {len(cache)} dage, {len(allnames)} holdnavne')
    name_match(lib, 'n20', allnames)


def src_bzzoiro(lib):
    bz = Bzzoiro(os.environ.get('BZZOIRO_TOKEN', ''))
    if not bz.enabled:
        sys.exit('Ingen BZZOIRO_TOKEN')
    cache = {}

    def ev(d):
        if d not in cache:
            cache[d] = [(e.get('home_team'), e.get('away_team')) for e in bz.events_on(d)]
        return cache[d]
    pair_match(lib, 'bzzoiro', ev)
    allnames = {x for v in cache.values() for p in v for x in p if x}
    print(f'Bzzoiro: {len(cache)} dage, {len(allnames)} holdnavne, {bz.calls} kald')
    name_match(lib, 'bzzoiro', allnames)


def src_oddsapi(lib):
    key = os.environ.get('ODDS_API_KEY', '').strip()
    if not key:
        sys.exit('Ingen ODDS_API_KEY')
    src = open(os.path.join(ROOT, 'scripts', '02_odds.py'), encoding='utf-8').read()
    sports = sorted(set(re.findall(r"'(soccer_[a-z0-9_]+)'", src)))
    names = set(ODDS_AL.values())
    for s in sports:
        r = requests.get(f'https://api.the-odds-api.com/v4/sports/{s}/participants',
                         params={'apiKey': key}, timeout=30)
        if r.status_code == 200:
            names |= {p.get('full_name') for p in r.json() if p.get('full_name')}
        print(f'  {s}: HTTP {r.status_code} (resterende kald: {r.headers.get("x-requests-remaining")})')
    print(f'Odds API: {len(names)} holdnavne fra {len(sports)} turneringer')
    for our, feed in ODDS_AL.items():
        if our in lib:
            set_cell(lib, our, 'oddsapi', feed, 'lært')
    name_match(lib, 'oddsapi', names)


SRC = {'clubelo': src_clubelo, 'opta': src_opta, 'natelo': src_natelo,
       'n20': src_n20, 'bzzoiro': src_bzzoiro, 'oddsapi': src_oddsapi}

if __name__ == '__main__':
    ap = argparse.ArgumentParser()
    ap.add_argument('--sources', default='clubelo,opta,natelo,n20')
    args = ap.parse_args()
    lib = load_lib()
    srcs = [s.strip() for s in args.sources.split(',') if s.strip()]
    for s in srcs:
        SRC[s](lib)
    save_lib(lib)
    # Tjek-listen: kun for de kørte kilder, og kun for celler der stadig er tomme
    old = pd.read_csv(TJEK_PATH, dtype=str, keep_default_na=False) if os.path.exists(TJEK_PATH) else \
        pd.DataFrame(columns=['navn', 'sidst_set', 'kilde', 'forslag', 'score', 'alternativer'])
    old = old[~old['kilde'].isin(srcs)]
    new = pd.DataFrame(tjek, columns=['navn', 'sidst_set', 'kilde', 'forslag', 'score', 'alternativer'])
    t = pd.concat([old, new.astype(str)], ignore_index=True)
    t = t[[not lib.get(r['navn'], {}).get(r['kilde']) for _, r in t.iterrows()]]
    t = t.drop_duplicates(['navn', 'kilde']).sort_values(['sidst_set', 'navn', 'kilde'], ascending=[False, True, True])
    t.to_csv(TJEK_PATH, index=False)
    for s in srcs:
        filled = sum(1 for r in lib.values() if r.get(s))
        print(f'{s:8} udfyldt nu: {filled:4} | denne kørsel: {dict(stats[s])} | til tjek: {(t["kilde"] == s).sum()}')
