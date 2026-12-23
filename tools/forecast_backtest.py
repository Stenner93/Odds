#!/usr/bin/env python3
"""
tools/forecast_backtest.py — Test af H2H-prognosen mod afsluttede afdelinger.

For hver afsluttet afdeling (sæson 3 afd. 1-3, sæson 4 afd. 1-2) "stoppes tiden"
efter 0..16 spillede runder: modellen kender kun runder FØR det tidspunkt.
Måler:
  1) enkelt-opgør: log-loss for V/U/T (dygtighed vs. ren tilfældighed, +/- parhistorik)
  2) afdelingsvinder: gennemsnitlig sandsynlighed givet til den faktiske vinder
  3) kalibrering: P(vinder)/P(top 3) i spande mod faktisk hyppighed
"""
import os, sys, itertools
import numpy as np, pandas as pd
ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(ROOT, 'scripts'))
from config import _norm_bet
import h2h_forecast as F

D = os.path.join(ROOT, 'data')
h2h = pd.read_csv(os.path.join(D, 'h2h.csv'))
obs = F.build_obs(h2h, pd.read_csv(os.path.join(D, 'predictions.csv')),
                  pd.read_csv(os.path.join(D, 'weekly_matches.csv')), _norm_bet)
DIS = F.build_disagree(pd.read_csv(os.path.join(D, 'predictions.csv')), _norm_bet)
h2h = h2h.dropna(subset=['correct_a', 'correct_b'])
h2h['key'] = [F.rkey(s, r) for s, r in zip(h2h['season'], h2h['round'])]
print(f"Historik: {obs[['season','round']].drop_duplicates().shape[0]} runder, "
      f"{len(obs)} spiller-runder, sæsoner {sorted(obs['season'].unique())}")

def pair_probs(model, a, b, n=6000, shift=0.0, seed=3):
    rng = np.random.default_rng(seed)
    R = rng.normal(model['mu'], model['sd_R'], n)
    e = F.pair_noise(rng, model, [(a, b)], [a, b], n)
    def draw(i, p, extra=0.0):
        if p == F.INAKTIV:
            return np.zeros(n)
        return np.clip(np.rint(R + model['skill'].get(p, 0) + extra + e[:, i]), 0, 10)
    ca, cb = draw(0, a, shift / 2), draw(1, b, -shift / 2)
    return np.array([(ca > cb).mean(), (ca == cb).mean(), (ca < cb).mean()])

# ── 1) Enkelt-opgør ───────────────────────────────────────────────────────
ev = h2h[(h2h['player_a'] != F.INAKTIV) & (h2h['player_b'] != F.INAKTIV)]
ev = ev[ev['key'] >= F.rkey(3, 18)]          # mindst én afdelings historik i forvejen
def opg_logloss(decay, shrink, beta=0.0, zero=False, use_rho=True):
    cache, ll = {}, []
    for _, r in ev.iterrows():
        k = r['key']
        if k not in cache:
            m = F.fit(obs, k, decay, shrink, dis=DIS if use_rho else None)
            if zero:
                m['skill'] = {}
            cache[k] = m
        m = cache[k]
        shift = 0.0
        if beta:
            past = h2h[(h2h['key'] < k) & (((h2h['player_a'] == r['player_a']) & (h2h['player_b'] == r['player_b'])) |
                                          ((h2h['player_a'] == r['player_b']) & (h2h['player_b'] == r['player_a'])))]
            if len(past):
                d = np.where(past['player_a'] == r['player_a'], past['correct_a'] - past['correct_b'],
                             past['correct_b'] - past['correct_a'])
                exp = m['skill'].get(r['player_a'], 0) - m['skill'].get(r['player_b'], 0)
                shift = beta * (d.mean() - exp)
        p = pair_probs(m, r['player_a'], r['player_b'], shift=shift)
        o = 0 if r['correct_a'] > r['correct_b'] else (1 if r['correct_a'] == r['correct_b'] else 2)
        ll.append(-np.log(max(p[o], 1e-4)))
    return float(np.mean(ll))

print(f"\n1) Enkelt-opgør ({len(ev)} opgør, log-loss — lavere er bedre; ren gætning = {np.log(3):.3f})")
print(f"   ren tilfældighed (ingen dygtighed): {opg_logloss(0.99, 8, zero=True, use_rho=False):.4f}")
print(f"   ren tilfældighed + ens-tipning:     {opg_logloss(0.97, 8, zero=True):.4f}")
print(f"   dygtighed uden ens-tipning:         {opg_logloss(0.97, 8, use_rho=False):.4f}")
best = None
for decay, shrink in itertools.product([0.97, 0.99, 1.0], [4, 8, 16, 32]):
    v = opg_logloss(decay, shrink)
    print(f"   dygtighed decay={decay} shrink={shrink}: {v:.4f}")
    if best is None or v < best[0]:
        best = (v, decay, shrink)
print(f"   bedst: decay={best[1]} shrink={best[2]} ({best[0]:.4f})")
for beta in (0.25, 0.5):
    print(f"   + parhistorik beta={beta}: {opg_logloss(best[1], best[2], beta=beta):.4f}")
F.PARAMS.update(decay=best[1], shrink=best[2])

# ── 2+3) Afdelinger ───────────────────────────────────────────────────────
def final_table(sub):
    ra = sub[['player_a', 'correct_a', 'h2h_pts_a']].set_axis(['player', 'c', 'p'], axis=1)
    rb = sub[['player_b', 'correct_b', 'h2h_pts_b']].set_axis(['player', 'c', 'p'], axis=1)
    t = pd.concat([ra, rb]).groupby('player')[['p', 'c']].sum()
    return t

rows = []
for season, afd in [(3, 1), (3, 2), (3, 3), (4, 1), (4, 2)]:
    lo, hi = F.afd_range(afd)
    A = h2h[(h2h['season'] == season) & (h2h['round'] >= lo) & (h2h['round'] <= hi)]
    if A['round'].nunique() < F.AFD_SIZE:
        continue
    fin = final_table(A).sort_values(['p', 'c'], ascending=False)
    winner = fin.index[0]
    top3 = set(fin.index[:3])
    players = sorted(set(A['player_a']) | set(A['player_b']))
    for k in range(0, F.AFD_SIZE):
        played = A[A['round'] < lo + k]
        t = final_table(played) if len(played) else pd.DataFrame(columns=['p', 'c'])
        future = [list(zip(g['player_a'], g['player_b'])) for _, g in A[A['round'] >= lo + k].groupby('round')]
        for zero in (False, True):
            m = F.fit(obs, F.rkey(season, lo + k), dis=DIS)
            if zero:
                m['skill'] = {}
            res = F.simulate(players, t['p'].to_dict(), t['c'].to_dict(), future, m, n=4000)
            for _, r in res.iterrows():
                rows.append(dict(season=season, afd=afd, k=k, zero=zero, player=r['player'],
                                 p_win=r['p_win'], p_top3=r['p_top3'],
                                 won=r['player'] == winner, top3=r['player'] in top3))
    print(f"   S{season} afd. {afd}: vinder {winner} ({fin.iloc[0]['p']:.0f} p)")
R = pd.DataFrame(rows)

print("\n2) Sandsynlighed givet til den faktiske afdelingsvinder (gennemsnit over afdelinger)")
print("   efter runde:  " + "  ".join(f"{k:>4}" for k in (0, 4, 8, 12, 16)))
for zero, name in ((False, 'model          '), (True, 'kun stilling   ')):
    x = R[(R['zero'] == zero) & R['won']].groupby('k')['p_win'].mean()
    print(f"   {name}" + "  ".join(f"{x.get(k, np.nan):4.0%}" for k in (0, 4, 8, 12, 16)))
n_pl = R.groupby(['season', 'afd'])['player'].nunique().mean()
print(f"   (ren gætning: {1 / n_pl:.0%})")
for zero, name in ((False, 'model'), (True, 'kun stilling')):
    x = R[R['zero'] == zero]
    bw = ((x['p_win'] - x['won']) ** 2).mean()
    b3 = ((x['p_top3'] - x['top3']) ** 2).mean()
    print(f"   Brier {name:13}: vinder {bw:.4f}   top 3 {b3:.4f}")

print("\n3) Kalibrering (model): forudsagt vs. faktisk")
x = R[~R['zero']]
for col, act in (('p_win', 'won'), ('p_top3', 'top3')):
    b = pd.cut(x[col], [-.001, .05, .15, .3, .5, .7, .9, 1.0])
    t = x.groupby(b, observed=True).agg(forudsagt=(col, 'mean'), faktisk=(act, 'mean'), n=(act, 'size'))
    print(f"   {col}:")
    for iv, r in t.iterrows():
        print(f"     {str(iv):14} forudsagt {r['forudsagt']:5.1%}  faktisk {r['faktisk']:5.1%}  (n={r['n']})")
