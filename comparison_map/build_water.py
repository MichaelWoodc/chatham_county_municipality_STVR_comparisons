"""Download SAGIS open-data water, marsh and wetland polygons and write data/water.js.

Source: https://pub.sagis.org/arcgis/rest/services/OpenData (Hydrology layers 6, 7, 8; Environment layer 2, NWI).
Geometry is simplified and clipped to the county before saving so the browser only draws it.
"""
import json
import time
import urllib.parse
import urllib.request
from pathlib import Path

from shapely.geometry import shape, mapping, box
from shapely.ops import unary_union

BASE = 'https://pub.sagis.org/arcgis/rest/services/OpenData'
LAYERS = {
    'water': [('Hydrology', 8), ('Hydrology', 7)],
    'marsh': [('Hydrology', 6)],
    'wetland': [('Environment', 2)],
}
SIMPLIFY = 0.00004
HERE = Path(__file__).parent
CACHE = HERE / 'data' / '_water_raw'


def fetch(service, layer):
    url_base = f'{BASE}/{service}/MapServer/{layer}/query'
    cache = CACHE / f'{service}_{layer}.json'
    if cache.exists():
        return json.loads(cache.read_text(encoding='utf-8'))
    features, offset = [], 0
    while True:
        params = urllib.parse.urlencode({
            'where': '1=1', 'outFields': 'OBJECTID', 'outSR': 4326, 'f': 'geojson',
            'resultOffset': offset, 'resultRecordCount': 1000,
            'maxAllowableOffset': SIMPLIFY,
        })
        for attempt in range(4):
            try:
                with urllib.request.urlopen(f'{url_base}?{params}', timeout=180) as r:
                    page = json.loads(r.read().decode('utf-8'))
                break
            except Exception:
                time.sleep(3 * (attempt + 1))
        else:
            raise RuntimeError(f'failed {service}/{layer} at {offset}')
        batch = page.get('features', [])
        features += batch
        if len(batch) < 1:
            break
        offset += len(batch)
        print(f'{service}/{layer}: {len(features)}')
    CACHE.mkdir(parents=True, exist_ok=True)
    cache.write_text(json.dumps(features), encoding='utf-8')
    return features


def rounded(geom):
    def r(c):
        return [round(c[0], 5), round(c[1], 5)]

    def ring(rg):
        return [r(c) for c in rg]

    if geom.geom_type == 'Polygon':
        return [[ring(geom.exterior.coords)] + [ring(i.coords) for i in geom.interiors]]
    return [[ring(p.exterior.coords)] + [ring(i.coords) for i in p.interiors] for p in geom.geoms]


def main():
    munis = json.loads((HERE / 'data' / 'municipalities.js').read_text(encoding='utf-8').split('=', 1)[1].rstrip().rstrip(';'))
    county = unary_union([shape(f['geometry']).buffer(0) for f in munis['features']]).buffer(0.002)
    out = {}
    for kind, sources in LAYERS.items():
        geoms = []
        for service, layer in sources:
            for f in fetch(service, layer):
                if not f.get('geometry'):
                    continue
                g = shape(f['geometry']).buffer(0)
                if g.is_empty or not g.intersects(county):
                    continue
                geoms.append(g.intersection(county))
        merged = unary_union(geoms).simplify(SIMPLIFY, preserve_topology=True)
        out[kind] = merged
        print(kind, merged.geom_type, len(geoms))
    # wetlands that overlap water are drawn once, as water
    water = unary_union([out['water']])
    out['marsh'] = out['marsh'].difference(water)
    out['wetland'] = out['wetland'].difference(unary_union([water, out['marsh']]))
    for k, floor, tol in (('water', 3e-9, 0.00004), ('marsh', 3e-8, 0.00008), ('wetland', 6e-8, 0.00012)):
        parts = [p.simplify(tol, preserve_topology=True) for p in getattr(out[k], 'geoms', [out[k]]) if p.area >= floor]
        out[k] = unary_union(parts).buffer(0) if parts else out[k]
    payload = {k: (rounded(v) if not v.is_empty else []) for k, v in out.items()}
    (HERE / 'data' / 'water.js').write_text('window.WATER=' + json.dumps(payload, separators=(',', ':')) + ';', encoding='utf-8')
    print({k: len(v) for k, v in payload.items()})


if __name__ == '__main__':
    main()

