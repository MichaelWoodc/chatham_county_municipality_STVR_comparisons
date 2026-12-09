function areaGeometry(features, nameOf, evenOdd = false) {
 return features.map((feature, index) => {
  const geometry = feature.geometry;
  const polygons = geometry.type === 'Polygon' ? [geometry.coordinates] : geometry.coordinates;
  let minX = Infinity, minY = Infinity, maxX = -Infinity, maxY = -Infinity;
  for (const polygon of polygons) for (const ring of polygon) for (const [x, y] of ring) {
   minX = Math.min(minX, x); minY = Math.min(minY, y); maxX = Math.max(maxX, x); maxY = Math.max(maxY, y);
  }
  return {name: nameOf(feature, index), polygons, minX, minY, maxX, maxY, evenOdd};
 });
}
function areaContains(area, x, y) {
 if (!Number.isFinite(x) || !Number.isFinite(y) || x < area.minX || x > area.maxX || y < area.minY || y > area.maxY) return false;
 function inRing(ring) {
  let inside = false;
  for (let i = 0, j = ring.length - 1; i < ring.length; j = i++) {
   const [xi, yi] = ring[i], [xj, yj] = ring[j];
   if ((yi > y) !== (yj > y) && x < (xj - xi) * (y - yi) / (yj - yi) + xi) inside = !inside;
  }
  return inside;
 }
 return area.polygons.some(polygon => area.evenOdd ? polygon.reduce((inside, ring) => inside !== inRing(ring), false) : inRing(polygon[0]) && !polygon.slice(1).some(inRing));
}
function savannahDistrictAt(areas, x, y) {
 const matches = areas.filter(area => areaContains(area, x, y));
 return matches.length === 1 ? matches[0].name : null;
}
function neighboringAreas(areas, tolerance = .00005) {
 const grid = new Map(), neighbors = areas.map(() => new Set());
 areas.forEach((area, index) => {
  for (const polygon of area.polygons) for (const ring of polygon) for (const [x, y] of ring) {
   const gx = Math.floor(x / tolerance), gy = Math.floor(y / tolerance);
   for (let dx = -1; dx <= 1; dx++) for (let dy = -1; dy <= 1; dy++) {
    for (const point of grid.get((gx + dx) + ',' + (gy + dy)) || []) {
     if (point.index !== index && Math.hypot(x - point.x, y - point.y) <= tolerance) {
      neighbors[index].add(point.index);
      neighbors[point.index].add(index);
     }
    }
   }
   const key = gx + ',' + gy;
   if (!grid.has(key)) grid.set(key, []);
   grid.get(key).push({x, y, index});
  }
 });
 return neighbors;
}
function areaColorIndexes(areas, colorCount) {
 const neighbors = neighboringAreas(areas), colors = areas.map(() => -1);
 const order = areas.map((_, index) => index).sort((a, b) => neighbors[b].size - neighbors[a].size || a - b);
 for (const index of order) {
  const usage = Array(colorCount).fill(0);
  for (const other of neighbors[index]) if (colors[other] >= 0) usage[colors[other]]++;
  colors[index] = usage.indexOf(Math.min(...usage));
 }
 return colors;
}
function nearestAreaBoundary(area, x, y) {
 let best = null, distance = Infinity;
 for (const polygon of area.polygons) for (const ring of polygon) for (let i = 1; i < ring.length; i++) {
  const [ax, ay] = ring[i - 1], [bx, by] = ring[i], dx = bx - ax, dy = by - ay;
  const length = dx * dx + dy * dy, t = length ? Math.max(0, Math.min(1, ((x - ax) * dx + (y - ay) * dy) / length)) : 0;
  const lon = ax + t * dx, lat = ay + t * dy, d = (lon - x) ** 2 + (lat - y) ** 2;
  if (d < distance) { distance = d; best = [lat, lon]; }
 }
 return best;
}
function assignAreas(parcels, areas) {
 return parcels.map(parcel => {
  if (!parcel.r) return null;
  const matches = areas.filter(area => areaContains(area, parcel.lon, parcel.lat));
  return matches.length === 1 ? matches[0].name : null;
 });
}
function districtBreakdown(parcels, assignments, result, includeOwner, districtNames) {
 const groups = new Map(districtNames.map(name => [name, {name, parcels: 0, existing: 0, selected: 0}]));
 groups.set(null, {name: 'Unassigned district', parcels: 0, existing: 0, selected: 0});
 const chosen = new Set(result.chosen);
 parcels.forEach((parcel, index) => {
  if (!parcel.r) return;
  const group = groups.get(assignments[index]);
  if (!group) throw new Error('Unknown commission district assignment');
  group.parcels++;
  if (parcel.lic.some(license => includeOwner || !['owner', 'owner_proxy'].includes(license.occupancy))) group.existing++;
  if (chosen.has(index)) group.selected++;
 });
 return [...groups.values()].filter(group => group.name !== 'Unassigned district' || group.parcels);
}
function countyReviewCounts(parcels) {
 const licensed = new Set(parcels.filter(parcel => parcel.p && parcel.lic.length).map(parcel => parcel.p));
 const groups = new Map(), seen = new Set();
 for (const parcel of parcels) {
  if (!parcel.r || !parcel.flag || !parcel.p || licensed.has(parcel.p) || seen.has(parcel.p)) continue;
  seen.add(parcel.p);
  const name = parcel.g || '';
  groups.set(name, (groups.get(name) || 0) + 1);
 }
 return groups;
}
function countyOverFive(count, parcels) {
 return parcels > 0 && count * 100 > parcels * 5;
}
