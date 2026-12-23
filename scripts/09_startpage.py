#!/usr/bin/env python3
"""
09_startpage.py — Bygger "Forside"-fanen til dashboardet.

Forsiden er en kompakt oversigt (din H2H-kamp, næste runde, samlet stilling)
der lever som den FØRSTE fane i dashboardets topbanner og er default-siden man
lander på. 08_dashboard.py importerer build_forside_pieces() og indsætter
stykkerne i den genererede HTML.

Layout er responsivt: én aflang kolonne på mobil, samlet i 2–3 kolonner på PC.
Temaet arves fra dashboardets :root (mørkt, grøn accent, 1=blå/X=grå/2=rød).
Alle CSS-klasser er scopet under #page-forside for ikke at kollidere med
dashboardets egne klasser.

Kan også køres standalone for at bygge en preview-fil:
    python scripts/09_startpage.py [output.html]
"""
import os, sys, html, json, datetime as _dt
from collections import defaultdict
from zoneinfo import ZoneInfo
import pandas as pd

FOCUS_PLAYER   = 'Anders Stenner'
CURRENT_SEASON = 4
AFD_SIZE       = 17
STANDINGS_TOP  = 6

def _norm_bet(v):
    if v is None: return None
    s = str(v).strip()
    if s.lower() in ('nan', 'none', ''): return None
    if s in ('1', '1.0'): return '1'
    if s in ('9', '9.0', 'x', 'X'): return 'X'
    if s in ('2', '2.0'): return '2'
    return None

def _num(v):
    try:
        f = float(v)
        if f != f: return None
        return ('%g' % f)
    except (TypeError, ValueError):
        return None

def _afd_label(r):
    afd = (r - 1) // AFD_SIZE + 1
    rel = r - (afd - 1) * AFD_SIZE
    return afd, rel

def esc(s):
    return html.escape(str(s))

def _ic(v):
    try: return int(v) if v == v else 0
    except (TypeError, ValueError): return 0

# ── H2H-program ──────────────────────────────────────────────────────────
# Alle afdelinger har samme parringsprogram (18 spillere, 17 runder: alle møder
# alle én gang). Runde r i afd. 3 = runde r-17 i afd. 2 = r-34 i afd. 1. Det har
# holdt i alle afdelinger i sæson 3 og 4, så kommende modstandere kan forudsiges.
_CPH = ZoneInfo('Europe/Copenhagen')

def _opp_in(h2h, season, rnd, focus):
    x = h2h[(h2h['season'] == season) & (h2h['round'] == rnd) &
            ((h2h['player_a'] == focus) | (h2h['player_b'] == focus))]
    if x.empty:
        return None, None
    r = x.iloc[0]
    return (r['player_b'] if r['player_a'] == focus else r['player_a']), r

def predicted_opponent(h2h, season, rnd, focus):
    """Modstander i runde rnd ud fra samme runde i tidligere afdelinger."""
    for back in (AFD_SIZE, 2 * AFD_SIZE):
        if rnd - back >= 1:
            opp, _ = _opp_in(h2h, season, rnd - back, focus)
            if opp:
                return opp
    return None

def h2h_program(h2h, season, focus, ref_round):
    """Programmet for den afdeling ref_round ligger i: én række pr. runde med
    modstander (faktisk parring, ellers forudsagt) og resultat hvis spillet."""
    afd, _ = _afd_label(ref_round)
    out = []
    for r in range((afd - 1) * AFD_SIZE + 1, afd * AFD_SIZE + 1):
        opp, row = _opp_in(h2h, season, r, focus)
        rec = {'round': r, 'rel': r - (afd - 1) * AFD_SIZE, 'opp': opp,
               'predicted': False, 'me': None, 'them': None, 'pts': None}
        if opp is None:
            rec['opp'] = predicted_opponent(h2h, season, r, focus)
            rec['predicted'] = True
        else:
            me_a = row['player_a'] == focus
            ca, cb = row.get('correct_a'), row.get('correct_b')
            pa, pb = row.get('h2h_pts_a'), row.get('h2h_pts_b')
            if pd.notna(pa) and pd.notna(pb):
                rec['pts'] = int(pa if me_a else pb)
            if pd.notna(ca) and pd.notna(cb):
                rec['me'], rec['them'] = (int(ca), int(cb)) if me_a else (int(cb), int(ca))
        out.append(rec)
    return out

def _switch_at(wm_s, rnd):
    """Tidspunkt hvor forsiden skifter til næste rundes modstander: natten
    mellem torsdag og fredag efter rundens sidste kamp (fredag 00:00, dansk tid)."""
    d = pd.to_datetime(wm_s[wm_s['round'] == rnd]['date'], errors='coerce').max()
    if pd.isna(d):
        return None
    d = d.date()
    days = (4 - d.weekday()) % 7 or 7          # første fredag EFTER sidste kampdag
    f = d + _dt.timedelta(days=days)
    return _dt.datetime(f.year, f.month, f.day, tzinfo=_CPH)

# ═══════════════════════════════════════════════════════════════════════════
def _forecast_strip(data_dir, focus_player):
    """Kompakt prognose-linje til forsidens Stilling-kort (fra 11_forecast.py)."""
    try:
        fc = pd.read_csv(os.path.join(data_dir, 'standings_forecast.csv'))
        meta = json.load(open(os.path.join(data_dir, 'standings_forecast.json'), encoding='utf-8'))
    except Exception:
        return ''
    fc = fc[fc['player'] != 'Ualmindeligt inaktiv']
    if fc.empty or not meta.get('remaining'):
        return ''
    def pct(v):
        return '<1%' if 0 < v < 0.005 else f'{v * 100:.0f}%'
    top = fc.sort_values('p_win', ascending=False).head(3)
    chips = ''.join(
        f'<span class="fs-fcc{" me" if r["player"] == focus_player else ""}">'
        f'{esc(r["player"].split()[0])} <b>{pct(r["p_win"])}</b></span>' for _, r in top.iterrows())
    me = fc[fc['player'] == focus_player]
    mine = ''
    if not me.empty:
        m = me.iloc[0]
        mine = (f'<div class="fs-fcme">Du: vinder {pct(m["p_win"])} · top 3 {pct(m["p_top3"])} · '
                f'forventet {m["exp_pts"]:.0f} point</div>')
    return (f'<div class="fs-fc"><div class="fs-fch">Prognose · vinder af afd. {meta["afd"]}'
            f'<span>{meta["remaining"]} runder tilbage</span></div>'
            f'<div class="fs-fcl">{chips}</div>{mine}</div>')


def build_forside_pieces(data_dir, focus_player=FOCUS_PLAYER):
    """Returnerer (style_html, nav_button_html, page_inner_html)."""
    MATCHES_CSV     = os.path.join(data_dir, 'weekly_matches.csv')
    ODDS_CSV        = os.path.join(data_dir, 'odds.csv')
    H2H_CSV         = os.path.join(data_dir, 'h2h.csv')
    PREDICTIONS_CSV = os.path.join(data_dir, 'predictions.csv')
    STANDINGS_CSV   = os.path.join(data_dir, 'standings.csv')

    wm = pd.read_csv(MATCHES_CSV)
    wm['season'] = wm['season'].astype(int); wm['round'] = wm['round'].astype(int)
    wm_s = wm[wm['season'] == CURRENT_SEASON]

    odds = pd.read_csv(ODDS_CSV)
    odds['season'] = odds['season'].astype(int); odds['round'] = odds['round'].astype(int)

    preds = pd.read_csv(PREDICTIONS_CSV)
    preds['season'] = preds['season'].astype(int); preds['round'] = preds['round'].astype(int)

    stand = pd.read_csv(STANDINGS_CSV)
    stand = stand[stand['season'].astype(int) == CURRENT_SEASON].sort_values('pos')

    h2h = pd.read_csv(H2H_CSV)
    h2h['season'] = h2h['season'].astype(int); h2h['round'] = h2h['round'].astype(int)

    next_round = int(wm_s['round'].max())
    _hf = h2h[(h2h['season'] == CURRENT_SEASON) &
              ((h2h['player_a'] == focus_player) | (h2h['player_b'] == focus_player))]
    h2h_round = int(_hf['round'].max()) if not _hf.empty else None

    # ── Næste runde ────────────────────────────────────────────────────────
    fx = wm_s[wm_s['round'] == next_round].sort_values('match_no')
    odds_map = {r['match_code']: r for _, r in
                odds[(odds['season'] == CURRENT_SEASON) & (odds['round'] == next_round)].iterrows()}
    def _f(v):
        try:
            x = float(v)
            return x if x == x else None
        except (TypeError, ValueError):
            return None
    _WD = ['man', 'tir', 'ons', 'tor', 'fre', 'lør', 'søn']
    def _when(d, t):
        # Kamptidspunkt fra Cognito-scrapet (weekly_matches: date + time), fx "tir 14/10 21:00"
        try:
            dd = pd.to_datetime(str(d)[:10]).date()
        except Exception:
            return ''
        tt = str(t).strip() if isinstance(t, str) and str(t).strip() else ''
        return f'{_WD[dd.weekday()]} {dd.day}/{dd.month}' + (f' {tt}' if tt else '')
    _FAV = {'1.0': '1', '1': '1', '2.0': '2', '2': '2', 'x': 'X', 'X': 'X'}
    next_rows = []
    for _, m in fx.iterrows():
        o = odds_map.get(m['match_code'])
        g = lambda k: (o[k] if (o is not None and k in o) else None)
        p1 = _f(g('prob_1')); p2 = _f(g('prob_2'))
        px = max(0.0, 100 - p1 - p2) if (p1 is not None and p2 is not None) else None
        bud = None
        if o is not None:
            bud = _FAV.get(str(g('favourit')).strip()) or _FAV.get(str(g('rec_ensemble')).strip())
        next_rows.append({
            'mc': m['match_code'],
            'home': m['home_team'], 'away': m['away_team'],
            'league': str(m.get('league', '') or '').strip(),
            'when': _when(m.get('date'), m.get('time')),
            'odds': (p1, px, p2),
            'n20':  (_f(g('n20_prob_1')), _f(g('n20_prob_x')), _f(g('n20_prob_2'))),
            'elo':  (_f(g('elo_home')), _f(g('elo_away'))),
            'elo_src': str(g('elo_src') or ''),
            'opta': (_f(g('opta_home')), _f(g('opta_away'))),
            'bud':  bud,
        })

    # ── H2H ────────────────────────────────────────────────────────────────
    h2h_block = None
    if h2h_round is not None:
        pr = _hf[_hf['round'] == h2h_round].iloc[0]
        me_a = (pr['player_a'] == focus_player)
        opp = pr['player_b'] if me_a else pr['player_a']
        pick = lambda a, b: (pr[a] if me_a else pr[b])
        hm = wm_s[wm_s['round'] == h2h_round].sort_values('match_no')
        res_map = {m['match_code']: (str(m['result']).strip()
                   if isinstance(m['result'], str) and str(m['result']).strip() else None)
                   for _, m in hm.iterrows()}
        def bets(p):
            d = preds[(preds['season'] == CURRENT_SEASON) & (preds['round'] == h2h_round) & (preds['player'] == p)]
            return {r['match_code']: _norm_bet(r['bet']) for _, r in d.iterrows()}
        mb, ob = bets(focus_player), bets(opp)

        # Odds-implicerede sandsynligheder pr. kamp (margin-normaliseret, som dashboardet)
        prob_map = {}
        for _, o in odds[(odds['season'] == CURRENT_SEASON) & (odds['round'] == h2h_round)].iterrows():
            try:
                p1 = float(o['prob_1']) / 100.0; p2 = float(o['prob_2']) / 100.0
                if p1 == p1 and p2 == p2:
                    prob_map[o['match_code']] = {'1': p1, '2': p2, 'X': max(0.0, 1 - p1 - p2)}
            except (TypeError, ValueError):
                pass

        rows, played, me_cor, opp_cor, diffs = [], 0, 0, 0, []
        for _, m in hm.iterrows():
            mc = m['match_code']; res = res_map.get(mc)
            a, b = mb.get(mc), ob.get(mc)
            if res:
                played += 1
                if a == res: me_cor += 1
                if b == res: opp_cor += 1
            elif a and b and a != b:
                # uafgjort kamp hvor de har gættet forskelligt → afgørende for H2H
                pm = prob_map.get(mc)
                if pm:
                    pa = pm.get(a, 0.0); pb = pm.get(b, 0.0); pn = max(0.0, 1 - pa - pb)
                else:
                    pa = pb = pn = 1.0 / 3     # ingen odds → uniform prior
                diffs.append((pa, pb, pn))
            rows.append({'label': f"{m['home_team']}–{m['away_team']}", 'mc': mc,
                         'res': res, 'me': a, 'opp': b,
                         'dif': bool(a and b and a != b)})

        # DP: fordeling af (mine korrekte − modstanderens) over uafgjorte differens-kampe
        lead = me_cor - opp_cor
        dist = {lead: 1.0}
        for pa, pb, pn in diffs:
            nd = defaultdict(float)
            for d, p in dist.items():
                nd[d + 1] += p * pa
                nd[d - 1] += p * pb
                nd[d]     += p * pn
            dist = nd
        p_win  = round(sum(p for d, p in dist.items() if d > 0) * 100)
        p_tie  = round(sum(p for d, p in dist.items() if d == 0) * 100)
        p_loss = max(0, 100 - p_win - p_tie)

        complete = (played == len(rows) and len(rows) > 0)
        if complete:
            pts_me = _ic(pick('h2h_pts_a', 'h2h_pts_b')); pts_opp = _ic(pick('h2h_pts_b', 'h2h_pts_a'))
            if pts_me == 0 and pts_opp == 0 and me_cor != opp_cor:   # h2h.csv endnu ikke scoret
                pts_me, pts_opp = (3, 0) if me_cor > opp_cor else (0, 3)
            outcome = ('vandt', 'win') if pts_me > pts_opp else \
                      ('tabte', 'loss') if pts_me < pts_opp else ('uafgjort', 'draw')
        else:
            pts_me = pts_opp = 0
            outcome = None

        h2h_block = {'opp': opp, 'me_cor': me_cor, 'opp_cor': opp_cor,
                     'pts_me': pts_me, 'pts_opp': pts_opp, 'played': played,
                     'total': len(rows), 'outcome': outcome, 'rows': rows,
                     'p_win': p_win, 'p_tie': p_tie, 'p_loss': p_loss, 'n_open': len(diffs)}

    # ── Stilling ───────────────────────────────────────────────────────────
    st_rows, focus_rank = [], None
    for _, r in stand.iterrows():
        pos = int(r['pos']); is_f = (r['player'] == focus_player)
        if is_f: focus_rank = pos
        st_rows.append({'pos': pos, 'player': r['player'],
                        'h2h': int(r['total_h2h_pts']) if pd.notna(r['total_h2h_pts']) else 0,
                        'cor': int(r['total_correct']) if pd.notna(r['total_correct']) else 0,
                        'focus': is_f})
    rounds_played = int(stand['rounds_played'].iloc[0]) if not stand.empty else 0
    sel = st_rows[:STANDINGS_TOP]
    if focus_rank and focus_rank > STANDINGS_TOP:
        sel = st_rows[:STANDINGS_TOP] + [{'gap': True}] + \
              [x for x in st_rows if x['pos'] in (focus_rank - 1, focus_rank, focus_rank + 1)]
    gap_txt = ''
    if focus_rank:
        top3 = st_rows[2]['h2h'] if len(st_rows) >= 3 else None
        me = next((x['h2h'] for x in st_rows if x.get('focus')), None)
        if focus_rank <= 3:
            gap_txt = f'nr. {focus_rank} — i top 3'
        elif top3 is not None and me is not None:
            gap_txt = f'{top3 - me} point op til top 3'

    # ── Render helpers ─────────────────────────────────────────────────────
    PC = {'1': 'fs-p1', 'X': 'fs-px', '2': 'fs-p2'}
    def andpick(bet, res):
        if not bet: return '<span class="fs-pk fs-ghost">–</span>'
        chip = f'<span class="fs-pk {PC[bet]}">{bet}</span>'
        if res:
            tick = '<b class="fs-tk ok">✓</b>' if bet == res else '<b class="fs-tk no">✗</b>'
            return f'<span class="fs-apw">{chip}{tick}</span>'
        return chip

    # Næste runde — kilderækker pr. kamp (Odds, n20, Elo, Opta).
    # Kolonnerne er altid 1 / X / 2. Odds+n20 vises som sandsynlighed (%),
    # Elo+Opta som styrketal pr. hold (hjemme | diff | ude). Favoritten
    # fremhæves; mangler en kilde data, udelades dens linje.
    def _pct(v):
        return None if v is None else f'{round(v)}%'

    def _hi3(t):
        xs = [v for v in t if v is not None]
        if not xs: return None
        mx = max(xs)
        return next(i for i, v in enumerate(t) if v == mx)

    def _prow(label, vals, hi):
        cells = ''.join(
            f'<span class="fs-sv{" hi" if hi == i else ""}'
            f'{" mut" if v is None else ""}">{v if v is not None else "·"}</span>'
            for i, v in enumerate(vals))
        return f'<div class="fs-src"><span class="fs-sl">{label}</span>{cells}</div>'

    # Kampe hvor du og din H2H-modstander har gættet forskelligt (de afgør H2H'en)
    dif_mc = set()
    if h2h_block and h2h_round == next_round:
        dif_mc = {x['mc'] for x in h2h_block['rows'] if x['dif'] and not x['res']}

    nr = []
    for r in next_rows:
        srows = []
        if any(v is not None for v in r['odds']):
            srows.append(_prow('Odds', [_pct(v) for v in r['odds']], _hi3(r['odds'])))
        if any(v is not None for v in r['n20']):
            srows.append(_prow('n20', [_pct(v) for v in r['n20']], _hi3(r['n20'])))
        eh, ea = r['elo']
        if eh is not None or ea is not None:
            diff = f'{eh - ea:+.0f}' if (eh is not None and ea is not None) else None
            hi = (0 if eh >= ea else 2) if (eh is not None and ea is not None) else None
            # N-Elo = N20's ELO (reserve mens ClubElo er nede; anden skala end ClubElo)
            srows.append(_prow('N-Elo' if r.get('elo_src') == 'n20' else 'Elo', [None if eh is None else f'{eh:.0f}', diff,
                                       None if ea is None else f'{ea:.0f}'], hi))
        oh, oa = r['opta']
        if oh is not None or oa is not None:
            diff = f'{oh - oa:+.1f}' if (oh is not None and oa is not None) else None
            hi = (0 if oh >= oa else 2) if (oh is not None and oa is not None) else None
            srows.append(_prow('Opta', [None if oh is None else f'{oh:g}', diff,
                                        None if oa is None else f'{oa:g}'], hi))
        bud = (f'<span class="fs-budw"><span class="fs-bl">bud</span>'
               f'<span class="fs-pk {PC[r["bud"]]}">{r["bud"]}</span></span>') if r.get('bud') else ''
        lg = esc(r.get('league') or '')
        wh = esc(r.get('when') or '')
        afg = ('<span class="fs-afg" title="Du og din H2H-modstander har gættet forskelligt">afgør</span>'
               if r['mc'] in dif_mc else '')
        low = (afg + (f'<span class="fs-when">{wh}</span>' if wh else '') + bud)
        right = (f'<div class="fs-fxr">'
                 + (f'<span class="fs-lg">{lg}</span>' if lg else '')
                 + (f'<div class="fs-fxb">{low}</div>' if low else '') + '</div>')
        body = (f'<div class="fs-srcs">{"".join(srows)}</div>' if srows
                else '<div class="fs-srcs"><span class="fs-wait">afventer data</span></div>')
        nr.append(
            f'<div class="fs-fx{" dif" if r["mc"] in dif_mc else ""}"><div class="fs-fxh">'
            f'<div class="fs-tm"><span class="fs-t">{esc(r["home"])}</span>'
            f'<span class="fs-t away">{esc(r["away"])}</span></div>{right}</div>'
            f'{body}</div>')
    nr_html = '\n'.join(nr)
    nr_afd, nr_rel = _afd_label(next_round)

    # H2H
    if h2h_block:
        b = h2h_block; ha, hrel = _afd_label(h2h_round)
        if b['outcome']:
            verb, cls = b['outcome']
            badge = f'<span class="fs-badge {cls}">{verb} {b["pts_me"]}–{b["pts_opp"]}</span>'
            meta = 'afsluttet'
        else:
            badge = '<span class="fs-badge live">i gang</span>'
            meta = f'{b["played"]}/{b["total"]} spillet'
        sub = f'{b["me_cor"]} rigtige' + (f' · nr. {focus_rank}' if focus_rank else '')
        grows = []
        for x in b['rows']:
            res_cell = (f'<span class="fs-res">{x["res"]}</span>' if x['res']
                        else '<span class="fs-res pd">·</span>')
            grows.append(
                f'<div class="fs-grow{" dif" if x["dif"] else ""}"><span class="fs-gm">{esc(x["label"])}</span>'
                f'{res_cell}'
                f'<span class="fs-gc">{andpick(x["me"], x["res"])}</span>'
                f'<span class="fs-gc">{andpick(x["opp"], x["res"])}</span></div>')
        grid = '\n'.join(grows)
        n_dif = sum(1 for x in b['rows'] if x['dif'])
        n_dif_open = sum(1 for x in b['rows'] if x['dif'] and not x['res'])
        dif_note = (f'<div class="fs-foot"><span class="fs-afg">afgør</span> '
                    f'{n_dif} kampe med forskellige gæt'
                    + (f' · {n_dif_open} ikke spillet endnu' if n_dif_open and n_dif_open != n_dif else '')
                    + ' — kun de kan ændre H2H-stillingen</div>') if n_dif else ''
        first = esc(focus_player.split()[0])
        # Sandsynlighedsbjælke — vises mens runden er i gang og der er afgørende kampe tilbage
        prob_html = ''
        if not b['outcome'] and b['n_open'] > 0:
            opp_first = esc(b['opp'].split()[0])
            prob_html = f'''<div class="fs-prob">
    <div class="fs-prob-top"><span>Vinderchance · odds-baseret</span><span class="fs-prob-pct">{b["p_win"]}%</span></div>
    <div class="fs-prob-bar"><span class="w" style="width:{b["p_win"]}%"></span><span class="t" style="width:{b["p_tie"]}%"></span><span class="l" style="width:{b["p_loss"]}%"></span></div>
    <div class="fs-prob-lbl"><span>{first} {b["p_win"]}%</span><span>Uafgjort {b["p_tie"]}%</span><span>{opp_first} {b["p_loss"]}%</span></div>
  </div>'''
        h2h_html = f'''<section class="fs-card fs-h2h">
  <div class="fs-chead"><span class="fs-ctitle"><span class="fs-bar"></span>Din H2H · runde {h2h_round}</span><span class="fs-cmeta">{meta}</span></div>
  <div class="fs-h2hsc">
    <div class="fs-hp me"><div class="fs-nm">{esc(focus_player)}</div><div class="fs-sub">{sub}</div></div>
    <div class="fs-mid"><div class="fs-vs"><span class="win">{b["me_cor"]}</span><span class="sep">–</span><span>{b["opp_cor"]}</span></div>{badge}</div>
    <div class="fs-hp r"><div class="fs-nm">{esc(b["opp"])}</div><div class="fs-sub">{b["opp_cor"]} rigtige</div></div>
  </div>
  {prob_html}
  <div class="fs-g">
    <div class="fs-grow head"><span>Runde {h2h_round} · afd. {ha}, {hrel}. runde</span><span class="fs-gc">R</span><span class="fs-gc">{first}</span><span class="fs-gc">Mod.</span></div>
    {grid}
  </div>
  {dif_note}
</section>'''
    else:
        h2h_html = f'<section class="fs-card fs-h2h"><div class="fs-chead"><span class="fs-ctitle"><span class="fs-bar"></span>Din H2H</span></div><div class="fs-empty">Ingen H2H-runde for {esc(focus_player)} endnu.</div></section>'

    # Stilling
    st = []
    for x in sel:
        if x.get('gap'):
            st.append('<div class="fs-srow gap"><span>⋯</span></div>'); continue
        cls = ' me' if x['focus'] else ''
        pcls = ' r1' if x['pos'] == 1 else (' r2' if x['pos'] == 2 else (' r3' if x['pos'] == 3 else ''))
        st.append(f'<div class="fs-srow{cls}"><span class="fs-pos{pcls}">{x["pos"]}</span>'
                  f'<span class="fs-snm">{esc(x["player"])}</span>'
                  f'<span class="fs-spts">{x["h2h"]}</span><span class="fs-scor">{x["cor"]}</span></div>')
    st_html = '\n'.join(st)
    foot = (esc(gap_txt) + ' · ' if gap_txt else '') + '<b>Se fuld stilling</b> under fanen Stilling'
    fc_html = _forecast_strip(data_dir, focus_player)

    next_html = f'''<section class="fs-card fs-next">
  <div class="fs-chead"><span class="fs-ctitle"><span class="fs-bar"></span>Næste runde · {next_round}</span><span class="fs-cmeta">afd. {nr_afd}, {nr_rel}. runde</span></div>
  <div class="fs-g">
    {nr_html}
  </div>
</section>'''

    stand_html = f'''<section class="fs-card fs-stilling">
  <div class="fs-chead"><span class="fs-ctitle"><span class="fs-bar"></span>Stilling</span><span class="fs-cmeta">efter {rounds_played} runder</span></div>
  <div class="fs-stand">
    <div class="fs-srow head"><span class="fs-pos">#</span><span>Spiller</span><span class="fs-spts">H2H</span><span class="fs-scor">Rgt</span></div>
    {st_html}
  </div>
  {fc_html}
  <div class="fs-foot">{foot}</div>
</section>'''

    page_inner = f'''<div class="fs-wrap">
  <div class="fs-grid">
    {h2h_html}
    {next_html}
    {stand_html}
  </div>
  <div class="fs-legend">
    <span class="fs-it"><span class="fs-pk fs-p1">1</span> Hjemme</span>
    <span class="fs-it"><span class="fs-pk fs-px">X</span> Uafgjort</span>
    <span class="fs-it"><span class="fs-pk fs-p2">2</span> Ude</span>
    <span class="fs-it">Odds · n20 = sandsynlighed &nbsp;·&nbsp; Elo · Opta = styrketal</span>
    <span class="fs-it">H2H = point · Rgt = rigtige</span>
  </div>
</div>'''

    nav_button = "<button class=\"active\" onclick=\"showPage('forside',this)\">Forside</button>"

    style = '''<style>
#page-forside{max-width:1180px;margin:0 auto}
#page-forside .fs-grid{display:grid;gap:14px;grid-template-columns:1fr}
@media(min-width:760px){#page-forside .fs-grid{grid-template-columns:1fr 1fr}#page-forside .fs-stilling{grid-column:1 / -1}}
@media(min-width:1160px){#page-forside .fs-grid{grid-template-columns:1.15fr 1.15fr .9fr}#page-forside .fs-stilling{grid-column:auto}}
#page-forside .fs-card{background:var(--card);border:1px solid var(--bdr);border-radius:var(--rad);overflow:hidden;align-self:start}
#page-forside .fs-chead{display:flex;align-items:center;justify-content:space-between;padding:10px 13px;border-bottom:1px solid var(--bdr)}
#page-forside .fs-ctitle{display:flex;align-items:center;gap:8px;font-size:11px;font-weight:700;letter-spacing:.09em;text-transform:uppercase;color:var(--mut)}
#page-forside .fs-bar{width:3px;height:13px;border-radius:2px;background:var(--grn)}
#page-forside .fs-cmeta{font-size:11px;font-weight:600;color:var(--mut)}
#page-forside .fs-empty{padding:16px 13px;color:var(--mut);font-size:13px}
#page-forside .fs-pk{display:inline-grid;place-items:center;min-width:21px;height:21px;padding:0 5px;border-radius:5px;font-size:11px;font-weight:700;color:#fff;font-variant-numeric:tabular-nums}
#page-forside .fs-p1{background:var(--blu)}#page-forside .fs-px{background:#4b5563}#page-forside .fs-p2{background:var(--red)}
#page-forside .fs-ghost{background:transparent;color:var(--mut);border:1px dashed var(--bdr)}
#page-forside .fs-apw{display:inline-flex;align-items:center;justify-content:center;gap:4px}
#page-forside .fs-tk{font-size:11px;font-weight:800}#page-forside .fs-tk.ok{color:var(--grn)}#page-forside .fs-tk.no{color:var(--red)}
#page-forside .fs-fx{display:flex;flex-direction:column;gap:8px;padding:10px 13px;border-top:1px solid var(--bdr)}
#page-forside .fs-fx:first-child{border-top:0}
#page-forside .fs-fxh{display:flex;align-items:center;justify-content:space-between;gap:10px}
#page-forside .fs-tm{min-width:0;font-size:13px;line-height:1.3}
#page-forside .fs-t{display:block;white-space:nowrap;overflow:hidden;text-overflow:ellipsis}
#page-forside .fs-t.away{color:var(--mut)}
#page-forside .fs-fxr{display:flex;flex-direction:column;align-items:flex-end;gap:5px;flex-shrink:0}
#page-forside .fs-lg{font-size:9px;font-weight:700;letter-spacing:.04em;text-transform:uppercase;color:var(--mut);white-space:nowrap;overflow:hidden;text-overflow:ellipsis;max-width:130px}
#page-forside .fs-fxb{display:flex;align-items:center;gap:7px}
#page-forside .fs-when{font-size:10px;font-weight:600;color:var(--mut);white-space:nowrap;font-variant-numeric:tabular-nums}
#page-forside .fs-budw{display:flex;align-items:center;gap:5px;flex-shrink:0}
#page-forside .fs-bl{font-size:9px;font-weight:700;letter-spacing:.06em;text-transform:uppercase;color:var(--mut)}
#page-forside .fs-srcs{display:flex;flex-direction:column;gap:3px}
#page-forside .fs-src{display:grid;grid-template-columns:32px repeat(3,1fr);align-items:center;gap:4px}
#page-forside .fs-sl{font-size:9.5px;font-weight:700;letter-spacing:.03em;text-transform:uppercase;color:var(--mut)}
#page-forside .fs-sv{font-size:11px;font-weight:600;color:var(--mut);background:var(--sf);border:1px solid var(--bdr);border-radius:5px;padding:4px 2px;text-align:center;font-variant-numeric:tabular-nums}
#page-forside .fs-sv.hi{color:var(--txt);border-color:rgba(34,197,94,.4);background:rgba(34,197,94,.1);font-weight:800}
#page-forside .fs-sv.mut{background:transparent;border-color:transparent;opacity:.45}
#page-forside .fs-wait{font-size:10.5px;font-weight:600;letter-spacing:.04em;text-transform:uppercase;color:var(--mut);border:1px dashed var(--bdr);border-radius:6px;padding:5px 8px;align-self:flex-start}
#page-forside .fs-h2hsc{display:flex;align-items:center;justify-content:space-between;gap:10px;padding:12px 13px;background:var(--sf)}
#page-forside .fs-hp{flex:1;min-width:0}
#page-forside .fs-hp .fs-nm{font-size:12.5px;font-weight:600;white-space:nowrap;overflow:hidden;text-overflow:ellipsis}
#page-forside .fs-hp.me .fs-nm{color:var(--grn)}
#page-forside .fs-hp.r{text-align:right}
#page-forside .fs-sub{font-size:10.5px;color:var(--mut)}
#page-forside .fs-mid{display:flex;flex-direction:column;align-items:center;gap:5px;flex-shrink:0}
#page-forside .fs-vs{display:flex;align-items:baseline;gap:6px;font-weight:800;font-size:28px;line-height:.8;font-variant-numeric:tabular-nums}
#page-forside .fs-vs .sep{font-size:14px;color:var(--mut);font-weight:500}
#page-forside .fs-vs .win{color:var(--grn)}
#page-forside .fs-badge{font-size:9px;font-weight:700;letter-spacing:.06em;text-transform:uppercase;border-radius:5px;padding:3px 6px;white-space:nowrap}
#page-forside .fs-badge.win{background:var(--grn);color:#08130d}
#page-forside .fs-badge.loss{background:var(--red);color:#fff}
#page-forside .fs-badge.draw{background:#4b5563;color:#fff}
#page-forside .fs-badge.live{background:rgba(245,158,11,.15);color:var(--gld);border:1px solid rgba(245,158,11,.3)}
#page-forside .fs-prob{padding:10px 13px;border-top:1px solid var(--bdr);display:flex;flex-direction:column;gap:6px}
#page-forside .fs-prob-top{display:flex;justify-content:space-between;align-items:baseline;font-size:10px;font-weight:700;letter-spacing:.06em;text-transform:uppercase;color:var(--mut)}
#page-forside .fs-prob-pct{font-size:15px;font-weight:800;color:var(--grn)}
#page-forside .fs-prob-bar{display:flex;height:8px;border-radius:99px;overflow:hidden;background:var(--bdr)}
#page-forside .fs-prob-bar .w{background:var(--grn)}
#page-forside .fs-prob-bar .t{background:#6b7280}
#page-forside .fs-prob-bar .l{background:var(--red)}
#page-forside .fs-prob-lbl{display:flex;justify-content:space-between;font-size:10.5px;color:var(--mut);font-variant-numeric:tabular-nums}
#page-forside .fs-g{display:flex;flex-direction:column}
#page-forside .fs-grow{display:grid;grid-template-columns:1fr 16px 44px 44px;align-items:center;gap:8px;padding:6px 13px;border-top:1px solid var(--bdr);font-size:12px}
#page-forside .fs-grow.head{border-top:0;color:var(--mut);font-size:9.5px;font-weight:700;letter-spacing:.06em;text-transform:uppercase;padding-top:9px;padding-bottom:7px}
#page-forside .fs-gm{white-space:nowrap;overflow:hidden;text-overflow:ellipsis;color:var(--mut)}
#page-forside .fs-gc{display:grid;place-items:center}
#page-forside .fs-res{font-size:11px;font-weight:700;text-align:center;font-variant-numeric:tabular-nums}
#page-forside .fs-res.pd{color:var(--mut)}
#page-forside .fs-afg{display:inline-block;font-size:8.5px;font-weight:800;letter-spacing:.06em;text-transform:uppercase;color:var(--gld);background:rgba(245,158,11,.12);border:1px solid rgba(245,158,11,.35);border-radius:4px;padding:1px 4px;line-height:1.3;white-space:nowrap}
#page-forside .fs-grow.dif{background:rgba(245,158,11,.07);box-shadow:inset 3px 0 0 var(--gld)}
#page-forside .fs-grow.dif .fs-gm{color:var(--txt);font-weight:600}
#page-forside .fs-fx.dif{box-shadow:inset 3px 0 0 var(--gld)}
#page-forside .fs-stand{display:flex;flex-direction:column}
#page-forside .fs-srow{display:grid;grid-template-columns:24px 1fr auto auto;align-items:center;gap:10px;padding:7px 13px;border-top:1px solid var(--bdr);font-size:12.5px}
#page-forside .fs-srow:first-child{border-top:0}
#page-forside .fs-srow.head{color:var(--mut);font-size:9.5px;font-weight:700;letter-spacing:.06em;text-transform:uppercase;padding:9px 13px 7px}
#page-forside .fs-srow.gap{color:var(--mut);grid-template-columns:1fr;justify-items:start;padding:2px 13px}
#page-forside .fs-srow.me{background:rgba(34,197,94,.08);box-shadow:inset 3px 0 0 var(--grn)}
#page-forside .fs-srow.me .fs-snm{color:var(--grn);font-weight:700}
#page-forside .fs-pos{font-weight:800;font-size:12px;color:var(--mut);text-align:center;font-variant-numeric:tabular-nums}
#page-forside .fs-pos.r1{color:var(--gld)}#page-forside .fs-pos.r2{color:#cbd5e1}#page-forside .fs-pos.r3{color:#d69e5b}
#page-forside .fs-snm{white-space:nowrap;overflow:hidden;text-overflow:ellipsis}
#page-forside .fs-spts{font-weight:800;font-size:13px;text-align:right;min-width:22px;font-variant-numeric:tabular-nums}
#page-forside .fs-scor{font-size:11px;color:var(--mut);text-align:right;min-width:22px;font-variant-numeric:tabular-nums}
#page-forside .fs-fc{padding:8px 13px 9px;border-top:1px solid var(--bdr)}
#page-forside .fs-fch{display:flex;justify-content:space-between;color:var(--mut);font-size:9.5px;font-weight:700;letter-spacing:.06em;text-transform:uppercase;margin-bottom:6px}
#page-forside .fs-fch span{font-weight:600;letter-spacing:0;text-transform:none}
#page-forside .fs-fcl{display:flex;flex-wrap:wrap;gap:6px}
#page-forside .fs-fcc{font-size:11.5px;border:1px solid var(--bdr);border-radius:12px;padding:2px 9px}
#page-forside .fs-fcc b{color:var(--gld)}
#page-forside .fs-fcc.me{border-color:rgba(34,197,94,.5)}
#page-forside .fs-fcme{font-size:11px;color:var(--mut);margin-top:6px}
#page-forside .fs-foot{padding:8px 13px;border-top:1px solid var(--bdr);font-size:10.5px;color:var(--mut);text-align:center}
#page-forside .fs-foot b{color:var(--txt)}
#page-forside .fs-legend{display:flex;flex-wrap:wrap;gap:10px 16px;color:var(--mut);font-size:11.5px;margin-top:14px;padding:0 2px}
#page-forside .fs-it{display:flex;align-items:center;gap:6px}
</style>'''

    return style, nav_button, page_inner

# ── Næste runde-fanen: hvem er din modstander i den runde du skal gætte? ───
def next_opponent(data_dir, focus_player=FOCUS_PLAYER, now=None):
    """Faktisk parring for den nyeste runde, hvis den findes. Ellers — fra
    natten mellem torsdag og fredag efter rundens sidste kamp — den forventede
    modstander i næste runde ud fra afdelingsprogrammet. Ellers den aktuelle."""
    h2h = pd.read_csv(os.path.join(data_dir, 'h2h.csv'))
    h2h['season'] = h2h['season'].astype(int); h2h['round'] = h2h['round'].astype(int)
    wm = pd.read_csv(os.path.join(data_dir, 'weekly_matches.csv'))
    wm['season'] = wm['season'].astype(int); wm['round'] = wm['round'].astype(int)
    wm_s = wm[wm['season'] == CURRENT_SEASON]
    hf = h2h[(h2h['season'] == CURRENT_SEASON) &
             ((h2h['player_a'] == focus_player) | (h2h['player_b'] == focus_player))]
    if hf.empty:
        return None, None, False
    cur = int(hf['round'].max())
    opp, _ = _opp_in(h2h, CURRENT_SEASON, cur, focus_player)
    sw = _switch_at(wm_s, cur)
    now = now or _dt.datetime.now(_CPH)
    nxt = cur + 1
    if sw is not None and now >= sw and nxt <= 3 * AFD_SIZE:
        p = predicted_opponent(h2h, CURRENT_SEASON, nxt, focus_player)
        if p:
            return p, nxt, True
    return opp, cur, False

def season_meetings(data_dir, focus_player=FOCUS_PLAYER):
    """{modstander: [[runde, mine rigtige, deres rigtige], ...]} for afsluttede
    H2H-møder i indeværende sæson (til Næste runde-fanens historik)."""
    h2h = pd.read_csv(os.path.join(data_dir, 'h2h.csv'))
    h2h = h2h[(h2h['season'].astype(int) == CURRENT_SEASON) &
              ((h2h['player_a'] == focus_player) | (h2h['player_b'] == focus_player))]
    out = {}
    for _, x in h2h.sort_values('round').iterrows():
        if pd.isna(x.get('h2h_pts_a')) or pd.isna(x.get('correct_a')) or pd.isna(x.get('correct_b')):
            continue
        me_a = x['player_a'] == focus_player
        opp = x['player_b'] if me_a else x['player_a']
        m, o = (x['correct_a'], x['correct_b']) if me_a else (x['correct_b'], x['correct_a'])
        out.setdefault(opp, []).append([int(x['round']), int(m), int(o)])
    return out

# ── Android-widget (KWGT m.fl.): widget.json ──────────────────────────────
def build_widget(data_dir, focus_player=FOCUS_PLAYER, now=None):
    """Lille, flad JSON med din H2H og stilling til en hjemmeskærms-widget.
    Felterne er bevidst flade og færdigformaterede, så widget-formlerne er korte."""
    now = now or _dt.datetime.now(_CPH)
    h2h = pd.read_csv(os.path.join(data_dir, 'h2h.csv'))
    h2h['season'] = h2h['season'].astype(int); h2h['round'] = h2h['round'].astype(int)
    wm = pd.read_csv(os.path.join(data_dir, 'weekly_matches.csv'))
    wm['season'] = wm['season'].astype(int); wm['round'] = wm['round'].astype(int)
    wm_s = wm[wm['season'] == CURRENT_SEASON]
    pr = pd.read_csv(os.path.join(data_dir, 'predictions.csv'))
    pr = pr[(pr['season'].astype(int) == CURRENT_SEASON)]
    st = pd.read_csv(os.path.join(data_dir, 'standings.csv'))
    st = st[st['season'].astype(int) == CURRENT_SEASON].sort_values('pos')

    first = lambda n: str(n).split()[0] if n else ''
    out = {'opdateret': now.strftime('%d/%m %H:%M'), 'saeson': CURRENT_SEASON}

    # Din aktuelle H2H (seneste runde med parring)
    hf = h2h[(h2h['season'] == CURRENT_SEASON) &
             ((h2h['player_a'] == focus_player) | (h2h['player_b'] == focus_player))]
    if not hf.empty:
        rnd = int(hf['round'].max())
        opp, _ = _opp_in(h2h, CURRENT_SEASON, rnd, focus_player)
        ms = wm_s[wm_s['round'] == rnd]
        res = {r['match_code']: str(r['result']).strip() for _, r in ms.iterrows()
               if str(r['result']).strip() in ('1', 'X', '2')}
        def bets(p):
            d = pr[(pr['round'].astype(int) == rnd) & (pr['player'] == p)]
            return {r['match_code']: _norm_bet(r['bet']) for _, r in d.iterrows()}
        mb, ob = bets(focus_player), bets(opp)
        me = sum(1 for mc, r in res.items() if mb.get(mc) == r)
        th = sum(1 for mc, r in res.items() if ob.get(mc) == r)
        open_dif = sum(1 for mc in ms['match_code'] if mc not in res
                       and mb.get(mc) and ob.get(mc) and mb.get(mc) != ob.get(mc))
        played, total = len(res), len(ms)
        done = played == total and total > 0
        if done:
            status = 'Vundet' if me > th else ('Tabt' if me < th else 'Uafgjort')
        else:
            status = 'Fører' if me > th else ('Bagud' if me < th else 'Lige')
        color = '#22c55e' if me > th else ('#ef4444' if me < th else '#9ca3af')
        afd, rel = _afd_label(rnd)
        out.update({
            'h2h_runde': rnd, 'h2h_afd_runde': rel,
            'h2h_modstander': opp, 'h2h_modstander_kort': first(opp),
            'h2h_mine': me, 'h2h_deres': th,
            'h2h_score': f'{me}–{th}',
            'h2h_spillet': f'{played}/{total}',
            'h2h_status': status,
            'h2h_farve': color,
            'h2h_afgoerende_tilbage': open_dif,
            'h2h_linje': f'Runde {rnd} · mod {first(opp)}',
            'h2h_info': f'{status} · {played}/{total} spillet'
                        + (f' · {open_dif} afgørende tilbage' if (not done and open_dif) else ''),
        })
    # Næste modstander (forventet fra natten til fredag)
    try:
        no, nr, npred = next_opponent(data_dir, focus_player, now=now)
        out.update({'naeste_modstander': no, 'naeste_modstander_kort': first(no), 'naeste_runde': nr,
                    'naeste_linje': f'Næste: {first(no)} (R{nr})' if no else ''})
    except Exception:
        pass
    # Stilling (aktuel afdeling)
    if not st.empty:
        me_row = st[st['player'] == focus_player]
        if not me_row.empty:
            r = me_row.iloc[0]
            out.update({'placering': int(r['pos']), 'point': int(r['total_h2h_pts']),
                        'rigtige': int(r['total_correct']),
                        'stilling_linje': f"Nr. {int(r['pos'])} · {int(r['total_h2h_pts'])} pt · {int(r['total_correct'])} rigtige"})
        for i, (_, r) in enumerate(st.head(5).iterrows(), 1):
            out[f'top{i}_navn'] = first(r['player'])
            out[f'top{i}_point'] = int(r['total_h2h_pts'])
            out[f'top{i}_linje'] = f"{i}. {first(r['player'])} {int(r['total_h2h_pts'])}"
        out['top_linje'] = '  '.join(out.get(f'top{i}_linje', '') for i in (1, 2, 3)).strip()
    return out

# ── Stilling-fanen: dit H2H-program for afdelingen ─────────────────────────
def build_program_card(data_dir, focus_player=FOCUS_PLAYER):
    """(style_html, card_html) — programkort til Stilling-fanen."""
    h2h = pd.read_csv(os.path.join(data_dir, 'h2h.csv'))
    h2h['season'] = h2h['season'].astype(int); h2h['round'] = h2h['round'].astype(int)
    wm = pd.read_csv(os.path.join(data_dir, 'weekly_matches.csv'))
    wm['season'] = wm['season'].astype(int); wm['round'] = wm['round'].astype(int)
    wm_s = wm[wm['season'] == CURRENT_SEASON]
    hf = h2h[(h2h['season'] == CURRENT_SEASON) &
             ((h2h['player_a'] == focus_player) | (h2h['player_b'] == focus_player))]
    if hf.empty:
        return '', ''
    ref = int(hf['round'].max())
    prog = h2h_program(h2h, CURRENT_SEASON, focus_player, ref)
    afd, _ = _afd_label(ref)
    v = u = t = 0
    rows = []
    for p in prog:
        if p['pts'] is not None and p['me'] is not None:
            res = 'V' if p['me'] > p['them'] else ('T' if p['me'] < p['them'] else 'U')
            v += res == 'V'; u += res == 'U'; t += res == 'T'
            cls = {'V': 'win', 'T': 'loss', 'U': 'draw'}[res]
            cell = f'<span class="hp-r {cls}">{res} {p["me"]}–{p["them"]}</span>'
            rcls = ''
        elif not p['predicted']:
            cell = (f'<span class="hp-r live">i gang {p["me"]}–{p["them"]}</span>'
                    if p['me'] is not None else '<span class="hp-r live">i gang</span>')
            rcls = ' cur'
        else:
            cell = '<span class="hp-r pd">kommende</span>'
            rcls = ' pred'
        opp = esc(p['opp']) if p['opp'] else '<span class="hp-mut">ukendt</span>'
        rows.append(f'<tr class="hp-row{rcls}"><td class="hp-n">{p["rel"]}</td><td class="hp-n hp-mut">R{p["round"]}</td>'
                    f'<td>{opp}</td><td class="hp-c">{cell}</td></tr>')
    card = f'''<div class="card" id="h2h-program-card">
  <div class="ct">Dit H2H-program — afdeling {afd} <span class="hp-mut" style="font-weight:600">· {v}V {u}U {t}T</span></div>
  <div style="overflow-x:auto"><table class="hp-t"><thead><tr><th>Rd</th><th>Global</th><th>Modstander</th><th class="hp-c">Resultat</th></tr></thead>
  <tbody>{"".join(rows)}</tbody></table></div>
  <div class="hp-note">Kommende modstandere er forudsagt: alle afdelinger følger samme parringsprogram (runde r = runde r−17 i forrige afdeling). Programmet ændrer sig, hvis en spiller kommer til eller falder fra.</div>
</div>'''
    style = '''<style>
#h2h-program-card .hp-t{width:100%;border-collapse:collapse;font-size:12.5px}
#h2h-program-card .hp-t th{font-size:10px;font-weight:700;letter-spacing:.06em;text-transform:uppercase;color:var(--mut);text-align:left;padding:6px 8px;border-bottom:1px solid var(--bdr)}
#h2h-program-card .hp-t td{padding:6px 8px;border-bottom:1px solid var(--bdr);white-space:nowrap}
#h2h-program-card .hp-n{font-variant-numeric:tabular-nums;width:1%}
#h2h-program-card .hp-c{text-align:right}
#h2h-program-card .hp-mut{color:var(--mut)}
#h2h-program-card .hp-row.cur{background:rgba(245,158,11,.08);box-shadow:inset 3px 0 0 var(--gld)}
#h2h-program-card .hp-row.pred td:nth-child(3){color:var(--mut)}
#h2h-program-card .hp-r{display:inline-block;border-radius:5px;padding:2px 7px;font-size:11px;font-weight:700;font-variant-numeric:tabular-nums}
#h2h-program-card .hp-r.win{background:rgba(34,197,94,.15);color:var(--grn)}
#h2h-program-card .hp-r.loss{background:rgba(239,68,68,.15);color:var(--red)}
#h2h-program-card .hp-r.draw{background:rgba(107,114,128,.25)}
#h2h-program-card .hp-r.live{color:var(--gld);border:1px solid rgba(245,158,11,.35)}
#h2h-program-card .hp-r.pd{color:var(--mut);font-weight:600}
#h2h-program-card .hp-note{font-size:10.5px;color:var(--mut);padding:8px 8px 2px}
</style>'''
    return style, card

# ── Standalone preview (til lokal test) ────────────────────────────────────
if __name__ == '__main__':
    REPO_ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
    DATA_DIR  = os.path.join(REPO_ROOT, 'data')
    out = sys.argv[1] if len(sys.argv) > 1 else os.path.join(REPO_ROOT, 'forside_preview.html')
    style, navbtn, inner = build_forside_pieces(DATA_DIR)
    shell = f'''<!doctype html><html lang="da"><head><meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1"><title>Forside preview</title>
<style>:root{{--bg:#111827;--sf:#1a2235;--card:#1f2937;--bdr:#374151;--grn:#22c55e;--gld:#f59e0b;--red:#ef4444;--blu:#3b82f6;--pur:#a78bfa;--txt:#f9fafb;--mut:#9ca3af;--rad:12px}}
*{{box-sizing:border-box}}body{{margin:0;background:var(--bg);color:var(--txt);font-family:'Inter','Segoe UI',system-ui,sans-serif;font-size:14px}}
main{{max-width:1440px;margin:0 auto;padding:22px 20px}}</style>{style}</head>
<body><main><div class="page active" id="page-forside">{inner}</div></main></body></html>'''
    with open(out, 'w', encoding='utf-8') as f:
        f.write(shell)
    print(f'Preview skrevet → {out}')
