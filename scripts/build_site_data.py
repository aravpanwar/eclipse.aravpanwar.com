# Totality Path & Nearby Locations
# Copyright (C) 2026 Arav Panwar
#
# This program is free software: you can redistribute it and/or modify it
# under the terms of the GNU Affero General Public License as published by
# the Free Software Foundation, either version 3 of the License, or (at your
# option) any later version. See <https://www.gnu.org/licenses/>.

"""Trim the dataset for the browser.

Short keys and rounded numbers: the full CSV stays the download, this is what
the page loads on every visit.

Local clock times of totality, and of the peak at towns outside the path,
are worked out here, not in the browser, so
every visitor sees the same times whatever their browser's time-zone data.
That needs a current tz database: install tzdata 2026.3 or later.
"""
import importlib.metadata
import json
import math
import sys
from datetime import datetime, timedelta, timezone
from pathlib import Path
from zoneinfo import ZoneInfo

sys.stdout.reconfigure(encoding='utf-8')
ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / 'src'))
from eclipse import advisories, event  # noqa: E402

EVENT = event.from_argv()
# A path drawn past 180 degrees gets its towns in the same range, so the map
# and the chart along the path put them beside it.
WINDOW = event.settings(EVENT).get('lon_window')

src = json.loads((ROOT / 'data' / 'out' / f'{EVENT}-places.json')
                 .read_text(encoding='utf-8'))
OUT = ROOT / 'docs' / 'data'
OUT.mkdir(parents=True, exist_ok=True)

# Morocco moved to permanent UTC+0 on 2026-09-20 (tz 2026c). Older tz data
# puts it on UTC+1 and every Moroccan time an hour late, so refuse to build.
# Checked on a fixed date after the change: before it, UTC+1 was right.
DAY = datetime.fromisoformat(f'{EVENT}T00:00:00+00:00')
if datetime(2027, 8, 2, 9, tzinfo=timezone.utc).astimezone(ZoneInfo('Africa/Casablanca')).utcoffset():
    sys.exit('expected tz data from 2026c or later (Morocco on UTC+0): pip install "tzdata>=2026.3"')
try:
    TZ_VERSION = importlib.metadata.version('tzdata')
except importlib.metadata.PackageNotFoundError:
    TZ_VERSION = 'system'


def to_second(t):
    return (t + timedelta(microseconds=500_000)).replace(microsecond=0)


def local_date(t):
    """'31 March' where the local date is not the eclipse's date, else None.

    2033's path starts in Russia east of the date line, where the eclipse of
    30 March UTC falls on the morning of 31 March.
    """
    return None if t.date() == DAY.date() else f'{t.day} {t:%B}'


def local_times(p):
    """Start and end of totality as local HH:MM:SS, the UTC offset in minutes, and the date.

    To the second, not the minute: a start cut to the minute reads up to a
    minute early, and someone could take their glasses off by it.
    """
    mid = DAY + timedelta(hours=p['max_eclipse_ut_hours'])
    half = timedelta(seconds=p['duration_seconds'] / 2)
    zone = ZoneInfo(p['timezone'])
    start = to_second(mid - half).astimezone(zone)
    end = to_second(mid + half).astimezone(zone)
    return (start.strftime('%H:%M:%S'), end.strftime('%H:%M:%S'),
            int(start.utcoffset().total_seconds() // 60), local_date(start))

places = []
for p in src['places']:
    t0, t1, offset, date = local_times(p)
    places.append({
        'i': p['geonameid'],
        'n': p['name'],
        'c': p['country_code'],
        'y': round(p['latitude'], 4),
        'x': round(event.frame(p['longitude'], WINDOW), 4),
        'p': p['population'],
        'd': round(p['duration_seconds'], 1),
        's': round(p['seconds_sacrificed'], 1),
        'a': round(p['sun_altitude_deg'], 1),
        'u': round(p['max_eclipse_ut_hours'], 4),
        'k': p['distance_from_centerline_km'],
        'w': p['mean_cloud_percent'],
        'q': p['clear_sky_probability'],
        'z': p['timezone'],
        't0': t0,
        't1': t1,
        'o': offset,
        **({'dl': date} if date else {}),
    })

names = {p['country_code']: p['country'] for p in src['places']}
adv = advisories.for_site(src['advisories']['by_country'], names)

payload = {
    'event': {
        'id': src['event']['id'],
        'label': src['event']['label'],
        'delta_t': src['event']['delta_t_seconds'],
        'peak': src['event']['greatest_duration']['duration_seconds'],
        'peak_lat': src['event']['greatest_duration']['latitude_deg'],
        'peak_lon': src['event']['greatest_duration']['longitude_deg'],
        'tz_version': TZ_VERSION,
    },
    'countries': names,
    'caveats': src['event']['caveats'],
    'sources': src['sources'],
    'advisories': adv,
    'issuer': src['advisories']['issuer'],
    'places': places,
}

dest = OUT / f'{EVENT}-places.json'
dest.write_text(json.dumps(payload, separators=(',', ':'), ensure_ascii=False),
                encoding='utf-8')
print(f'places  {len(places)}')
print(f'wrote   {dest.relative_to(ROOT)} ({dest.stat().st_size // 1024} KB)')

outside_src = json.loads((ROOT / 'data' / 'out' / f'{EVENT}-outside.json')
                         .read_text(encoding='utf-8'))
outside = []
for p in outside_src['places']:
    mid = (DAY + timedelta(hours=p['max_eclipse_ut_hours'])).astimezone(ZoneInfo(p['timezone']))
    outside.append({
        'i': p['geonameid'],
        'n': p['name'],
        'c': p['country_code'],
        'y': round(p['latitude'], 4),
        'x': round(event.frame(p['longitude'], WINDOW), 4),
        'p': p['population'],
        # Rounded down, and never 100: a partial eclipse of 99.96% must not
        # read 100.0%. The dataset keeps three decimals, so 99.9996 is stored
        # as 100.000 there.
        'v': min(math.floor(p['obscuration_percent'] * 10) / 10, 99.9),
        'm': mid.strftime('%H:%M'),
        'o': int(mid.utcoffset().total_seconds() // 60),
        **({'dl': local_date(mid)} if local_date(mid) else {}),
        'a': round(p['sun_altitude_deg'], 1),
        'e': round(p['km_to_edge_of_totality'], 1),
        'k': round(p['km_to_centre_line'], 1),
    })
outside.sort(key=lambda r: r['e'])

dest = OUT / f'{EVENT}-outside.json'
dest.write_text(json.dumps({
    'range_km': outside_src['range_km'],
    'countries': outside_src['countries'],
    'places': outside,
}, separators=(',', ':'), ensure_ascii=False), encoding='utf-8')
print(f'outside {len(outside)}')
print(f'wrote   {dest.relative_to(ROOT)} ({dest.stat().st_size // 1024} KB)')
