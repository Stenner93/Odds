#!/usr/bin/env python3
"""
11_forecast.py — Prognose for H2H-stillingen i den igangværende afdeling.

Simulerer resten af afdelingen 20.000 gange (model: scripts/h2h_forecast.py,
testet mod tidligere afdelinger med tools/forecast_backtest.py):
  * afsluttede runder: faktiske H2H-point
  * igangværende runde: spillernes faktiske gæt mod kampenes odds-sandsynligheder
    (spillede kampe = facit)
  * kommende runder: dygtighed + tilfældighed; parring = runde r−17 (samme program
    i hver afdeling); par der tipper ens får flere uafgjorte
Skriver data/standings_forecast.csv. Kortet til Stilling-fanen bygges af
build_forecast_card() og indsættes af 08_dashboard.py.
"""
import os, sys, json, datetime as dt
import numpy as np
import pandas as pd

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from config import CURRENT_SEASON, DATA_DIR, _norm_bet
import h2h_forecast as F

N_SIM = 20000


def _read(data_dir, name):
    return pd.read_csv(os.path.join(data_dir, name))


def compute(data_dir=DATA_DIR, season=CURRENT_SEASON, n=N_SIM):
    h2h = _read(data_dir, 'h2h.csv')
    preds = _read(data_dir, 'predictions.csv')
    wm = _read(data_dir, 'weekly_matches.csv')
    for d in (h2h, preds, wm):
        d['season'] = d['season'].astype(int)
        d['round'] = d['round'].astype(int)
    hs = h2h[h2h['season'] == season]
    if hs.empty:
        return None, {}
    last = int(hs['round'].max())
    afd = F.afd_of(last)
    lo, hi = F.afd_range(afd)
    A = hs[(hs['round'] >= lo) & (hs['round'] <= hi)]
    done = sorted(r for r, g in A.groupby('round') if g['h2h_pts_a'].notna().all())
    live_rounds = sorted(set(A['round']) - set(done))
    players = sorted(set(A['player_a']) | set(A['player_b']))

    D = A[A['round'].isin(done)]
    pts0, cor0 = {}, {}
    for a, c, p in (('player_a', 'correct_a', 'h2h_pts_a'), ('player_b', 'correct_b', 'h2h_pts_b')):
        for pl, cc, pp in zip(D[a], D[c], D[p]):
            pts0[pl] = pts0.get(pl, 0) + float(pp)
            cor0[pl] = cor0.get(pl, 0) + float(cc)

    first_open = (live_rounds[0] if live_rounds else (done[-1] + 1 if done else lo))
    obs = F.build_obs(h2h, preds, wm, _norm_bet)
    dis = F.build_disagree(preds[F.rkey(1, 1) <= preds['season'] * 1000 + preds['round']], _norm_bet)
    model = F.fit(obs, F.rkey(season, first_open), dis=dis)

    # Igangværende runde(r): gæt + odds/facit pr. kamp
    odds = _read(data_dir, 'odds.csv')
    lives = []
    for r in live_rounds:
        ms = wm[(wm['season'] == season) & (wm['round'] == r)].sort_values('match_no')
        o = odds[(odds['season'] == season) & (odds['round'] == r)].set_index('match_code')
        probs, codes = [], []
        for _, m in ms.iterrows():
            res = _norm_bet(m.get('result'))
            if res:
                probs.append(res)
            else:
                pr = None
                if m['match_code'] in o.index:
                    x = o.loc[m['match_code']]
                    if isinstance(x, pd.DataFrame):
                        x = x.iloc[-1]
                    if pd.notna(x.get('prob_1')) and pd.notna(x.get('prob_2')):
                        p1, p2 = float(x['prob_1']), float(x['prob_2'])
                        pr = (p1, max(100 - p1 - p2, 1.0), p2)
                    elif pd.notna(x.get('bzz_p1')):
                        pr = (float(x['bzz_p1']), float(x['bzz_px']), float(x['bzz_p2']))
                probs.append(pr or (45.0, 27.0, 28.0))   # typisk 1X2-fordeling uden odds
            codes.append(m['match_code'])
        pr_r = preds[(preds['season'] == season) & (preds['round'] == r)].copy()
        pr_r['bet'] = pr_r['bet'].apply(_norm_bet)
        picks = {pl: [g.set_index('match_code')['bet'].get(c) for c in codes]
                 for pl, g in pr_r.groupby('player')}
        g = A[A['round'] == r]
        lives.append(dict(pairs=list(zip(g['player_a'], g['player_b'])), picks=picks, probs=probs))

    # Kommende runder: parring fra runde r−17 (samme program i hver afdeling)
    future = []
    for r in range(max(list(A['round'])) + 1, hi + 1):
        for back in (F.AFD_SIZE, 2 * F.AFD_SIZE):
            g = hs[hs['round'] == r - back]
            if not g.empty:
                future.append(list(zip(g['player_a'], g['player_b'])))
                break

    # Flere igangværende runder (sjældent): de første simuleres som kommende
    live = lives[-1] if lives else None
    if len(lives) > 1:
        future = [lv['pairs'] for lv in lives[:-1]] + future
    res = F.simulate(players, pts0, cor0, future, model, n=n, live=live)
    res['pts_now'] = res['player'].map(lambda p: pts0.get(p, 0.0))
    res['skill'] = res['player'].map(lambda p: model['skill'].get(p, 0.0))
    meta = dict(season=season, afd=afd, lo=lo, hi=hi, done=len(done),
                live=live_rounds, remaining=len(future) + len(live_rounds),
                generated=dt.datetime.now(dt.timezone.utc).strftime('%Y-%m-%d %H:%M'))
    return res, meta


def build_forecast_card(data_dir=DATA_DIR, focus_player=None):
    """(style_html, card_html) til Stilling-fanen; ('', '') hvis intet at vise."""
    try:
        df = pd.read_csv(os.path.join(data_dir, 'standings_forecast.csv'))
        meta = json.loads(open(os.path.join(data_dir, 'standings_forecast.json'), encoding='utf-8').read())
    except Exception:
        return '', ''
    df = df[df['player'] != F.INAKTIV]
    if df.empty or meta.get('remaining', 0) == 0:
        return '', ''

    def pct(v):
        return '<1 %' if 0 < v < 0.005 else f'{v * 100:.0f} %'
    rows = []
    for _, r in df.iterrows():
        me = ' me' if focus_player and r['player'] == focus_player else ''
        lo_, hi_ = int(r['pos_lo']), int(r['pos_hi'])
        rows.append(
            f'<tr class="fc-row{me}"><td>{r["player"]}</td>'
            f'<td class="fc-n">{r["pts_now"]:.0f}</td><td class="fc-n">{r["exp_pts"]:.1f}</td>'
            f'<td class="fc-n fc-w">{pct(r["p_win"])}</td>'
            f'<td class="fc-n">{pct(r["p_top3"])}</td>'
            f'<td class="fc-n fc-mut">{lo_}–{hi_}</td></tr>')
    live = ''
    if meta.get('live'):
        live = f' Runde {", ".join(map(str, meta["live"]))} er i gang: de spillede kampe tæller, resten simuleres ud fra jeres gæt og kampenes odds.'
    card = f'''<div class="card" id="h2h-forecast-card">
  <div class="ct">Prognose — afdeling {meta["afd"]} <span class="fc-mut" style="font-weight:600">· {meta["remaining"]} runder tilbage</span></div>
  <div style="overflow-x:auto"><table class="fc-t"><thead><tr><th>Spiller</th><th class="fc-n">Pt</th><th class="fc-n">Forv.</th><th class="fc-n">Vinder</th><th class="fc-n">Top 3</th><th class="fc-n">Plac.</th></tr></thead>
  <tbody>{"".join(rows)}</tbody></table></div>
  <div class="fc-note">Resten af afdelingen simuleret 20.000 gange.{live} Kommende runder: hver spillers niveau (antal rigtige i forhold til rundens snit, nyeste runder vægtet mest), modstander fra parringsprogrammet, og par der tipper ens ender oftere uafgjort. Pt = point nu, Forv. = forventede point efter sidste runde, Plac. = placering med 80 % sandsynlighed. Testet mod de fem tidligere afdelinger: når prognosen siger ca. 20 %, skete det ca. 20 % af gangene.</div>
</div>'''
    style = '''<style>
#h2h-forecast-card .fc-t{width:100%;border-collapse:collapse;font-size:12px}
#h2h-forecast-card .fc-t th{font-size:10px;font-weight:700;letter-spacing:.04em;text-transform:uppercase;color:var(--mut);text-align:left;padding:6px 5px;border-bottom:1px solid var(--bdr)}
#h2h-forecast-card .fc-t td{padding:6px 5px;border-bottom:1px solid var(--bdr);white-space:nowrap}
#h2h-forecast-card .fc-t td:first-child{white-space:normal;min-width:7em}
#h2h-forecast-card .fc-n{text-align:right;font-variant-numeric:tabular-nums}
#h2h-forecast-card th.fc-n{text-align:right}
#h2h-forecast-card .fc-mut{color:var(--mut)}
#h2h-forecast-card .fc-w{font-weight:700;color:var(--gld)}
#h2h-forecast-card .fc-row.me{background:rgba(245,158,11,.08);box-shadow:inset 3px 0 0 var(--gld);font-weight:700}
#h2h-forecast-card .fc-note{font-size:10.5px;color:var(--mut);padding:8px 8px 2px;white-space:normal}
</style>'''
    return style, card


def run(data_dir=DATA_DIR, verbose=True):
    """Beregn og gem prognosen (data/standings_forecast.csv + .json)."""
    res, meta = compute(data_dir)
    if res is None:
        print('⚠ Ingen H2H-data for sæsonen — ingen prognose')
        return None
    res.to_csv(os.path.join(data_dir, 'standings_forecast.csv'), index=False, float_format='%.4f')
    with open(os.path.join(data_dir, 'standings_forecast.json'), 'w', encoding='utf-8') as f:
        json.dump(meta, f, ensure_ascii=False)
    print(f"✓ Prognose afd. {meta['afd']} (runde {meta['lo']}-{meta['hi']}): {meta['done']} spillet, "
          f"i gang {meta['live']}, {meta['remaining']} tilbage")
    if verbose:
        show = res[res['player'] != F.INAKTIV]
        print(show[['player', 'pts_now', 'exp_pts', 'p_win', 'p_top3', 'pos_lo', 'pos_hi', 'skill']]
              .to_string(index=False, float_format=lambda v: f'{v:.2f}'))
    return res


if __name__ == '__main__':
    run()
