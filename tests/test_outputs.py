"""Checks on what the site publishes, for every eclipse.

The other tests check the calculation; these check that the files the site
serves agree with it and with each other, since the map, the list and the
downloads are written by different scripts.
"""
import json
import re
import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / 'src'))

from eclipse import event  # noqa: E402
from eclipse.path import in_outline, nearest_km  # noqa: E402

DATA = ROOT / 'docs' / 'data'
EVENTS = [e for e in event.available() if (DATA / f'{e}-places.json').exists()]
# Towns are computed at their own elevation and the band at sea level. With
# the Sun low, height moves the edge by a few km: up to about 2 km in 2026,
# when the Sun was about 10 degrees up over the Madrid plateau.
EDGE_TOLERANCE_KM = 2.5


def load(e, kind):
    return json.loads((DATA / f'{e}-{kind}.json').read_text(encoding='utf-8'))


def band(e):
    g = json.loads((DATA / f'{e}-path.geojson').read_text(encoding='utf-8'))
    return next(f for f in g['features']
                if f['properties']['kind'] == 'umbra')['geometry']['coordinates'][0]


@pytest.mark.parametrize('e', EVENTS)
def test_towns_in_totality_are_inside_the_drawn_band(e):
    ring = band(e)
    off = [(p['n'], round(nearest_km(p['x'], p['y'], ring), 1))
           for p in load(e, 'places')['places'] if not in_outline(p['x'], p['y'], ring)]
    far = [o for o in off if o[1] > EDGE_TOLERANCE_KM]
    assert not far, f'expected every town in totality inside the band, these are outside: {far}'


@pytest.mark.parametrize('e', EVENTS)
def test_totality_is_above_the_horizon(e):
    low = [p['n'] for p in load(e, 'places')['places'] if p['a'] < 0]
    assert not low, f'expected the Sun above the horizon for every town in totality: {low}'


@pytest.mark.parametrize('e', EVENTS)
def test_partial_eclipses_never_read_100_percent(e):
    full = [p['n'] for p in load(e, 'outside')['places'] if p['v'] >= 100.0]
    assert not full, f'expected every partial eclipse under 100%: {full}'


@pytest.mark.parametrize('e', EVENTS)
def test_times_are_to_the_second_and_carry_a_date_off_the_eclipse_day(e):
    for p in load(e, 'places')['places']:
        assert re.fullmatch(r'\d\d:\d\d:\d\d', p['t0']), (p['n'], p['t0'])
        assert re.fullmatch(r'\d\d:\d\d:\d\d', p['t1']), (p['n'], p['t1'])
    # 2033 starts east of the date line, on the morning of 31 March.
    if e == '2033-03-30':
        anadyr = next(p for p in load(e, 'places')['places'] if p['n'] == 'Anadyr')
        assert anadyr.get('dl') == '31 March'


@pytest.mark.parametrize('e', EVENTS)
def test_site_downloads_match_the_dataset(e):
    for kind in ('places', 'outside'):
        site = (DATA / f'{e}-{kind}.csv').read_bytes()
        built = (ROOT / 'data' / 'out' / f'{e}-{kind}.csv').read_bytes()
        assert site == built, f'expected docs/data/{e}-{kind}.csv to match data/out'
