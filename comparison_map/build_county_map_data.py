"""Rebuild county map points from the user's saved November 2026 ArcGIS archive."""
import json
from pathlib import Path
from collections import Counter
from shapely.geometry import Polygon
from pyproj import Transformer

archive = Path(r'C:\Users\Admin\OneDrive\airbnb\Research_Results\STR_Map_and_Parcel_WFL1\2026-11-09\data\1')
if not archive.exists():
    raise FileNotFoundError(f'County archive not found: {archive}; set archive to your copy of layer 1.')
transformer = Transformer.from_crs(3857, 4326, always_xy=True)
records, counts = [], Counter()
for source in sorted(archive.glob('features*.json')):
    for feature in json.loads(source.read_text(encoding='utf-8-sig'))['features']:
        a = feature['attributes']
        if not (a.get('Property_Use') or '').startswith('R'):
            continue
        try:
            shape = Polygon(feature['geometry']['rings'][0])
            x, y = shape.representative_point().coords[0]
            lon, lat = transformer.transform(x, y)
            current = 'Licensed STR' in (a.get('License_Status') or '')
            records.append([round(lat, 6), round(lon, 6), a.get('NEIGHBOR') or '(No neighborhood)',
                            int(current), a.get('PIN') or '', a.get('PropAddress_Full') or '',
                            a.get('HomesteadExempt') or ''])
            counts['current'] += int(current)
        except (KeyError, ValueError, TypeError):
            counts['invalid_geometry'] += 1
output = Path(__file__).with_name('parcels.js')
output.write_text('window.COUNTY_PARCELS=' + json.dumps(records, separators=(',', ':')) + ';', encoding='utf-8')
print(f'{len(records):,} records, {counts["current"]:,} mapped licensed, {counts["invalid_geometry"]:,} invalid')
