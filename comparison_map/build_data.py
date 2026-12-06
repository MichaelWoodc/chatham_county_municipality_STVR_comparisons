"""Build jurisdiction data from saved SAGIS parcels and license/listing snapshots.

Requires pandas, shapely, pyproj and usaddress-scourgify. Never modifies source data.
"""
import csv
import json
import re
import requests
from collections import Counter, defaultdict
from pathlib import Path

import pandas as pd
from pyproj import Transformer
from scourgify import normalize_address_record
from shapely.geometry import shape, Point
from shapely.ops import transform
from shapely.prepared import prep
from shapely.strtree import STRtree

ROOT = Path(__file__).resolve().parent.parent
OUT = ROOT / 'comparison_map/data'
OUT.mkdir(parents=True, exist_ok=True)
MATCH = Path(r'C:\Users\Admin\airbnb-matches')
ARCHIVE = Path(r'C:\Users\Admin\OneDrive\airbnb\Research_Results\STR_Map_and_Parcel_WFL1\2026-11-09\data')
manifest_path = sorted((ROOT / 'sagis_parcels').glob('*/manifest.json'))[-1]
manifest = json.loads(manifest_path.read_text(encoding='utf-8'))
CODES = {'010':'unincorporated','020':'city_of_savannah','T020':'city_of_savannah','030':'thunderbolt',
         '040':'tybee_island','050':'pooler','060':'garden_city','061':'garden_city',
         '070':'port_wentworth','080':'bloomingdale','090':'vernonburg'}
NAMES = {'unincorporated':'Unincorporated Chatham','city_of_savannah':'Savannah','pooler':'Pooler',
         'tybee_island':'Tybee Island','garden_city':'Garden City','thunderbolt':'Thunderbolt',
         'port_wentworth':'Port Wentworth','bloomingdale':'Bloomingdale','vernonburg':'Vernonburg'}
tofeet = Transformer.from_crs(4326, 2239, always_xy=True).transform
to_ll = Transformer.from_crs(3857, 4326, always_xy=True).transform
def clean(s): return '' if s is None else str(s).strip()
def pin(s): return re.sub(r'[^A-Z0-9]', '', clean(s).upper())
def unit(s): return re.sub(r'[^A-Z0-9]', '', re.sub(r'^(APT|UNIT|STE|SUITE|#)\s*', '', clean(s).upper()))
def street(s):
    try: return clean(normalize_address_record(clean(s)).get('address_line_1'))
    except Exception: return ''
def num(s):
    m = re.match(r'^\s*(\d+)', clean(s))
    return m.group(1) if m else ''
def address_stem(s):
    # Only expand a standard abbreviation and drop a trailing street type;
    # do not erase directionals or infer a match from geographic proximity.
    words=clean(s).upper().split()
    words=['GOVERNOR' if w=='GOV' else w for w in words]
    if words and words[-1] in {'ST','RD','AVE','DR','CIR','CT','LN','PL','WAY','BLVD','TRL','PKWY','HWY'}:words.pop()
    return ' '.join(words)

def saved_js(name):
    text=(OUT/(name+'.js')).read_text(encoding='utf-8')
    return json.loads(text.split('=',1)[1].rstrip(';'))
overlay_geoms=[shape(f['geometry']) for f in saved_js('savannah_overlay')['features']]
overlay_prepared=[prep(x) for x in overlay_geoms]
ward_features=saved_js('savannah_wards')['features']
ward_geoms=[shape(f['geometry']) for f in ward_features]
ward_tree=STRtree(ward_geoms)

# The county's STR parcel layer supplies the police-response-neighborhood label by PIN.
county_by_pin = {}
for file in sorted((ARCHIVE / '1').glob('features*.json')):
    for f in json.loads(file.read_text(encoding='utf-8-sig'))['features']:
        a=f['attributes']; k=pin(a.get('PIN'))
        if k: county_by_pin[k] = {'group':a.get('NEIGHBOR') or '', 'homestead':a.get('HomesteadExempt') or '',
                                  'status':a.get('License_Status') or '', 'license':a.get('Final_License') or ''}

# These public-assessor snapshots are keyed by PIN. Names are a dated research
# record and are not proof of current ownership.
owner_index={}
owner_source = MATCH/'licenses/candidate_data/parcel_search_index.json'
for entry in json.loads(owner_source.read_text(encoding='utf-8')):
    k=pin(entry[2])
    if k and k not in owner_index: owner_index[k]={'owner':entry[7], 'owner2':entry[8], 'assessor_owner':entry[9]}
assessor_index={}
for path in (MATCH/'licenses/candidate_data').glob('properties-*.json'):
    for k,info in json.loads(path.read_text(encoding='utf-8')).items():
        if info.get('assessor'):assessor_index[pin(k)]=info['assessor']

sources = {
 'city_of_savannah': ('city_of_savannah/normalized_addresses/savannah_2026-12-06_normalized.csv', '2026-12-06'),
 'pooler': ('pooler/normalized_addresses/pooler_2026-11-18_normalized.csv', '2026-11-18'),
 'tybee_island': ('tybee_island/normalized_addresses/tybee_2026-09-08_normalized.csv', '2026-09-08'),
 'garden_city': ('garden_city/normalized_addresses/garden_city_2026_normalized.csv', '2026'),
 'thunderbolt': ('thunderbolt/normalized_addresses/thunderbolt_2026-09-08_normalized.csv', '2026-09-08'),
 'unincorporated': ('unincorporated/normalized_addresses/county_map_downloaded_2026-12-06_normalized.csv', '2026-09-24 data'),
}
licenses = {}; target_numbers = defaultdict(set)
for name,(path,date) in sources.items():
    df=pd.read_csv(ROOT / path, dtype=str, keep_default_na=False)
    if name=='unincorporated': df=df[df.License_Status.str.contains('Licensed STR',case=True,regex=False)]
    if name=='pooler': df=df[df.Status.str.upper()=='ACTIVE']
    rows=[]
    for _,r in df.iterrows():
        rec={'address':r.get('original_address_for_normalization',''), 'street':r.get('normalized_address_line_1',''),
             'unit':r.get('original_unit_for_normalization',''), 'pin':pin(r.get('APN','') if name=='city_of_savannah' else r.get('PIN','')),
             'permit':r.get('Permit Number','') or r.get('Permit no.','') or r.get('STR #','') or r.get('LicenseNumber','') or r.get('Final_License',''),
             'agent':r.get('Rental Agent Name','').strip(), 'source_row':r.get('source_row',''), 'status':r.get('License_Status','') or r.get('Status',''),
             'occupancy':('nonowner' if 'Non-Owner-Occupied' in r.get('Owner Occupied vs Non-Owner Occupied','') else
                          'owner' if 'Owner-Occupied' in r.get('Owner Occupied vs Non-Owner Occupied','') else 'unknown')}
        rows.append(rec)
        if num(rec['street']): target_numbers[name].add(num(rec['street']))
    licenses[name]={'rows':rows,'date':date}

# Also index saved potential-unlicensed addresses for exact parcel association.
early_map=json.loads((MATCH/'licenses/map_sources.json').read_text(encoding='utf-8'))
for item in early_map.get('county_likely_unlicensed',[]):
    target_numbers['unincorporated'].add(num(item.get('street') or item.get('address')))
with (MATCH/'licenses/unlicensed.csv').open(encoding='utf-8-sig',newline='') as f:
    name_map={'UNINCORPORATED':'unincorporated','SAVANNAH':'city_of_savannah','POOLER':'pooler','THUNDERBOLT':'thunderbolt','TYBEE ISLAND':'tybee_island','GARDEN CITY':'garden_city'}
    for item in csv.DictReader(f):
        name=name_map.get(clean(item.get('jurisdiction')).upper())
        if name:target_numbers[name].add(num(item.get('address')))

parcels=defaultdict(list); by_pin=defaultdict(list); by_street=defaultdict(list); by_stem=defaultdict(list)
for item in manifest['parts']:
    data=json.loads((manifest_path.parent / item['file']).read_text(encoding='utf-8'))
    for f in data['features']:
        a=f['properties']; name=CODES.get(a.get('Municipality'))
        if not name or not f.get('geometry'): continue
        try:
            geom=shape(f['geometry'])
            if geom.is_empty: continue
            loc=geom.representative_point(); ft=transform(tofeet,geom)
            rep=transform(tofeet,loc); p=pin(a.get('PIN')); address=clean(a.get('PropAddress_Full'))
            residential=clean(a.get('Property_Use')).startswith('R')
            meta=county_by_pin.get(p,{}) if name=='unincorporated' else {}
            eligible=True
            if name=='city_of_savannah':
                eligible=any(g.covers(loc) for g in overlay_prepared)
                if eligible:
                    matches=[int(i) for i in ward_tree.query(loc) if ward_geoms[int(i)].covers(loc)]
                    meta={'group':(ward_features[matches[0]]['properties'].get('Name_Full') or '') if len(matches)==1 else ''}
            # Round to tenths of a foot; preserve multipart exterior rings for border-distance scenarios.
            rings=[]; geo=[]
            for poly in ([geom] if geom.geom_type=='Polygon' else list(geom.geoms) if geom.geom_type=='MultiPolygon' else []):
                # Preserve holes and multipart structure: dropping interior rings can
                # paint wetlands or separately described areas as part of a parcel.
                geo.append([[[round((y-loc.y)*1e7),round((x-loc.x)*1e7)] for x,y in ring.coords]
                            for ring in [poly.exterior,*poly.interiors]])
            for poly in ([ft] if ft.geom_type=='Polygon' else list(ft.geoms) if ft.geom_type=='MultiPolygon' else []):
                if name in ('pooler','unincorporated'):
                    rings.append([[round(x-rep.x,1),round(y-rep.y,1)] for x,y in poly.exterior.coords])
            obj={'p':p,'a':address,'u':clean(a.get('PropAddress_UnitNum')), 'lat':round(loc.y,7),'lon':round(loc.x,7),
                 'x':round(rep.x,1),'y':round(rep.y,1),'r':int(residential),'g':meta.get('group',''),
                 'h':meta.get('homestead',''),'eligible':eligible,'county_status':meta.get('status',''),'use':clean(a.get('Property_Use')),'acres':a.get('Acres'),
                 'year_built':a.get('YearBuilt'),'owner':owner_index.get(p,{}),'assessor':assessor_index.get(p,{}),
                 'rings':rings,'geo':geo,'lic':[]}
            parcels[name].append(obj);by_pin[(name,p)].append(obj)
            if num(address) in target_numbers[name]:
                s=street(address)
                if s:
                    by_street[(name,s)].append(obj)
                    by_stem[(name,address_stem(s))].append(obj)
        except Exception as exc:
            print('Bad parcel:',name,a.get('OBJECTID'),str(exc))
    print('Read parcel part',item['file'],flush=True)

audit=[]
for name,src in licenses.items():
    for row in src['rows']:
        found=by_pin.get((name,row['pin']),[]) if row['pin'] else []
        method='PIN' if found else ''
        if len(found)!=1:
            candidates=by_street.get((name,row['street']),[]) if row['street'] else []
            method='address' if candidates else ''
            if not candidates and row['street']:
                candidates=by_stem.get((name,address_stem(row['street'])),[])
                if candidates:method='unique normalized street-type variant'
            if unit(row['unit']):
                same=[p for p in candidates if unit(p['u'])==unit(row['unit'])]
                if same: candidates=same
            found=candidates
        if len(found)==1:
            occ=row['occupancy']
            if name=='unincorporated' and found[0]['h'].lower()=='yes':occ='owner_proxy'
            elif name=='unincorporated' and found[0]['h'].lower()=='no':occ='nonowner_proxy'
            found[0]['lic'].append({'permit':row['permit'],'unit':row['unit'],'address':row['address'],'row':row['source_row'],'agent':row.get('agent',''),'occupancy':occ})
            status='mapped'
        else: status='ambiguous' if len(found)>1 else 'unmatched'
        audit.append({'jurisdiction':name,'source_row':row['source_row'],'address':row['address'],'unit':row['unit'],
                      'permit':row['permit'],'result':status,'method':method,'candidate_count':len(found)})

# Published neighborhood polygons and police response areas, transformed from Web Mercator.
neighborhoods=[]
for file in sorted((ARCHIVE/'3').glob('features*.json')):
    for f in json.loads(file.read_text(encoding='utf-8-sig'))['features']:
        rings=f.get('geometry',{}).get('rings',[])
        if not rings: continue
        # Retain the service's actual polygon rings, simplified only for display.
        try:
            geom=transform(to_ll,shape({'type':'Polygon','coordinates':rings})).simplify(.00004,preserve_topology=True)
            from shapely.geometry import mapping
            neighborhoods.append({'type':'Feature','properties':{'name':f['attributes'].get('NEIGHBOR') or ''},'geometry':mapping(geom)})
        except Exception: pass

# Municipality assignment of saved privacy-shifted listing centers is approximate.
boundary=json.loads((MATCH/'licenses/municipalities.geojson').read_text(encoding='utf-8'))
boundary_names={'SAVANNAH':'city_of_savannah','TYBEE ISLAND':'tybee_island','POOLER':'pooler','GARDEN CITY':'garden_city',
                'THUNDERBOLT':'thunderbolt','PORT WENTWORTH':'port_wentworth','BLOOMINGDALE':'bloomingdale',
                'VERNONBURG':'vernonburg','UNINCORPORATED':'unincorporated'}
boundaries=[(boundary_names.get(f['properties'].get('NAME')),prep(shape(f['geometry']))) for f in boundary['features']]
mapdata=json.loads((MATCH/'licenses/map_sources.json').read_text(encoding='utf-8'))
suspect={clean(x.get('airbnb')):x for x in mapdata['county_likely_unlicensed'] if x.get('airbnb')}
with (MATCH/'licenses/unlicensed.csv').open(encoding='utf-8-sig',newline='') as f:
    for r in csv.DictReader(f):
        if r.get('airbnb'):suspect[clean(r['airbnb'])]=r
listings=defaultdict(list); used=set()
for listing_id,item in mapdata['airbnb_scrapes']['listings'].items():
    center=item.get('center') or []
    if len(center)!=2: continue
    lat,lon=center
    if not isinstance(lat,(int,float)) or not isinstance(lon,(int,float)):continue
    point=Point(lon,lat); names=[name for name,g in boundaries if name and g.covers(point)]
    # A point near a boundary or privacy radius can be on either side; assignment is only a center-based proxy.
    if not names:continue
    name=next((n for n in names if n!='unincorporated'),names[0]); s=suspect.get(str(listing_id))
    if s and boundary_names.get(clean(s.get('jurisdiction')).upper()):
        name=boundary_names[clean(s.get('jurisdiction')).upper()]
    entry={'id':str(listing_id),'lat':lat,'lon':lon,'center':[lat,lon],'title':item.get('title') or '',
           'observed_at':(item.get('search_observation') or {}).get('observed_at') or '',
           'radius_m':item.get('radius_meters'),'potential':bool(s),'basis':'Saved Airbnb map center; may be privacy-shifted'}
    if s and s.get('latitude') and s.get('longitude'):
        try: entry.update(lat=float(s['latitude']),lon=float(s['longitude']),basis=s.get('coordinate_basis') or 'Saved research source address coordinate')
        except (TypeError,ValueError):pass
    listings[name].append(entry);used.add(str(listing_id))
for id,s in suspect.items():
    if id in used:continue
    try:lat=float(s['latitude']);lon=float(s['longitude'])
    except (KeyError,TypeError,ValueError):continue
    name=boundary_names.get(clean(s.get('jurisdiction')).upper())
    if name:listings[name].append({'id':id,'lat':lat,'lon':lon,'potential':True,'title':s.get('address') or '',
                                    'basis':s.get('coordinate_basis') or 'Previously identified potential unlicensed location','radius_m':None,'observed_at':''})

# Associate a warning polygon only where a saved source gives a parcel PIN or an
# address that uniquely matches. Never assign a privacy-radius center to a parcel.
for name, ps in parcels.items():
    for p in ps:
        p['flag'] = bool(name=='unincorporated' and 'Potentially Unlicensed STR' in p.get('county_status',''))
for id,s in suspect.items():
    name=boundary_names.get(clean(s.get('jurisdiction')).upper())
    if not name:continue
    address=street(s.get('address') or s.get('street') or '')
    # The address index is normally limited to license street numbers, so fall
    # back to an exact normalization only for the small set of saved warning addresses.
    candidates=by_street.get((name,address),[])
    if len(candidates)==1:candidates[0]['flag']=True

# The county map flags possible unlicensed properties. These are not necessarily
# known Airbnb listings and therefore are displayed separately from listing counts.
county_flags=[]
for item in mapdata['county_arcgis']:
    if any('Potentially Unlicensed STR' in (r.get('status') or '') for r in item.get('records',[])):
        if item.get('latitude') and item.get('longitude'):
            county_flags.append({'lat':item['latitude'],'lon':item['longitude'],'title':item.get('street') or '',
                                 'basis':'County ArcGIS possible-unlicensed property; may overlap another marker',
                                 'source':'https://services5.arcgis.com/CEpuXecVrKGiDoOH/ArcGIS/rest/services/STR_Map_and_Parcel_WFL1/FeatureServer/0'})

# Municipality shapes and the Savannah official STVR overlay and historic wards.
(OUT/'municipalities.js').write_text('window.MUNICIPALITIES='+json.dumps(boundary,separators=(',',':'))+';',encoding='utf-8')
overlay_service='https://pub.sagis.org/arcgis/rest/services/Savannah/STVR_NewData/MapServer'
for layer,name in [(1,'savannah_overlay'),(6,'savannah_wards'),(7,'savannah_historic_districts')]:
    response=requests.get(overlay_service+f'/{layer}/query',params={'where':'1=1','outFields':'*','outSR':4326,'f':'geojson'},timeout=60)
    response.raise_for_status();data=response.json()
    if data.get('error') or data.get('exceededTransferLimit'):raise RuntimeError(f'Incomplete overlay {name}: {data}')
    (OUT/(name+'.js')).write_text('window.'+name.upper()+'='+json.dumps(data,separators=(',',':'))+';',encoding='utf-8')

summary={}
for name in NAMES:
    ps=parcels[name]; ls=licenses.get(name,{'rows':[],'date':'not supplied'}); aa=[a for a in audit if a['jurisdiction']==name]
    summary[name]={'name':NAMES[name],'license_source_rows':len(ls['rows']),'license_date':ls['date'],
                   'nonowner_source_rows':sum(x.get('occupancy')=='nonowner' for x in ls['rows']),
                   'owner_source_rows':sum(x.get('occupancy')=='owner' for x in ls['rows']),
                   'occupancy_unknown_source_rows':sum(x.get('occupancy')=='unknown' for x in ls['rows']),
                   'mapped_nonowner_license_rows':sum(x.get('occupancy')=='nonowner' for p in ps for x in p['lic']),
                   'mapped_nonowner_residential_parcels':sum(p['r'] and any(x.get('occupancy')=='nonowner' for x in p['lic']) for p in ps),
                   'mapped_license_rows':sum(a['result']=='mapped' for a in aa),'unmapped_license_rows':sum(a['result']!='mapped' for a in aa),
                   'residential_parcels':sum(x['r'] for x in ps),'all_parcels':len(ps),
                   'mapped_licensed_parcels':sum(bool(x['lic']) for x in ps),
                   'mapped_residential_licensed_parcels':sum(bool(x['lic']) and bool(x['r']) for x in ps),
                   'listing_centers':len(listings[name]),
                   'potential_unlicensed':sum(x['potential'] for x in listings[name])}
    data={'summary':summary[name], 'parcels':ps,'listings':listings[name], 'county_flags':county_flags if name=='unincorporated' else []}
    (OUT/(name+'.js')).write_text('window.JURISDICTION_DATA='+json.dumps(data,ensure_ascii=False,separators=(',',':'))+';',encoding='utf-8')
    print(name,summary[name],flush=True)
(OUT/'neighborhoods.js').write_text('window.COUNTY_NEIGHBORHOODS='+json.dumps({'type':'FeatureCollection','features':neighborhoods},separators=(',',':'))+';',encoding='utf-8')
(OUT/'summary.json').write_text(json.dumps(summary,indent=2),encoding='utf-8')
with (OUT/'license_mapping_audit.csv').open('w',newline='',encoding='utf-8-sig') as f:
    writer=csv.DictWriter(f,fieldnames=['jurisdiction','source_row','address','unit','permit','result','method','candidate_count']);writer.writeheader();writer.writerows(audit)
