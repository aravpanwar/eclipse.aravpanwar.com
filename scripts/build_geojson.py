# Totality Path & Nearby Locations
# Copyright (C) 2026 Arav Panwar
#
# This program is free software: you can redistribute it and/or modify it
# under the terms of the GNU Affero General Public License as published by
# the Free Software Foundation, either version 3 of the License, or (at your
# option) any later version. See <https://www.gnu.org/licenses/>.

"""Emit the path of totality as GeoJSON for the map."""
import json
import sys
from pathlib import Path

sys.stdout.reconfigure(encoding='utf-8')
ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / 'src'))

import eclipse.local_circumstances as L
from eclipse import event
from eclipse.path import centerline_latitude, lon_window

EVENT = event.from_argv()
E = L.Elements.from_json(ROOT / 'data' / 'elements' / f'{EVENT}.json')
E.lat_window = event.settings(EVENT).get('lat_window')
OUT = ROOT / 'docs' / 'data'
OUT.mkdir(parents=True, exist_ok=True)


def visible_totality(lat, lon):
    """Totality with the Sun above the horizon, as for the towns.

    The shadow alone also falls inside the umbra on the night side of the
    Earth near sunrise and sunset, which nobody sees.
    """
    c = L.compute(lat, lon, 0.0, E)
    return c.in_totality and c.sun_altitude_deg >= 0.0


def limits(lon, centre_lat, step=0.02):
    """South and north edge of totality at this longitude.

    Walks out from the centre line on a fixed grid of latitudes, so it needs
    no bounds and works in either hemisphere. Each edge, found between the
    last grid latitude in totality and the first one past it, is narrowed by
    bisection to about 10 m, so the band agrees with the towns' own figures.
    """
    def inside(k):
        return visible_totality(k * step, lon)

    k = round(centre_lat / step)
    if not inside(k):
        return None, None
    # A path that doubles back (2033) is drawn only within its lat_window,
    # as the drawing of any path is cropped to its lon_window.
    south, north = E.lat_window or (-90.0, 90.0)
    lo, hi = k, k + 1
    while inside(lo - 1) and (lo - 1) * step >= south:
        lo -= 1
    while inside(hi) and hi * step <= north:
        hi += 1

    def edge(a, b):
        # a is in totality and b is not: close in on the boundary between.
        for _ in range(12):
            m = (a + b) / 2
            if visible_totality(m, lon):
                a = m
            else:
                b = m
        return (a + b) / 2

    # Where the walk stopped at the lat_window, the window is the edge.
    s = lo * step if (lo - 1) * step < south else edge(lo * step, (lo - 1) * step)
    n = (hi - 1) * step if hi * step > north else edge((hi - 1) * step, hi * step)
    return s, n


def seed(lon, near):
    """A latitude in visible totality at this longitude, searched around near.

    Past the ends of the centre line, at sunrise and sunset, totality still
    reaches the ground for some way at the edge of the shadow. There is no
    centre line to walk out from, so the band is found from any point in it.
    """
    lo, hi = E.lat_window or (-90.0, 90.0)
    for i in range(0, 301):
        for lat in ((near + i * 0.05, near - i * 0.05) if i else (near,)):
            if lo <= lat <= hi and visible_totality(lat, lon):
                return lat
    return None


lon_lo, lon_hi = lon_window(E, event.settings(EVENT).get('lon_window'))
print(f'longitudes        {lon_lo} to {lon_hi}')
centre, north, south = [], [], []
lon, last = lon_lo, None
while lon <= lon_hi + 1e-9:
    c = centerline_latitude(lon, E)
    start = None
    if c is not None and visible_totality(c, lon):
        centre.append([round(lon, 3), round(c, 4)])
        start = c
    elif last is not None or c is not None:
        start = seed(lon, last if last is not None else c)
    if start is not None:
        s, n = limits(lon, start)
        if s is not None and n is not None:
            south.append([round(lon, 3), round(s, 4)])
            north.append([round(lon, 3), round(n, 4)])
            last = (s + n) / 2
    # Finer steps near the ends, where the band narrows to nothing quickly.
    lon += 0.25 if c is not None and visible_totality(c, lon) else 0.1

# The corridor as one closed ring: north edge east, south edge back west.
ring = north + list(reversed(south)) + [north[0]]

fc = {
    'type': 'FeatureCollection',
    'features': [
        {'type': 'Feature',
         'properties': {'kind': 'umbra', 'event': EVENT},
         'geometry': {'type': 'Polygon', 'coordinates': [ring]}},
        {'type': 'Feature',
         'properties': {'kind': 'centerline', 'event': EVENT},
         'geometry': {'type': 'LineString', 'coordinates': centre}},
    ],
}
dest = OUT / f'{EVENT}-path.geojson'
dest.write_text(json.dumps(fc, separators=(',', ':')), encoding='utf-8')
# Totality along the centre line, one value per vertex, for the chart of
# duration by longitude. Computed at the same rounded points the map draws.
profile = [[lon, round(L.compute(lat, lon, 0.0, E).duration_seconds, 1)]
           for lon, lat in centre]
profile_dest = OUT / f'{EVENT}-centre-profile.json'
profile_dest.write_text(json.dumps(profile, separators=(', ', ': ')), encoding='utf-8')

print(f'centreline points {len(centre)}')
print(f'corridor vertices {len(ring)}')
print(f'wrote             {dest.relative_to(ROOT)} '
      f'({dest.stat().st_size // 1024} KB)')
print(f'wrote             {profile_dest.relative_to(ROOT)}')
