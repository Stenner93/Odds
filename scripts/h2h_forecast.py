"""
h2h_forecast.py — Monte Carlo-prognose for H2H-stillingen i en afdeling.

Model (valideret mod tidligere afdelinger med tools/forecast_backtest.py):
  rigtige(spiller, runde) = rundeniveau + dygtighed(spiller) + støj
    * rundeniveau: fælles for alle i runden (nogle kuponer er svære) ~ N(mu, sd_R)
    * dygtighed: spillerens gennemsnitlige afvigelse fra rundens snit i tidligere
      runder (alle sæsoner), nyeste vægtet mest og trukket mod 0 ved få runder
    * støj: individuel ~ N(0, sd_e)
  Afrundet til hele rigtige (0-10). "Ualmindeligt inaktiv" får altid 0.
  Den igangværende runde simuleres i stedet kamp for kamp: spillernes faktiske
  gæt mod kampenes sandsynligheder fra odds (allerede spillede kampe = facit).
  Stilling: H2H-point (3/1/0), ved pointlighed flest rigtige (som 05_standings).
"""
import numpy as np
import pandas as pd

AFD_SIZE = 17
INAKTIV = 'Ualmindeligt inaktiv'
WIN, DRAW = 3, 1

# Parametre — sat ud fra backtesten (se tools/forecast_backtest.py)
PARAMS = dict(decay=0.99, shrink=8.0)


def rkey(season, rnd):
    return int(season) * 1000 + int(rnd)


def afd_of(rnd):
    return (int(rnd) - 1) // AFD_SIZE + 1


def afd_range(afd):
    return (afd - 1) * AFD_SIZE + 1, afd * AFD_SIZE


# ── Historik: rigtige pr. spiller og runde ────────────────────────────────
def build_obs(h2h, preds, matches, norm_bet):
    """(season, round, player, correct). H2H-filen er facit hvor den findes
    (sæson 3+); ellers beregnes rigtige fra gæt og resultater (kun hele runder)."""
    rows = []
    hh = h2h.dropna(subset=['correct_a', 'correct_b'])
    for a, b in (('player_a', 'correct_a'), ('player_b', 'correct_b')):
        rows.append(hh[['season', 'round', a, b]].rename(columns={a: 'player', b: 'correct'}))
    obs = pd.concat(rows, ignore_index=True)
    have = set(zip(obs['season'], obs['round']))

    p = preds.copy()
    p['bet'] = p['bet'].apply(norm_bet)
    m = matches[['season', 'round', 'match_code', 'result']].copy()
    m['result'] = m['result'].apply(norm_bet)
    full = m.groupby(['season', 'round'])['result'].apply(lambda s: s.notna().all())
    full = set(full[full].index)
    x = p.merge(m, on=['season', 'round', 'match_code'], how='inner')
    x = x[[(s, r) in full and (s, r) not in have for s, r in zip(x['season'], x['round'])]]
    x['correct'] = (x['bet'].notna() & (x['bet'] == x['result'])).astype(int)
    calc = x.groupby(['season', 'round', 'player'], as_index=False)['correct'].sum()
    obs = pd.concat([obs, calc], ignore_index=True)
    obs = obs.drop_duplicates(['season', 'round', 'player'])
    # Runder hvor spilleren ikke afgav et eneste gæt (ikke med den sæson, eller
    # glemte kuponen) siger intet om dygtighed — de gav før -3 i "dygtighed".
    sub = p[p['bet'].notna()].groupby(['season', 'round', 'player']).size()
    known = set(zip(p['season'], p['round']))
    obs = obs[[((s, r, pl) in sub.index) or ((s, r) not in known)
               for s, r, pl in zip(obs['season'], obs['round'], obs['player'])]]
    obs['key'] = [rkey(s, r) for s, r in zip(obs['season'], obs['round'])]
    return obs.sort_values('key').reset_index(drop=True)


def build_disagree(preds, norm_bet):
    """Pr. runde: hvor stor en andel af kampene to spillere tippede forskelligt.
    Returnerer {key: (spillerliste, matrix)} — kun spillere med >= 8 afgivne gæt."""
    p = preds.copy()
    p['bet'] = p['bet'].apply(norm_bet)
    p = p.dropna(subset=['bet']).drop_duplicates(['season', 'round', 'match_code', 'player'])
    out = {}
    for (s, r), g in p.groupby(['season', 'round']):
        t = g.pivot(index='player', columns='match_code', values='bet')
        t = t[t.notna().sum(1) >= 8]
        if len(t) < 2:
            continue
        v = t.values
        both = (pd.notna(v)[:, None, :] & pd.notna(v)[None, :, :])
        diff = ((v[:, None, :] != v[None, :, :]) & both).sum(2)
        n = both.sum(2)
        with np.errstate(invalid='ignore', divide='ignore'):
            q = np.where(n >= 8, diff / n, np.nan)
        out[rkey(s, r)] = (list(t.index), q)
    return out


def pair_disagreement(dis, before_key, decay):
    """Vægtet gennemsnitlig uenighed pr. par (frozenset) før before_key."""
    keys = sorted(k for k in dis if k < before_key)
    num, den = {}, {}
    for i, k in enumerate(keys):
        w = decay ** (len(keys) - 1 - i)
        pl, q = dis[k]
        for a in range(len(pl)):
            for b in range(a + 1, len(pl)):
                if not np.isnan(q[a, b]):
                    f = frozenset((pl[a], pl[b]))
                    num[f] = num.get(f, 0.0) + w * q[a, b]
                    den[f] = den.get(f, 0.0) + w
    return {f: num[f] / den[f] for f in num if den[f] > 0.5}


def fit(obs, before_key, decay=None, shrink=None, dis=None, h2h=None):
    """Dygtighed og spredninger ud fra runder før before_key (ingen fremtidsviden)."""
    decay = PARAMS['decay'] if decay is None else decay
    shrink = PARAMS['shrink'] if shrink is None else shrink
    o = obs[(obs['key'] < before_key) & (obs['player'] != INAKTIV)].copy()
    rm = o.groupby('key')['correct'].transform('mean')
    o['res'] = o['correct'] - rm
    keys = sorted(o['key'].unique())
    age = {k: len(keys) - 1 - i for i, k in enumerate(keys)}   # 0 = seneste runde
    o['w'] = [decay ** age[k] for k in o['key']]
    g = o.groupby('player').apply(lambda d: pd.Series({'sw': d['w'].sum(), 'swr': (d['w'] * d['res']).sum()}),
                                  include_groups=False)
    skill = (g['swr'] / (g['sw'] + shrink)).to_dict()
    o['res2'] = o['res'] - o['player'].map(skill)
    rmeans = o.groupby('key')['correct'].mean()
    sd_e = float(o['res2'].std()) if len(o) > 10 else 1.4
    # Par-korrelation: Var(forskel) ≈ alpha × antal kampe med forskellige gæt
    # (målt: 0,83). Par der tipper ens -> høj korrelation -> flere uafgjorte.
    alpha, qbar, rho = 0.83, 0.44, {}
    if dis is not None:
        q = pair_disagreement(dis, before_key, decay)
        if q:
            qbar = float(np.mean(list(q.values())))
            for f, v in q.items():
                rho[f] = float(np.clip(1 - alpha * 10 * v / (2 * sd_e ** 2), 0.0, 0.95))
    rho_default = float(np.clip(1 - alpha * 10 * qbar / (2 * sd_e ** 2), 0.0, 0.95))
    return {
        'rho': rho, 'rho_default': rho_default,
        'skill': skill,
        'mu': float(rmeans.tail(60).mean()) if len(rmeans) else 5.0,
        'sd_R': float(rmeans.tail(60).std()) if len(rmeans) > 2 else 1.2,
        'sd_e': sd_e,
    }


def pair_noise(rng, model, pairs, players, n):
    """Individuel støj (n x P), korreleret inden for hvert par i runden."""
    idx = {p: i for i, p in enumerate(players)}
    e = rng.normal(0, 1, size=(n, len(players)))
    for a, b in pairs:
        if a in idx and b in idx:
            r = model.get('rho', {}).get(frozenset((a, b)), model.get('rho_default', 0.0))
            z = rng.normal(0, 1, n)
            e[:, idx[a]] = np.sqrt(1 - r) * e[:, idx[a]] + np.sqrt(r) * z
            e[:, idx[b]] = np.sqrt(1 - r) * e[:, idx[b]] + np.sqrt(r) * z
    return e * model['sd_e']


# ── Simulation ────────────────────────────────────────────────────────────
def simulate(players, pts0, cor0, future, model, n=20000, live=None, seed=1):
    """
    players : liste af spillere i afdelingen
    pts0, cor0 : nuværende H2H-point og rigtige (dict)
    future : liste af runder; hver runde = liste af (a, b)
    live   : valgfri igangværende runde: dict(pairs=[(a,b)], picks={spiller: [gæt]},
             probs=[(p1,px,p2) eller facit '1'/'X'/'2' pr. kamp])
    Returnerer DataFrame med sandsynligheder pr. spiller.
    """
    rng = np.random.default_rng(seed)
    idx = {p: i for i, p in enumerate(players)}
    P = len(players)
    pts = np.tile(np.array([pts0.get(p, 0) for p in players], float), (n, 1))
    cor = np.tile(np.array([cor0.get(p, 0) for p in players], float), (n, 1))
    skill = np.array([model['skill'].get(p, 0.0) for p in players])
    inakt = np.array([p == INAKTIV for p in players])

    def score(c, pairs):
        for a, b in pairs:
            if a not in idx or b not in idx:
                continue
            ia, ib = idx[a], idx[b]
            ca, cb = c[:, ia], c[:, ib]
            pts[:, ia] += np.where(ca > cb, WIN, np.where(ca == cb, DRAW, 0))
            pts[:, ib] += np.where(cb > ca, WIN, np.where(ca == cb, DRAW, 0))
            cor[:, ia] += ca
            cor[:, ib] += cb

    if live:
        # Kamp for kamp: fælles udfald for alle spillere -> korrelation kommer af sig selv
        c = np.zeros((n, P))
        for j, pr in enumerate(live['probs']):
            if isinstance(pr, str):
                out = np.full(n, pr)
            else:
                p = np.array(pr, float); p = p / p.sum()
                out = rng.choice(np.array(['1', 'X', '2']), size=n, p=p)
            for pl, picks in live['picks'].items():
                if pl in idx and j < len(picks) and picks[j]:
                    c[:, idx[pl]] += (out == picks[j])
        score(c, live['pairs'])

    for pairs in future:
        R = rng.normal(model['mu'], model['sd_R'], size=(n, 1))
        x = R + skill[None, :] + pair_noise(rng, model, pairs, players, n)
        c = np.clip(np.rint(x), 0, 10)
        c[:, inakt] = 0
        score(c, pairs)

    # Placering: point, så rigtige, så tilfældig (bryder rest-lighed)
    tie = rng.random((n, P)) * 1e-3
    order = np.argsort(-(pts * 1000 + cor + tie), axis=1)
    pos = np.empty_like(order)
    pos[np.arange(n)[:, None], order] = np.arange(1, P + 1)[None, :]
    out = pd.DataFrame({
        'player': players,
        'p_win': (pos == 1).mean(0),
        'p_top3': (pos <= 3).mean(0),
        'p_last': (pos == P - (1 if inakt.any() else 0)).mean(0),
        'exp_pts': pts.mean(0),
        'exp_pos': pos.mean(0),
        'pos_lo': np.percentile(pos, 10, axis=0),
        'pos_hi': np.percentile(pos, 90, axis=0),
    })
    return out.sort_values(['exp_pts', 'p_win'], ascending=False).reset_index(drop=True)
