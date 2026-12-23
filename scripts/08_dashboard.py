#!/usr/bin/env python3
"""
Standalone dashboard generator — kører celle 08 fra notebooken.
Bruges af GitHub Actions workflow og kan også køres lokalt.

Krav: pip install pandas numpy requests
"""

import os, json, sys

# ── Repo-stier ────────────────────────────────────────────────────────────
REPO_ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
DATA_DIR  = os.path.join(REPO_ROOT, 'data')

# ── Sæson-config ──────────────────────────────────────────────────────────
CURRENT_SEASON = 4

# ── CSV-stier (spejler celle c0005 i notebooken) ─────────────────────────
MATCHES_CSV     = os.path.join(DATA_DIR, 'weekly_matches.csv')
PREDICTIONS_CSV = os.path.join(DATA_DIR, 'predictions.csv')
ODDS_CSV        = os.path.join(DATA_DIR, 'odds.csv')
POINTS_CSV      = os.path.join(DATA_DIR, 'points.csv')
H2H_CSV         = os.path.join(DATA_DIR, 'h2h.csv')
STANDINGS_CSV   = os.path.join(DATA_DIR, 'standings.csv')
ELO_CSV         = os.path.join(DATA_DIR, 'elo_history.csv')
HIST_MATCHES    = os.path.join(DATA_DIR, 'hist_matches.csv')
HIST_ODDS       = os.path.join(DATA_DIR, 'hist_odds.csv')
HIST_PREDS      = os.path.join(DATA_DIR, 'hist_predictions.csv')
PLAYER_STATS    = os.path.join(DATA_DIR, 'player_stats.csv')
SOFASCORE_CSV   = os.path.join(DATA_DIR, 'sofascore_data.csv')

H2H_WIN  = 3
H2H_DRAW = 1
H2H_LOSS = 0

def _norm_bet(v):
    if v is None: return None
    try:
        s = str(v).strip()
        if s.lower() in ('nan', 'none', ''): return None
        if s in ('1', '1.0'): return '1'
        if s in ('9', '9.0', 'X', 'x'): return 'X'
        if s in ('2', '2.0'): return '2'
        vi = int(float(s))
        return {1: '1', 9: 'X', 2: '2'}.get(vi)
    except:
        return None

# ── Auto-detect CURRENT_ROUND fra weekly_matches.csv ─────────────────────
import pandas as _pd_setup
try:
    _df_setup = _pd_setup.read_csv(MATCHES_CSV)
    _df_setup['season'] = _df_setup['season'].astype(int)
    _df_setup['round']  = _df_setup['round'].astype(int)
    CURRENT_ROUND = int(_df_setup[_df_setup['season'] == CURRENT_SEASON]['round'].max())
    print(f'Auto-detect: Sæson {CURRENT_SEASON}, Runde {CURRENT_ROUND}')
except Exception as _e:
    print(f'❌ Kunne ikke læse {MATCHES_CSV}: {_e}')
    sys.exit(1)

# ── Hent cell 08 fra notebooken og kør den ───────────────────────────────
NB_PATH = os.path.join(REPO_ROOT, 'fodboldquiz_komplet_fixed_2_3_6_bozzoiro.ipynb')
if not os.path.exists(NB_PATH):
    print(f'❌ Notebook ikke fundet: {NB_PATH}')
    sys.exit(1)

with open(NB_PATH, encoding='utf-8') as _f:
    _nb = json.load(_f)

_cell_src = None
for _cell in _nb['cells']:
    if _cell.get('id') == 'C7N5rowEhBzw':
        _cell_src = ''.join(_cell['source'])
        break

if not _cell_src:
    print('❌ Celle 08 ikke fundet i notebook (id: C7N5rowEhBzw)')
    sys.exit(1)

# Kør kun frem til (men ikke med) GitHub API-push og git-push blokke
_cutoff = '\nif not GITHUB_TOKEN:'
_cell_to_run = _cell_src.split(_cutoff)[0]

# Pre-beregn h2h.csv korrekte gæt til supplement (Colab-data er mere komplet end weekly_matches)
_h2h_correct: dict = {}       # {season: {player: total_correct}}
_h2h_round_correct: dict = {} # {season: {round: {player: correct}}}
import pandas as _pd_supp
_H2H_CSV_PATH = os.path.join(DATA_DIR, 'h2h.csv')
if os.path.exists(_H2H_CSV_PATH):
    try:
        _df_supp = _pd_supp.read_csv(_H2H_CSV_PATH)
        _df_supp['season'] = _df_supp['season'].astype(int)
        _df_supp['round']  = _df_supp['round'].astype(int)
        for _, _hr in _df_supp.iterrows():
            _s = int(_hr['season'])
            _r = int(_hr['round'])
            _h2h_correct.setdefault(_s, {})
            _h2h_round_correct.setdefault(_s, {}).setdefault(_r, {})
            if _pd_supp.notna(_hr.get('correct_a')):
                _pa = _hr['player_a']
                _ca = int(_hr['correct_a'])
                _h2h_correct[_s][_pa] = _h2h_correct[_s].get(_pa, 0) + _ca
                _h2h_round_correct[_s][_r][_pa] = _ca
            if _pd_supp.notna(_hr.get('correct_b')):
                _pb = _hr['player_b']
                _cb = int(_hr['correct_b'])
                _h2h_correct[_s][_pb] = _h2h_correct[_s].get(_pb, 0) + _cb
                _h2h_round_correct[_s][_r][_pb] = _cb
        print(f'✓ h2h supplement: {sum(len(v) for v in _h2h_correct.values())} spillere på tværs af sæsoner')
    except Exception as _e:
        print(f'⚠ h2h supplement fejl: {_e}')

# Supplement-kode indsættes i notebook-cellen ved de rette markører.
# Bruger max(h2h, predictions) per runde → sikrer at heatmap, pts_per_round
# og standings alle er konsistente og inkluderer Colab-data for R1-14.

_SUPP_COMBINED = """
# Supplement pts_per_round + standings_by_season:
# brug max(h2h.csv, predictions) per runde — Colab-data dækker R1-14, predictions R9-16.
if '_h2h_round_correct' in dir():
    for _szn in list(pts_per_round.keys()):
        _s_int = int(str(_szn))
        _rnd_map = _h2h_round_correct.get(_s_int, {})
        if not _rnd_map:
            continue
        _rounds_list = pts_per_round[_szn]['rounds']
        for _p in list(pts_per_round[_szn]['data'].keys()):
            _old = pts_per_round[_szn]['data'][_p]
            _new = []
            _running = 0
            _prev = 0
            for _i, _r in enumerate(_rounds_list):
                _h = _rnd_map.get(_r, {}).get(_p)
                _old_incr = _old[_i] - _prev
                _running += max(_h, _old_incr) if _h is not None else _old_incr
                _new.append(int(_running))
                _prev = _old[_i]
            pts_per_round[_szn]['data'][_p] = _new
    # standings_by_season total = slutsum fra pts_per_round (garanterer konsistens)
    for _szn in list(standings_by_season.keys()):
        for _rec in standings_by_season[_szn]:
            _p = _rec['player']
            _series = pts_per_round[_szn]['data'].get(_p)
            if _series:
                _total = _series[-1]
                if _total > _rec.get('points', 0):
                    _rec['points'] = _total
"""

_SUPP_HEATMAP = """
# Supplement heatmap_s4: brug max(h2h.csv, predictions) per runde
if '_h2h_round_correct' in dir():
    _h2h_s4_rnd = _h2h_round_correct.get(CURRENT_SEASON, {})
    for _p in list(heatmap_s4.keys()):
        for _r, _rmap in _h2h_s4_rnd.items():
            if _p in _rmap:
                _r_str = str(int(_r))
                if _r_str in heatmap_s4[_p]:
                    if _rmap[_p] > heatmap_s4[_p][_r_str].get('pts', 0):
                        heatmap_s4[_p][_r_str]['pts'] = _rmap[_p]
"""

_SUPP_HIST_COMPARE = """
# Supplement hist_compare: brug pts_per_round slutsum per spiller per sæson
if '_h2h_round_correct' in dir():
    for _szn in list(pts_per_round.keys()):
        _s_str = str(_szn)
        for _p, _series in pts_per_round[_szn]['data'].items():
            if _series and _p in hist_compare:
                _total = _series[-1]
                if _total > int(hist_compare[_p].get(_s_str, 0)):
                    hist_compare[_p][_s_str] = _total
"""

# Fix: pandas >= 2.0 tillader ikke at sætte int i bool-kolonne — konvertér til int
_cell_to_run = _cell_to_run.replace(
    "all_merged.loc[_all_mask & all_merged['bet'].notna(), 'correct'] = 1\n",
    "all_merged['correct'] = all_merged['correct'].astype(int)\n"
    "all_merged.loc[_all_mask & all_merged['bet'].notna(), 'correct'] = 1\n"
).replace(
    "all_merged.loc[_all_mask & all_merged['bet'].isna(),  'correct'] = 0",
    "all_merged.loc[_all_mask & all_merged['bet'].isna(),  'correct'] = 0"
)

# Afdeling-nulstilling: for aktuel sæson vises kun den aktuelle afdelings runder
# (17 runder pr. afdeling). Andre sæsoner røres ikke. Dette gør at stilling,
# heatmap og pts_per_round for aktuel sæson afspejler afdelingen, ikke hele sæsonen.
# NB: filteret sættes ind lige før standings (efter 'correct' er beregnet), og
# en ufiltreret kopi (_am_full) gemmes til spillerprofiler og hist_compare, som
# skal tælle HELE sæsonen (ellers viste fx 'S4: 15' kun afdelingens rigtige).
_STAND_ANCHOR = "# ── Standings pr. sæson ───────────────────────────────────────────────────\n"
_cell_to_run = _cell_to_run.replace(
    _STAND_ANCHOR,
    "_am_full = all_merged.copy()\n"
    "_AFD_SIZE = 17\n"
    "_cur_rounds = all_merged[all_merged['season']==CURRENT_SEASON]['round']\n"
    "if len(_cur_rounds):\n"
    "    _cm = int(_cur_rounds.max()); _ca = (_cm-1)//_AFD_SIZE+1\n"
    "    _alo = (_ca-1)*_AFD_SIZE+1; _ahi = _ca*_AFD_SIZE\n"
    "    all_merged = all_merged[~((all_merged['season']==CURRENT_SEASON)&((all_merged['round']<_alo)|(all_merged['round']>_ahi)))].copy()\n"
    + _STAND_ANCHOR, 1
)
# Spillerprofiler + historik (rigtige pr. sæson) bruger hele sæsonen
_cell_to_run = _cell_to_run.replace(
    "hist_compare = {}\nfor player, grp in all_merged.groupby('player'):",
    "hist_compare = {}\nfor player, grp in _am_full.groupby('player'):", 1
).replace(
    "player_stats = {}\nfor player, grp in all_merged.groupby('player'):",
    "player_stats = {}\nfor player, grp in _am_full.groupby('player'):", 1
)

# Samme afdeling-filter på df_h2h (styrer h2h_standings + h2h_by_round for stillingen)
_cell_to_run = _cell_to_run.replace(
    "    df_h2h = pd.read_csv(H2H_CSV)\n"
    "    df_h2h['season'] = df_h2h['season'].astype(int)\n",
    "    df_h2h = pd.read_csv(H2H_CSV)\n"
    "    df_h2h['season'] = df_h2h['season'].astype(int)\n"
    "    df_h2h['round'] = df_h2h['round'].astype(int)\n"
    "    _h2h_cur_r = df_h2h[df_h2h['season']==CURRENT_SEASON]['round']\n"
    "    if len(_h2h_cur_r):\n"
    "        _hcm=int(_h2h_cur_r.max()); _hca=(_hcm-1)//17+1; _hlo=(_hca-1)*17+1; _hhi=_hca*17\n"
    "        df_h2h = df_h2h[~((df_h2h['season']==CURRENT_SEASON)&((df_h2h['round']<_hlo)|(df_h2h['round']>_hhi)))].copy()\n"
)

# Fix H2H-sandsynlighed (DP): medregn diff-bet kampe UDEN odds (fx CL-kval)
# via uniform 1/3-prior i stedet for at ignorere dem — ellers kan en spiller
# fejlagtigt vises med 0% selvom han sagtens kan hente ind på de resterende kampe.
_cell_to_run = _cell_to_run.replace(
    "            # Saml diff-bet kampe med odds\n"
    "            _diff = []\n"
    "            for _mc, _probs in _odds_prob.items():\n"
    "                if cur_results.get(_mc): continue\n"
    "                _ba = _b1.get(_mc); _bb = _b2.get(_mc)\n"
    "                if _ba and _bb and _ba != _bb:\n"
    "                    _pa = _probs.get(_ba, 0)\n"
    "                    _pb = _probs.get(_bb, 0)\n"
    "                    _pn = max(0.0, 1.0 - _pa - _pb)\n"
    "                    _diff.append((_pa, _pb, _pn))\n",
    "            # Saml diff-bet kampe (odds hvis muligt, ellers uniform 1/3-prior)\n"
    "            _diff = []\n"
    "            for _mc in (set(_b1) | set(_b2)):\n"
    "                if cur_results.get(_mc): continue\n"
    "                _ba = _b1.get(_mc); _bb = _b2.get(_mc)\n"
    "                if _ba and _bb and _ba != _bb:\n"
    "                    _probs = _odds_prob.get(_mc)\n"
    "                    if _probs:\n"
    "                        _pa = _probs.get(_ba, 0)\n"
    "                        _pb = _probs.get(_bb, 0)\n"
    "                        _pn = max(0.0, 1.0 - _pa - _pb)\n"
    "                    else:\n"
    "                        _pa = 1.0/3; _pb = 1.0/3; _pn = 1.0/3\n"
    "                    _diff.append((_pa, _pb, _pn))\n"
)

# Indsæt supplement-kode ved de rigtige markører
_MARKERS = [
    ('# ── Active players',          _SUPP_COMBINED),
    ('# ── Historisk sammenligning', _SUPP_HEATMAP),
    ('# ── Player stats',            _SUPP_HIST_COMPARE),
]
for _marker, _code in _MARKERS:
    if _marker in _cell_to_run:
        _cell_to_run = _cell_to_run.replace(_marker, _code + '\n' + _marker, 1)

# bet_dist manglede 'total', som Næste runde- og Gæt-profil-fanerne dividerer
# med (gav fx "14600% hjemme"). Tilføjes her.
_bd_old = "    bet_dist[player] = {'1': int(counts.get('1',0)), 'X': int(counts.get('X',0)), '2': int(counts.get('2',0))}"
if _bd_old in _cell_to_run:
    _cell_to_run = _cell_to_run.replace(_bd_old, _bd_old + "\n    bet_dist[player]['total'] = sum(bet_dist[player].values())", 1)

# Kør i et namespace der har adgang til alle globale variabler
_ns = {k: v for k, v in globals().items()}
_ns['_h2h_correct']       = _h2h_correct
_ns['_h2h_round_correct'] = _h2h_round_correct
exec(_cell_to_run, _ns)  # html-variablen sættes her

# ── Indsæt "Forside"-fanen og skriv index.html ───────────────────────────
# Forsiden er en kompakt oversigt (H2H, næste runde, stilling) der lever som
# den første fane i topbanneret og er default-siden. Stykkerne bygges af
# 09_startpage.build_forside_pieces() og injiceres i den genererede HTML.
_html = _ns.get('html')
if not _html:
    print('❌ html-variablen ikke sat efter exec — tjek celle 08')
    sys.exit(1)

# ── Ligatabel til Stilling-fanen (V/U/T + "mål" = egne : modstanderens rigtige) ──
# Bygges fra h2h.csv (kun scorede runder). Aktuel sæson filtreres til aktuel
# afdeling, så tabellen stemmer med standings.csv. Injiceres som global LEAGUE.
try:
    import pandas as _pdl
    _hl = _pdl.read_csv(os.path.join(DATA_DIR, 'h2h.csv'))
    _hl['season'] = _hl['season'].astype(int); _hl['round'] = _hl['round'].astype(int)
    _cur = _hl[_hl['season'] == CURRENT_SEASON]['round']
    if len(_cur):
        _a = (int(_cur.max()) - 1) // 17 + 1; _lo, _hi = (_a - 1) * 17 + 1, _a * 17
        _hl = _hl[~((_hl['season'] == CURRENT_SEASON) & ((_hl['round'] < _lo) | (_hl['round'] > _hi)))]
    _hl = _hl[_hl['h2h_pts_a'].notna() & _hl['h2h_pts_b'].notna()]
    _LEAGUE = {}
    def _ci(v):
        try: return int(v) if v == v else 0
        except (TypeError, ValueError): return 0
    for _, _r in _hl.iterrows():
        for _p, _cf, _ca, _pt in ((_r['player_a'], _r['correct_a'], _r['correct_b'], _r['h2h_pts_a']),
                                  (_r['player_b'], _r['correct_b'], _r['correct_a'], _r['h2h_pts_b'])):
            _x = _LEAGUE.setdefault(str(int(_r['season'])), {}).setdefault(
                _p, {'k': 0, 'v': 0, 'u': 0, 't': 0, 'gf': 0, 'ga': 0, 'pt': 0})
            _pt = _ci(_pt)
            _x['k'] += 1; _x['gf'] += _ci(_cf); _x['ga'] += _ci(_ca); _x['pt'] += _pt
            _x['v' if _pt >= 3 else ('u' if _pt == 1 else 't')] += 1
    _html = _html.replace('</head>', '<script>var LEAGUE=' + json.dumps(_LEAGUE, ensure_ascii=False) + ';</script>\n</head>', 1)
    print(f'✓ Ligatabel: {sum(len(v) for v in _LEAGUE.values())} spiller-sæsoner')
except Exception as _e:
    print(f'⚠ Ligatabel kunne ikke bygges ({_e})')

import importlib.util as _ilu
_sp_path = os.path.join(os.path.dirname(os.path.abspath(__file__)), '09_startpage.py')
try:
    _spec = _ilu.spec_from_file_location('startpage', _sp_path)
    _sp = _ilu.module_from_spec(_spec); _spec.loader.exec_module(_sp)
    # Afdelingsprognose (11_forecast.py) beregnes FØR forsiden, som viser et uddrag
    _fc = None
    try:
        _spec = _ilu.spec_from_file_location('forecast', os.path.join(os.path.dirname(_sp_path), '11_forecast.py'))
        _fc = _ilu.module_from_spec(_spec); _spec.loader.exec_module(_fc)
        _fc.run(DATA_DIR, verbose=False)
    except Exception as _e:
        print(f'  ⚠ Afdelingsprognose fejlede: {_e}')
    _fs_style, _fs_nav, _fs_page = _sp.build_forside_pieces(DATA_DIR)
    # 1) scopede styles ind i <head>
    _html = _html.replace('</head>', _fs_style + '\n</head>', 1)
    # 2) nav-knap først; Stilling er ikke længere default-aktiv
    _html = _html.replace(
        "<button class=\"active\" onclick=\"showPage('stilling',this)\">Stilling</button>",
        _fs_nav + "<button onclick=\"showPage('stilling',this)\">Stilling</button>", 1)
    # 3) forside-siden indsættes som default-aktiv; Stilling deaktiveres
    # Næste runde-fanen: forvalgt modstander i dropdown
    try:
        _no, _nr, _npred = _sp.next_opponent(DATA_DIR)
        _html = _html.replace('</head>', '<script>var NEXT_OPP=' + json.dumps(
            {'name': _no, 'round': _nr, 'predicted': _npred}, ensure_ascii=False) + ';</script>\n</head>', 1)
        print(f'✓ Næste modstander: {_no} (runde {_nr}{", forventet" if _npred else ""})')
        _html = _html.replace('</head>', '<script>var OPP_MEETS=' + json.dumps(
            _sp.season_meetings(DATA_DIR), ensure_ascii=False) + ';</script>\n</head>', 1)
    except Exception as _e:
        print(f'  ⚠ Næste modstander fejlede: {_e}')
    # widget.json til Android-widget (KWGT) — ved siden af index.html
    try:
        _wj = _sp.build_widget(DATA_DIR)
        with open(os.path.join(os.path.dirname(DATA_DIR), 'widget.json'), 'w', encoding='utf-8') as _f:
            json.dump(_wj, _f, ensure_ascii=False, indent=1)
        print(f"✓ widget.json: {_wj.get('h2h_linje', '')} · {_wj.get('h2h_score', '')}")
    except Exception as _e:
        print(f'  ⚠ widget.json fejlede: {_e}')
    # H2H-program (din afdeling) som kort i Stilling-fanen
    try:
        _pg_style, _pg_card = _sp.build_program_card(DATA_DIR)
        _anchor = '<div class="card" id="my-h2h-card" style="display:none"></div>'
        if _pg_card and _anchor in _html:
            _html = _html.replace('</head>', _pg_style + '\n</head>', 1)
            _html = _html.replace(_anchor, _anchor + '\n      ' + _pg_card, 1)
            print('✓ H2H-program indsat i Stilling-fanen')
    except Exception as _e:
        print(f'  ⚠ H2H-program fejlede: {_e}')
    # Prognose for afdelingen (11_forecast.py) — øverst efter stillingen
    try:
        _fc_style, _fc_card = _fc.build_forecast_card(DATA_DIR, focus_player=_sp.FOCUS_PLAYER)
        _anchor = '<div class="card" id="my-h2h-card" style="display:none"></div>'
        if _fc_card and _anchor in _html:
            _html = _html.replace('</head>', _fc_style + '\n</head>', 1)
            _html = _html.replace(_anchor, _anchor + '\n      ' + _fc_card, 1)
            print('✓ Afdelingsprognose indsat i Stilling-fanen')
    except Exception as _e:
        print(f'  ⚠ Afdelingsprognose fejlede: {_e}')
    _html = _html.replace('<div class="page active" id="page-stilling">',
                          '<div class="page" id="page-stilling">', 1)
    _html = _html.replace(
        '<main>',
        '<main>\n<div class="page active" id="page-forside">' + _fs_page + '</div>', 1)
    print('✓ Forside-fane indsat som default-side')
except Exception as _e:
    print(f'⚠ Kunne ikke bygge forside-fane ({_e}) — dashboard genereres uden den')

# ── Predictor-logbog + "Analyse"-fanen ─────────────────────────────────────
# 07 fryser hver predictors bud før kickoff i data/predictor_log.csv (odds.csv
# overskrives løbende). 10 bygger Analyse-fanen (scouting, predictors, dine valg)
# og indsættes efter Stilling i topbanneret.
_here = os.path.dirname(os.path.abspath(__file__))
try:
    _spec = _ilu.spec_from_file_location('predlog', os.path.join(_here, '07_predictor_log.py'))
    _pl = _ilu.module_from_spec(_spec); _spec.loader.exec_module(_pl)
    print(f'✓ Predictor-logbog: {_pl.update_log(DATA_DIR)} kampe opdateret før kickoff')
except Exception as _e:
    print(f'⚠ Predictor-logbog kunne ikke opdateres ({_e})')
try:
    _spec = _ilu.spec_from_file_location('analysis', os.path.join(_here, '10_analysis.py'))
    _an = _ilu.module_from_spec(_spec); _spec.loader.exec_module(_an)
    _an_style, _an_nav, _an_page = _an.build_analysis_pieces(DATA_DIR)
    _html = _html.replace('</head>', _an_style + '\n</head>', 1)
    _btn = "<button onclick=\"showPage('stilling',this)\">Stilling</button>"
    _html = _html.replace(_btn, _btn + _an_nav, 1) if _btn in _html else _html.replace('</nav>', _an_nav + '</nav>', 1)
    _html = _html.replace('<main>', '<main>\n<div class="page" id="page-analyse">' + _an_page + '</div>', 1)
    print('✓ Analyse-fane indsat')
except Exception as _e:
    print(f'⚠ Kunne ikke bygge analyse-fane ({_e})')

OUTPUT_PATH = os.path.join(REPO_ROOT, 'index.html')
with open(OUTPUT_PATH, 'w', encoding='utf-8') as _f_out:
    _f_out.write(_html)

print(f'✅ index.html gemt ({len(_html)//1024} KB) → {OUTPUT_PATH}')
