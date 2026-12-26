#!/usr/bin/env python3
"""tools/bzz_history.py — Diagnostik: find historiske kampe i Bzzoiro og vis stillingen
efter 90 min, forlænget tid og straffe. Læser kun.

Input (env BZZ_HIST, en kamp pr. linje eller adskilt af ';'):
    kode|hjemme|ude|fra-dato|til-dato|vores_resultat
Alle møder mellem holdene i perioden listes, så man selv kan vælge det rigtige
(fx når holdene både mødtes i liga og pokal).
"""
import os, sys
sys.path.insert(0, os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), 'scripts'))
from bzzoiro import Bzzoiro
from team_aliases import known_names, source_name

bz = Bzzoiro(os.environ.get('BZZOIRO_TOKEN', ''),
             variants=lambda n: [source_name(n, 'bzzoiro'), n] + list(known_names(n) or []))


def team_events(name, lo, hi):
    out = {}
    for v in dict.fromkeys(x for x in [source_name(name, 'bzzoiro'), name] + list(known_names(name) or []) if x):
        off = 0
        while True:
            j = bz._get('/events/', {'team_name': v, 'date_from': lo, 'date_to': hi, 'limit': 200, 'offset': off})
            if not j:
                break
            for e in j.get('results', []):
                out[e['id']] = e
            if not j.get('next') or off >= 800:
                break
            off += 200
        if out:
            break
    return list(out.values())


def lg(e):
    l = e.get('league')
    return l.get('name') if isinstance(l, dict) else (l or '')


raw = os.environ.get('BZZ_HIST', '')
specs = [s for s in raw.replace('\n', ';').split(';') if s.strip()]
for spec in specs:
    code, h, a, lo, hi, ours = [x.strip() for x in spec.split('|')]
    evs = team_events(h, lo, hi) or team_events(a, lo, hi)
    hits = []
    for e in evs:
        eh, ea = e.get('home_team', ''), e.get('away_team', '')
        d = min(bz._score(h, eh), bz._score(a, ea))
        s = min(bz._score(h, ea), bz._score(a, eh))
        if max(d, s) >= 80:
            hits.append((e, s > d))
    if not hits:
        print(f'HIST {code} {h}-{a} vores={ours}: IKKE FUNDET ({len(evs)} kampe for holdet)')
        continue
    for e, sw in sorted(hits, key=lambda t: t[0].get('event_date', '')):
        if 'extra_time_score' not in e:
            e = {**e, **(bz._get(f"/events/{e['id']}/") or {})}
        print(f"HIST {code} {h}-{a} vores={ours}: {str(e.get('event_date'))[:10]} {e.get('home_team')}-{e.get('away_team')}"
              f" [{lg(e)}] status={e.get('status')} 90min={e.get('home_score')}-{e.get('away_score')}"
              f" forl={e.get('extra_time_score')} straffe={e.get('penalty_shootout')}{' BYTTET' if sw else ''}")
print(f'(Bzzoiro-kald: {bz.calls})')
