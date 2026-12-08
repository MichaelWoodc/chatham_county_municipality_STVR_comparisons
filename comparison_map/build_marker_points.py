"""Precompute county neighborhood marker points so the browser does no geometry work.

Each marker is placed on land inside its neighborhood, away from water, marsh, wetlands,
non-residential parcels and licensed or review parcels. Output: data/county_markers.js
"""
import json
from pathlib import Path

import numpy as np
from scipy.spatial import cKDTree
from shapely import contains_xy
from shapely.geometry import shape
from shapely.ops import unary_union

HERE = Path(__file__).parent
DATA = HERE / 'data'


def load(name, prefix):
    text = (DATA / name).read_text(encoding='utf-8')
    return json.loads(text[text.index('=') + 1:].rstrip().rstrip(';'))


def main():
    hoods = load('neighborhoods.js', 'window.COUNTY_NEIGHBORHOODS')
    water = load('water.js', 'window.WATER')
    parcels = load('unincorporated.js', 'window.JURISDICTION_DATA')['parcels']
    wet = unary_union([shape({'type': 'MultiPolygon', 'coordinates': water[k]}).buffer(0)
                       for k in ('water', 'marsh', 'wetland') if water[k]])
    markers = {}
    for feature in hoods['features']:
        name = feature['properties']['name']
        area = shape(feature['geometry']).buffer(0)
        if name == 'Battery Point':
            center = area.centroid
            if not area.covers(center):
                center = area.representative_point()
            markers[name] = [round(center.y, 6), round(center.x, 6)]
            continue
        land = area.difference(wet)
        if land.is_empty:
            land = area
        mine = [p for p in parcels if p.get('g') == name]
        avoid = np.array([[p['lon'], p['lat']] for p in mine
                          if p['lic'] or p.get('flag') or not p.get('r')] or [[999, 999]])
        residential = np.array([[p['lon'], p['lat']] for p in mine if p.get('r') and not p['lic'] and not p.get('flag')] or [[999, 999]])
        minx, miny, maxx, maxy = land.bounds
        xs, ys = np.meshgrid(np.linspace(minx, maxx, 90), np.linspace(miny, maxy, 90))
        pts = np.column_stack([xs.ravel(), ys.ravel()])
        pts = pts[contains_xy(land, pts[:, 0], pts[:, 1])]
        if not len(pts):
            c = land.representative_point()
            markers[name] = [round(c.y, 6), round(c.x, 6)]
            continue
        span = max(maxx - minx, maxy - miny) or 1
        clear = cKDTree(avoid).query(pts)[0]
        near_home = cKDTree(residential).query(pts)[0]
        edge = np.array([land.boundary.distance(__import__('shapely').geometry.Point(x, y)) for x, y in pts])
        cx, cy = land.centroid.x, land.centroid.y
        score = np.minimum(clear, span * .3) * 3 + np.minimum(edge, span * .1) * 2 \
            - np.minimum(near_home, span * .3) * .5 - np.hypot(pts[:, 0] - cx, pts[:, 1] - cy) * .2
        x, y = pts[int(score.argmax())]
        markers[name] = [round(float(y), 6), round(float(x), 6)]
    (DATA / 'county_markers.js').write_text('window.COUNTY_MARKERS=' + json.dumps(markers, separators=(',', ':')) + ';', encoding='utf-8')
    print(len(markers), 'markers')


if __name__ == '__main__':
    main()
