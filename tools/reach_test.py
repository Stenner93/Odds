#!/usr/bin/env python3
"""tools/reach_test.py — Kan GitHub-maskinerne nå ELO-/forudsigelseskilderne? Læser kun."""
import re, time, datetime, requests
UA = {'User-Agent': 'Mozilla/5.0'}
d = datetime.date.today().isoformat()
for name, url in [('ClubElo API', f'http://api.clubelo.com/{d}'),
                  ('clubelo.com side', 'https://clubelo.com/'),
                  ('N20 dato-feed', f'https://numbertwenty.io/predict_grouped?date={d}&tz_offset=0')]:
    t = time.time()
    try:
        r = requests.get(url, headers=UA, timeout=25)
        n = len(re.findall(r'<td class="r">\d+<', r.text)) if 'clubelo.com/' in r.url and 'api' not in url else ''
        print(f'{name:18} HTTP {r.status_code} {len(r.content):>8} bytes {time.time()-t:5.1f}s {n and f"({n} ELO-rækker)"}')
    except Exception as e:
        print(f'{name:18} FEJL efter {time.time()-t:.1f}s: {str(e)[:120]}')
