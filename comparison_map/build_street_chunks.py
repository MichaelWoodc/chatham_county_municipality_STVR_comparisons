"""Download the public SAGIS road centerlines and build small geographic chunks."""
import json, math, time
from pathlib import Path
from collections import defaultdict
import requests

ROOT = Path(__file__).resolve().parent
OUT = ROOT / 'data' / 'streets'
OUT.mkdir(parents=True, exist_ok=True)
URL = 'https://pub.sagis.org/arcgis/rest/services/OpenData/Transportation/MapServer/1/query'
session = requests.Session()
params = {'where':'1=1','outFields':'OBJECTID,FULLNAME,STR_NAME,PRE_DIR,STR_SUFFIX,POST_DIR','returnGeometry':'true','outSR':'4326','f':'geojson','resultRecordCount':2000,'orderByFields':'OBJECTID'}
chunks = defaultdict(list)
seen = set()
for offset in range(0, 100000, 2000):
    for attempt in range(4):
        try:
            response = session.get(URL, params={**params,'resultOffset':offset}, timeout=90)
            response.raise_for_status(); payload = response.json()
            if 'error' in payload: raise RuntimeError(payload['error'])
            break
        except (requests.RequestException, ValueError, RuntimeError):
            if attempt == 3: raise
            time.sleep(2 ** attempt)
    features = payload.get('features', [])
    for f in features:
        if not f.get('geometry') or f['id'] in seen: continue
        seen.add(f['id'])
        prop=f['properties']; name=(prop.get('FULLNAME') or ' '.join((prop.get(x) or '').strip() for x in ['PRE_DIR','STR_NAME','STR_SUFFIX','POST_DIR'])).strip()
        if not name: continue
        geom=f['geometry']; lines=[geom['coordinates']] if geom['type']=='LineString' else geom['coordinates']
        coords=[xy for line in lines for xy in line]
        if not coords: continue
        item={'id':f['id'],'name':name,'geometry':geom}
        xs=[v[0] for v in coords];ys=[v[1] for v in coords]
        for x in range(math.floor(min(xs)*100), math.floor(max(xs)*100)+1):
            for y in range(math.floor(min(ys)*100), math.floor(max(ys)*100)+1): chunks[f'{x}_{y}'].append(item)
    print(offset, len(features), len(seen), flush=True)
    if len(features)<2000: break
for key, items in chunks.items(): (OUT / (key+'.json')).write_text(json.dumps(items,separators=(',',':')),encoding='utf-8')
(OUT / 'manifest.json').write_text(json.dumps({'source':URL,'grid_degrees':.01,'features':len(seen),'chunks':sorted(chunks)},separators=(',',':')),encoding='utf-8')
print('Saved',len(chunks),'chunks',flush=True)
