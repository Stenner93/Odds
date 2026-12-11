#!/usr/bin/env python3
"""tools/bzz_lookup.py — Diagnostik: hvad har Bzzoiro for de angivne kampe? Læser kun.
Brug: BZZ_MATCHES="Girona|Alaves|2026-12-16;Univ. Craiova|FC København|2026-12-17" """
import os, sys
sys.path.insert(0, os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), 'scripts'))
from bzzoiro import Bzzoiro
from team_aliases import known_names, source_name
bz = Bzzoiro(os.environ.get('BZZOIRO_TOKEN', ''),
             variants=lambda n: [source_name(n, 'bzzoiro'), n] + known_names(n))
for spec in os.environ.get('BZZ_MATCHES', '').split(';'):
    if not spec.strip():
        continue
    h, a, d = [x.strip() for x in spec.split('|')]
    print(f'== {h} - {a} ({d})')
    for ev in bz.events_on(d):
        if any(bz._score(t, ev.get(k, '')) >= 70 for t in (h, a) for k in ('home_team', 'away_team')):
            print(f"   kandidat: {ev.get('home_team')} - {ev.get('away_team')} | {ev.get('league', {}) if not isinstance(ev.get('league'), dict) else ev['league'].get('name')} | {ev.get('status')} | id {ev.get('id')}")
    ev, sw = bz.find(h, a, d)
    print(f"   valgt: {ev and (ev.get('home_team'), ev.get('away_team'), ev.get('event_date'))} byttet={sw}")
    if ev:
        print('   odds:', bz._get(f"/events/{ev['id']}/odds/"))
        j = bz._get(f"/events/{ev['id']}/prediction/") or {}
        print('   prediction:', (j.get('markets') or {}).get('match_result'), 'created', j.get('created_at'))
