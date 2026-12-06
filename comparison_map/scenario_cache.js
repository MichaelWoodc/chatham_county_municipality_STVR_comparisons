function scenarioDataSignature(parcels) {
 let a = 2166136261, b = 5381;
 for (const p of parcels) {
  const text = JSON.stringify([p.p,p.r,p.g,p.x,p.y,p.rings,p.eligible,p.lic.map(x=>x.occupancy)]);
  for (let i = 0; i < text.length; i++) {
   const c = text.charCodeAt(i);
   a = Math.imul(a ^ c, 16777619);
   b = Math.imul(b ^ c, 33);
  }
 }
 return (a >>> 0).toString(16) + '-' + (b >>> 0).toString(16);
}
function scenarioEngineSignature(engine) {
 let hash = 2166136261;
 const text = engine.toString();
 for (let i = 0; i < text.length; i++) hash = Math.imul(hash ^ text.charCodeAt(i), 16777619);
 return (hash >>> 0).toString(16);
}
function scenarioCacheKey(region, includeOwner, mode, distance, cap) {
 return [region, Number(includeOwner), mode, mode === 'cap' ? 0 : distance, mode === 'spacing' ? 5 : cap].join(':');
}
function loadCachedScenario(cache, region, parcels, includeOwner, mode, distance, cap) {
 const key = scenarioCacheKey(region, includeOwner, mode, distance, cap);
 const encoded = cache.data[key], summary = cache.summary && cache.summary[key], meta = cache.meta && cache.meta[region];
 if (typeof encoded !== 'string' || !summary || !meta) throw new Error('Precomputed scenario missing: ' + key);
 const raw = atob(encoded);
 if (raw.length % 2) throw new Error('Invalid precomputed scenario: ' + key);
 const chosen = [];
 for (let i = 0; i < raw.length; i += 2) {
  const index = raw.charCodeAt(i) | raw.charCodeAt(i + 1) << 8;
  if (!parcels[index]) throw new Error('Invalid parcel index in precomputed scenario: ' + key);
  chosen.push(index);
 }
 return {chosen, existing: summary.existing, otherExisting: summary.other, total: summary.total, percent: summary.percent,
  groups: meta.groups.map(([name, n], i) => ({name, parcels: n, cap_limit: Math.floor(n * cap / 100),
   existing: summary.groups[i][0], selected: summary.groups[i][1]}))};
}