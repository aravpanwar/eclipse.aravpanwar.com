# Totality Path & Nearby Locations
# Copyright (C) 2026 Arav Panwar
#
# This program is free software: you can redistribute it and/or modify it
# under the terms of the GNU Affero General Public License as published by
# the Free Software Foundation, either version 3 of the License, or (at your
# option) any later version. See <https://www.gnu.org/licenses/>.

"""Fetch the travel advice again for every eclipse still to come.

    python scripts/refresh_advisories.py

Only the advice changes: the places, times and paths stay as the last full
build left them, so this needs nothing beyond the standard library and runs
in seconds. The same countries are asked about as at that build. A file is
rewritten only when the advice itself has changed, not merely the time it
was checked, so the weekly run in .github/workflows/advisories.yml commits
only real changes. Past eclipses are left alone: their pages put the advice
away once the date has gone.
"""
import json
import sys
from datetime import date
from pathlib import Path

sys.stdout.reconfigure(encoding='utf-8')
ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / 'src'))

from eclipse import advisories, event  # noqa: E402


def same(a, b):
    """The same advice, whenever it was checked."""
    def strip(d):
        return {cc: {k: v for k, v in x.items() if k != 'checked_at'} for cc, x in d.items()}
    return strip(a) == strip(b)


changed = []
for e in event.available():
    out = ROOT / 'data' / 'out' / f'{e}-places.json'
    site = ROOT / 'docs' / 'data' / f'{e}-places.json'
    if event.day(e) < date.today() or not out.exists() or not site.exists():
        continue
    blob = json.loads(out.read_text(encoding='utf-8'))
    old = blob['advisories']['by_country']
    fresh = advisories.fetch_all(sorted(old))
    for ad in fresh.values():
        if ad.unknown_statuses:
            print(f'  WARNING unrecognised alert_status for {ad.country}: {ad.unknown_statuses}')
    new = {cc: ad.as_dict() for cc, ad in fresh.items()}
    if same(old, new):
        print(f'{e}  unchanged, {len(new)} countries')
        continue

    blob['advisories']['by_country'] = new
    out.write_text(json.dumps(blob, ensure_ascii=False, indent=1), encoding='utf-8')
    page = json.loads(site.read_text(encoding='utf-8'))
    page['advisories'] = advisories.for_site(new, page['countries'])
    site.write_text(json.dumps(page, separators=(',', ':'), ensure_ascii=False), encoding='utf-8')
    moved = sorted(cc for cc in new if old.get(cc, {}).get('reviewed_at') != new[cc]['reviewed_at']
                   or old.get(cc, {}).get('worst') != new[cc]['worst'])
    print(f'{e}  updated: {", ".join(moved)}')
    changed.append(e)

print(f'changed           {", ".join(changed) or "none"}')
