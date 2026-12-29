"""The outlines of the admin panel's language map (/admin/map/):
flaskblog/static/language-map.json, from Natural Earth (public domain).

The places are those of flaskblog/admin/language_regions.json; run this again
when a place is added there or its "parts" change:

    curl -O https://naturalearth.s3.amazonaws.com/10m_cultural/ne_10m_admin_1_states_provinces.zip
    unzip ne_10m_admin_1_states_provinces.zip -d ne
    pip install pyshp && npm install mapshaper
    python scripts/make_language_map.py ne/ne_10m_admin_1_states_provinces.shp node_modules/.bin/mapshaper

A place is made of its "parts": provinces (ISO 3166-2) or whole countries
(ISO 3166-1), its own code when it has none; a province goes to the place that
names it, else to its country's. Crimea is Ukraine, whatever Natural Earth
says: it draws the borders as controlled, not as recognised. mapshaper
simplifies the borders once for both neighbours, so that no gaps open.

The file: {"size": [w, h], "views": {name: [x, y, w, h]}, "land": a path (the
countries where none of our languages is on the map), "places": {id: {"d":
path, "at": [x, y] for a place too small to see, drawn as a dot}}}.
"""

import json
import math
import os
import subprocess
import sys
import tempfile

import shapefile

ROOT = os.path.join(os.path.dirname(os.path.abspath(__file__)), '..', 'flaskblog')
REGIONS = os.path.join(ROOT, 'admin', 'language_regions.json')
TARGET = os.path.join(ROOT, 'static', 'language-map.json')

WIDTH = 50000  # whole numbers: about 0.8 km each
LAND = 'land'
# Areas Natural Earth keeps apart, by its code: the country they belong to.
COUNTRY = {'CYN': 'CY', 'ESB': 'CY', 'WSB': 'CY', 'SOL': 'SO', 'KAB': 'KZ', 'USG': 'CU'}
SKIPPED = ('ATA', 'ATF', 'HMD', 'SGS', 'CLP', 'PGA', 'CSI', 'IOA')
DOT_BELOW = 160  # a place narrower and lower than this gets a dot


def project(lon, lat):
    """The Natural Earth projection (Šavrič et al. 2011), y downwards."""
    phi = math.radians(lat)
    p2 = phi * phi
    p4 = p2 * p2
    x = math.radians(lon) * (0.8707 - 0.131979 * p2 + p4 * (-0.013791 + p4 * (0.003971 * p2 - 0.001529 * p4)))
    y = phi * (1.007226 + p2 * (0.015085 + p4 * (-0.044475 + 0.028874 * p2 - 0.005916 * p4)))
    scale = WIDTH / (2 * math.pi * 0.8707)
    return x * scale + WIDTH / 2, TOP - y * scale


TOP = 0
TOP = -project(0, 84)[1]


def country_of(record):
    if record['iso_3166_2'] in ('UA-43', 'UA-40'):
        return 'UA'
    return COUNTRY.get(record['adm0_a3']) or (record['iso_a2'] if record['iso_a2'] != '-1' else record['adm0_a3'])


def path(geometry):
    """An SVG path of whole numbers, relative after each start, and its box."""
    out, xs, ys = [], [], []
    polygons = geometry['coordinates'] if geometry['type'] == 'MultiPolygon' else [geometry['coordinates']]
    for ring in (ring for polygon in polygons for ring in polygon):
        points = []
        for lon, lat in ring[:-1]:
            point = tuple(int(round(value)) for value in project(lon, lat))
            if not points or point != points[-1]:
                points.append(point)
        if len(points) < 3:
            continue
        steps = ['{} {}'.format(b[0] - a[0], b[1] - a[1]) for a, b in zip(points, points[1:])]
        out.append('M{} {}l{}z'.format(points[0][0], points[0][1], ' '.join(steps).replace(' -', '-')))
        xs += [x for x, _y in points]
        ys += [y for _x, y in points]
    return ''.join(out), (min(xs), min(ys), max(xs), max(ys)) if xs else None


def main(source, mapshaper):
    with open(REGIONS, encoding='utf-8') as handle:
        regions = json.load(handle)
    owner = {}
    for name, place in regions['places'].items():
        for part in () if 'point' in place else place.get('parts', [name]):
            if part in owner:
                sys.exit('{} is in two places: {} and {}'.format(part, owner[part], name))
            owner[part] = name

    features, seen = [], set()
    reader = shapefile.Reader(source, encoding='utf-8')
    for item in reader.iterShapeRecords():
        record = item.record
        if record['adm0_a3'] in SKIPPED:
            continue
        country = country_of(record)
        part = record['iso_3166_2'] if record['iso_3166_2'] in owner else country
        place = owner.get(part)
        seen.add(part)
        # Languages' own places are drawn finer than the rest of the land.
        features.append({'type': 'Feature', 'geometry': item.shape.__geo_interface__,
                         'properties': {'id': place or LAND + country, 'europe': int(
                             -12 < record['longitude'] < 42 and 34 < record['latitude'] < 61)}})
    missing = set(owner) - seen
    if missing:
        sys.exit('Not on the map: {}'.format(', '.join(sorted(missing))))

    with tempfile.TemporaryDirectory() as folder:
        raw, simple = os.path.join(folder, 'raw.json'), os.path.join(folder, 'simple.json')
        with open(raw, 'w', encoding='utf-8') as handle:
            json.dump({'type': 'FeatureCollection', 'features': features}, handle)
        subprocess.check_call([
            mapshaper, raw, 'snap', '-dissolve', 'id', 'calc=europe=max(europe)',
            '-simplify', 'variable', 'keep-shapes', 'interval=europe ? 2500 : 14000',
            '-filter-islands', 'min-area=60km2', 'keep-shapes',
            '-o', simple, 'format=geojson', 'precision=0.001'])
        with open(simple, encoding='utf-8') as handle:
            shapes = json.load(handle)['features']

    land, places = [], {}
    for shape in shapes:
        name = shape['properties']['id']
        if not shape['geometry']:
            sys.exit('{} has no outline left'.format(name))
        drawn, box = path(shape['geometry'])
        if name.startswith(LAND):
            land.append(drawn)
            continue
        places[name] = {'d': drawn}
        if box is None:
            sys.exit('{} is too small to draw: give it a "point"'.format(name))
        if max(box[2] - box[0], box[3] - box[1]) < DOT_BELOW:
            places[name]['at'] = [(box[0] + box[2]) // 2, (box[1] + box[3]) // 2]
    for name, place in regions['places'].items():
        if 'point' in place:
            places[name] = {'at': [int(round(value)) for value in project(*place['point'])]}

    views = {}
    for name, (west, south, east, north) in regions['views'].items():
        middle = (west + east) / 2.0
        corners = [project(lon, lat) for lon in (west, middle, east) for lat in (south, 0 if south < 0 < north else south, north)]
        xs, ys = zip(*corners)
        views[name] = [int(min(xs)), int(min(ys)), int(max(xs) - min(xs)), int(max(ys) - min(ys))]
    result = {'size': [WIDTH, int(project(0, -60)[1])], 'views': views, 'land': ''.join(land),
              'places': {name: places[name] for name in regions['places']}}
    with open(TARGET, 'w', encoding='utf-8') as handle:
        json.dump(result, handle, separators=(',', ':'))
        handle.write('\n')
    print('{}: {:.0f} KB, {} places'.format(os.path.basename(TARGET), os.path.getsize(TARGET) / 1024.0, len(places)))


if __name__ == '__main__':
    if len(sys.argv) != 3:
        sys.exit(__doc__)
    main(*sys.argv[1:])
