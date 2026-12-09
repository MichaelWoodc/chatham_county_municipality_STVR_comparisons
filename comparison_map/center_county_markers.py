"""Place county neighborhood circles at the center of their residential parcels.

Each saved residential parcel assigned to a neighborhood has equal weight. If
its mean falls outside the neighborhood, use the closest assigned residential
point inside it. Preserve existing markers for neighborhoods with no such point.
"""
import json
from pathlib import Path
from shapely.geometry import Polygon, Point

DATA = Path(__file__).parent / 'data'

def load(name):
    text = (DATA / name).read_text(encoding='utf-8')
    return json.loads(text[text.index('=') + 1:].strip().rstrip(';'))

def boundary(geometry):
    # Esri rings can be in any order; even-odd fill reconstructs their interiors.
    polygons = [geometry['coordinates']] if geometry['type'] == 'Polygon' else geometry['coordinates']
    result = None
    for rings in polygons:
        for ring in rings:
            piece = Polygon(ring).buffer(0)
            result = piece if result is None else result.symmetric_difference(piece)
    return result

def main():
    markers = load('area_markers.js')
    parcels = load('unincorporated.js')['parcels']
    assigned = {}
    for parcel in parcels:
        if parcel.get('r') and parcel.get('g') and parcel.get('lat') is not None and parcel.get('lon') is not None:
            assigned.setdefault(parcel['g'], []).append(parcel)
    for feature in load('neighborhoods.js')['features']:
        name = feature['properties']['name']
        homes = assigned.get(name, [])
        if not homes:
            print(f'{name}: no residential parcels; retained existing marker')
            continue
        lat = sum(p['lat'] for p in homes) / len(homes)
        lon = sum(p['lon'] for p in homes) / len(homes)
        area = boundary(feature['geometry'])
        method = 'mean'
        if not area.covers(Point(lon, lat)):
            inside = [p for p in homes if area.covers(Point(p['lon'], p['lat']))]
            if not inside:
                print(f'{name}: no residential points inside boundary; retained existing marker')
                continue
            nearest = min(inside, key=lambda p: (p['lat'] - lat)**2 + ((p['lon'] - lon)*.85)**2)
            lat, lon, method = nearest['lat'], nearest['lon'], 'nearest residential point'
        markers['neighborhoods'][name] = [round(lat, 7), round(lon, 7)]
        print(f'{name}: {len(homes)} residential parcels; {method}; {lat:.7f}, {lon:.7f}')
    (DATA / 'area_markers.js').write_text('window.AREA_MARKERS=' + json.dumps(markers, separators=(',', ':')) + ';', encoding='utf-8')

if __name__ == '__main__':
    main()
