import nbformat as n

nb = n.v4.new_notebook(cells=[
    n.v4.new_markdown_cell('''# Download and split SAGIS parcels

Download the SAGIS annual parcel digest into dated, independently valid GeoJSON files. Parts are limited to 20 MB, below GitHub's file limit. A manifest records counts and checksums. Property-use and location fields are included; owner and mailing fields are excluded. A parcel is not necessarily one dwelling unit. Requires `requests` and an internet connection. Run from the project root.'''),
    n.v4.new_code_cell('''from pathlib import Path
from datetime import datetime
import json, hashlib, time, requests

SERVICE = "https://pub.sagis.org/arcgis/rest/services/Savannah/SAVEnergov_Data/MapServer/8"
OUTPUT_ROOT = Path.cwd() / "sagis_parcels"
MAX_BYTES = 20_000_000
BATCH_SIZE = 500
FIELDS = "OBJECTID,PIN,PropAddress_Full,PropAddress_UnitNum,PropAddress_City,PropAddress_State,PropAddress_Zip,Municipality,Property_Use,Acres,YearBuilt,Land_Use_1,Date_Updated"
session = requests.Session()
def get_json(path, params):
    for attempt in range(5):
        try:
            response = session.get(SERVICE + path, params=params, timeout=120)
            response.raise_for_status()
            data = response.json()
            if "error" in data: raise RuntimeError(data["error"])
            return data
        except (requests.RequestException, ValueError, RuntimeError):
            if attempt == 4: raise
            time.sleep(2 ** attempt)
'''),
    n.v4.new_code_cell('''metadata = get_json("", {"f":"json"})
ids = get_json("/query", {"where":"1=1", "returnIdsOnly":"true", "f":"json"}).get("objectIds")
if ids is None or len(ids) != len(set(ids)):
    raise RuntimeError("The service did not return unique object IDs")
ids = sorted(ids)
folder = OUTPUT_ROOT / datetime.now().astimezone().strftime("%Y-%m-%d_%H-%M-%S_%f")
folder.mkdir(parents=True)
(folder / "layer_metadata.json").write_text(json.dumps(metadata, indent=2), encoding="utf-8")
print(f"Downloading {len(ids):,} parcel records to {folder}")
'''),
    n.v4.new_code_cell('''header = b'{"type":"FeatureCollection","features":['
footer = b']}'
parts, seen, buffer, buffer_size = [], set(), [], len(header) + len(footer)
def flush():
    global buffer, buffer_size
    if not buffer: return
    content = header + b",".join(buffer) + footer
    path = folder / f"parcels_{len(parts)+1:04d}.geojson"
    path.write_bytes(content)
    parts.append({"file": path.name, "features": len(buffer), "bytes": len(content), "sha256": hashlib.sha256(content).hexdigest()})
    buffer, buffer_size = [], len(header) + len(footer)

for start in range(0, len(ids), BATCH_SIZE):
    batch = ids[start:start+BATCH_SIZE]
    where = f"OBJECTID >= {batch[0]} AND OBJECTID <= {batch[-1]}"
    data = get_json("/query", {"where":where,"outFields":FIELDS,"returnGeometry":"true","outSR":4326,"f":"geojson"})
    features = data.get("features", [])
    returned = [f.get("properties",{}).get("OBJECTID") for f in features]
    if len(returned) != len(batch) or set(returned) != set(batch) or seen.intersection(returned):
        raise RuntimeError(f"Incomplete or changed batch at {start}; no completed manifest will be written")
    seen.update(returned)
    for feature in features:
        encoded = json.dumps(feature, ensure_ascii=False, separators=(",", ":")).encode("utf-8")
        if len(header)+len(footer)+len(encoded) > MAX_BYTES: raise RuntimeError("Single feature exceeds part size")
        if buffer and buffer_size + 1 + len(encoded) > MAX_BYTES: flush()
        buffer_size += len(encoded) + (1 if buffer else 0)
        buffer.append(encoded)
    print(f"\\r{len(seen):,} / {len(ids):,} parcels", end="", flush=True)
flush()
if seen != set(ids): raise RuntimeError("Object ID verification failed")
manifest = {"service":SERVICE,"downloaded_at":datetime.now().astimezone().isoformat(),"fields":FIELDS.split(","),"expected_count":len(ids),"downloaded_count":len(seen),"max_part_bytes":MAX_BYTES,"parts":parts,"note":"The live service may change during the download. ID checks cannot detect attribute or geometry edits during a run."}
(folder / "manifest.json").write_text(json.dumps(manifest,indent=2),encoding="utf-8")
print(f"\\nComplete: {len(parts)} parts in {folder.resolve()}")
''')], metadata={'kernelspec':{'display_name':'Python 3','language':'python','name':'python3'},'language_info':{'name':'python'}})
n.write(nb, 'Download_and_Split_SAGIS_Parcels.ipynb')

