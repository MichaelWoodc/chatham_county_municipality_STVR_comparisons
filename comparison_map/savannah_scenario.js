function savannahScreeningScenario(parcels, wardFeatures) {
 const groups = new Map();
 const outsideGroups = new Map();
 const wardsByBounds = wardFeatures.map(feature => {
  const polygons = feature.geometry.type === 'Polygon' ? [feature.geometry.coordinates] : feature.geometry.coordinates;
  let minX = Infinity, minY = Infinity, maxX = -Infinity, maxY = -Infinity;
  for (const polygon of polygons) for (const ring of polygon) for (const [x, y] of ring) {
   minX = Math.min(minX, x); minY = Math.min(minY, y); maxX = Math.max(maxX, x); maxY = Math.max(maxY, y);
  }
  return {name: feature.properties.Name_Full, polygons, minX, minY, maxX, maxY};
 });
 function inRing(x, y, ring) {
  let inside = false;
  for (let i = 0, j = ring.length - 1; i < ring.length; j = i++) {
   const [xi, yi] = ring[i], [xj, yj] = ring[j];
   if ((yi > y) !== (yj > y) && x < (xj - xi) * (y - yi) / (yj - yi) + xi) inside = !inside;
  }
  return inside;
 }
 function outsideWard(parcel) {
  let found = '';
  for (const ward of wardsByBounds) {
   if (parcel.lon < ward.minX || parcel.lon > ward.maxX || parcel.lat < ward.minY || parcel.lat > ward.maxY) continue;
   if (!ward.polygons.some(polygon => inRing(parcel.lon, parcel.lat, polygon[0]) && !polygon.slice(1).some(ring => inRing(parcel.lon, parcel.lat, ring)))) continue;
   if (found) return '';
   found = ward.name;
  }
  return found;
 }
 let residentialBuildings = 0, outsideExisting = 0, unassignedExisting = 0, outsideUnassigned = 0, outsideUnassignedExisting = 0;
 const unassignedPoints = [];
 for (let i = 0; i < parcels.length; i++) {
  const parcel = parcels[i];
  if (!parcel.r || !(Number(parcel.year_built) > 0)) continue;
  residentialBuildings++;
  const current = parcel.lic.some(license => license.occupancy === 'nonowner');
  if (!parcel.eligible) {
   if (current) outsideExisting++;
   const name = outsideWard(parcel);
   if (!name) { outsideUnassigned++; if (current) outsideUnassignedExisting++; unassignedPoints.push([parcel.lat, parcel.lon]); continue; }
   let group = outsideGroups.get(name);
   if (!group) outsideGroups.set(name, group = {name, parcels: 0, existing: 0});
   group.parcels++;
   if (current) group.existing++;
   continue;
  }
  if (!parcel.g) {
   if (current) unassignedExisting++;
   continue;
  }
  let group = groups.get(parcel.g);
  if (!group) groups.set(parcel.g, group = {name: parcel.g, parcels: 0, existing: 0, candidates: []});
  group.parcels++;
  if (current) group.existing++;
  else if (!parcel.lic.length) group.candidates.push(i);
 }
 const chosen = [];
 const wards = [...groups.values()].map(group => {
  const cap = Math.floor(group.parcels * .2);
  const selected = Math.min(group.candidates.length, Math.max(0, cap - group.existing));
  chosen.push(...group.candidates.slice(0, selected));
  return {name: group.name, parcels: group.parcels, existing: group.existing, cap, selected};
 });
 const center = unassignedPoints.reduce((sum, point) => [sum[0] + point[0] / unassignedPoints.length, sum[1] + point[1] / unassignedPoints.length], [0, 0]);
 let outsideUnassignedAnchor = null, bestDistance = Infinity;
 for (const point of unassignedPoints) {
  const distance = (point[0] - center[0]) ** 2 + (point[1] - center[1]) ** 2;
  if (distance < bestDistance) { bestDistance = distance; outsideUnassignedAnchor = point; }
 }
 return {residentialBuildings, outsideExisting, unassignedExisting, outsideUnassigned, outsideUnassignedExisting, outsideUnassignedAnchor, outsideGroups: [...outsideGroups.values()], groups: wards, chosen,
  existing: wards.reduce((sum, group) => sum + group.existing, 0),
  total: wards.reduce((sum, group) => sum + group.existing + group.selected, 0)};
}
function savannahWardComparison(parcels, scenario, includeOwner, selectedName, includeAll = false) {
 const groups = new Map(scenario.groups.map(group => [group.name, {...group, residential: 0, counted: 0, allParcels: 0, allCounted: 0}]));
 for (const parcel of parcels) {
  if (!parcel.eligible || !parcel.g) continue;
  let group = groups.get(parcel.g);
  if (!group) {
   group = {name: parcel.g, parcels: 0, existing: 0, selected: 0, residential: 0, counted: 0, allParcels: 0, allCounted: 0};
   groups.set(parcel.g, group);
  }
  group.allParcels++;
  if (parcel.lic.some(license => includeOwner || !['owner', 'owner_proxy'].includes(license.occupancy))) group.allCounted++;
  if (parcel.r) {
   group.residential++;
   if (parcel.lic.some(license => includeOwner || !['owner', 'owner_proxy'].includes(license.occupancy))) group.counted++;
  }
 }
 return [...groups.values()].filter(group => includeAll || group.counted || group.name === selectedName).sort((a, b) => a.name.localeCompare(b.name));
}
