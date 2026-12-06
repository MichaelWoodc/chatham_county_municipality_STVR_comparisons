const assert = require('node:assert/strict');
const fs = require('node:fs');
const path = require('node:path');
const vm = require('node:vm');

const root = __dirname;
const context = {window: {}, atob, postMessage() {}};
vm.createContext(context);
for (const name of ['scenario.js', 'scenario_cache.js', 'data/precomputed_scenarios.js']) {
 vm.runInContext(fs.readFileSync(path.join(root, name), 'utf8'), context);
}
const cache = context.window.PRECOMPUTED_SCENARIOS;
assert.equal(cache.version, 1);
assert.equal(cache.engine, context.scenarioEngineSignature(context.scenarioWorkerMain));
assert.equal(Object.keys(cache.data).length, 404);
vm.runInContext('scenarioWorkerMain()', context);
for (const region of ['unincorporated', 'pooler']) {
 vm.runInContext(fs.readFileSync(path.join(root, 'data', region + '.js'), 'utf8'), context);
 const parcels = context.window.JURISDICTION_DATA.parcels;
 assert.equal(cache.signatures[region], context.scenarioDataSignature(parcels));
 for (const owner of [false, true]) {
  for (const distance of Array.from({length: 11}, (_, i) => i * 100)) {
   assert.equal(typeof cache.data[context.scenarioCacheKey(region, owner, 'spacing', distance, 5)], 'string');
   if (region === 'unincorporated') {
    for (let cap = 1; cap <= 15; cap++) {
     assert.equal(typeof cache.data[context.scenarioCacheKey(region, owner, 'mixed', distance, cap)], 'string');
    }
   }
  }
  if (region === 'unincorporated') for (let cap = 1; cap <= 15; cap++) {
   assert.equal(typeof cache.data[context.scenarioCacheKey(region, owner, 'cap', 0, cap)], 'string');
  }
 }
 const samples = region === 'pooler'
  ? [['spacing', 0, 5, false], ['spacing', 1000, 9, true]]
  : [['cap', 0, 1, false], ['cap', 0, 5, false], ['cap', 0, 15, true], ['spacing', 500, 9, false],
   ['mixed', 0, 5, false], ['mixed', 500, 5, true], ['mixed', 1000, 15, false]];
 for (const [mode, distance, cap, includeOwner] of samples) {
  let actual;
  context.postMessage = message => { if (message.type === 'result') actual = message.result; };
  context.onmessage({data: {parcels, region, cap, mixedCap: cap, distance, mixedDistance: distance, only: mode, includeOwner}});
  const stored = context.loadCachedScenario(cache, region, parcels, includeOwner, mode, distance, cap);
  assert.equal(stored.percent, Math.round(10000 * actual.total / context.window.JURISDICTION_DATA.summary.residential_parcels) / 100);
  delete stored.percent;
  assert.deepEqual(JSON.parse(JSON.stringify(stored)), JSON.parse(JSON.stringify(actual)),
   `${region} ${mode} ${distance}ft ${cap}% owner=${includeOwner}`);
  if (region === 'unincorporated' && mode === 'cap' && cap === 5 && !includeOwner) {
   assert.equal(stored.total, 1755);
  }
 }
 assert.throws(() => context.loadCachedScenario(cache, region, parcels, false, 'spacing', 25, 5),
  /Precomputed scenario missing/);
 const key = context.scenarioCacheKey(region, false, 'spacing', 0, 5);
 assert.throws(() => context.loadCachedScenario({data: {[key]: 'AA=='}, summary: {[key]: {}}, meta: {[region]: {}}}, region, parcels, false, 'spacing', 0, 5),
  /Invalid precomputed scenario/);
 const original = parcels[0].eligible;
 parcels[0].eligible = original === false;
 assert.notEqual(cache.signatures[region], context.scenarioDataSignature(parcels));
 parcels[0].eligible = original;
}
console.log('All 404 cached scenarios exist; sampled placements and counts match the engine.');
