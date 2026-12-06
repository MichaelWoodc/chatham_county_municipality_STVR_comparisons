/* Run by precompute_scenarios.ipynb. Uses the same engine as the interactive map. */
const fs = require('node:fs');
const path = require('node:path');
const vm = require('node:vm');
const {Worker, isMainThread, workerData, parentPort} = require('node:worker_threads');
const root = __dirname;
const distances = Array.from({length: 11}, (_, i) => i * 100);
const caps = Array.from({length: 15}, (_, i) => 1 + i);

if (!isMainThread) {
 const context = {window: {}, postMessage(message) {
  if (message.type !== 'result') return;
  const buffer = Buffer.allocUnsafe(message.result.chosen.length * 2);
  message.result.chosen.forEach((value, i) => buffer.writeUInt16LE(value, i * 2));
  const r = message.result;
  parentPort.postMessage({key: message.key, chosen: buffer.toString('base64'), total: r.total, existing: r.existing, other: r.otherExisting,
   groups: r.groups.map(g => [g.name, g.parcels, g.existing, g.selected]), residential: context.window.JURISDICTION_DATA.summary.residential_parcels});
 }};
 vm.createContext(context);
 vm.runInContext(fs.readFileSync(path.join(root, 'scenario.js'), 'utf8') + '\nscenarioWorkerMain()', context);
 vm.runInContext(fs.readFileSync(path.join(root, 'data', workerData.region + '.js'), 'utf8'), context);
 const parcels = context.window.JURISDICTION_DATA.parcels;
 if (parcels.length > 65536) throw new Error('Parcel index exceeds 16-bit cache encoding');
 context.onmessage({data: {parcels, region: workerData.region, jobs: workerData.jobs}});
} else {
 const jobs = [];
 for (const owner of [false, true]) {
  for (const distance of distances) {
   jobs.push({region: 'unincorporated', only: 'spacing', distance, cap: 5, owner});
   jobs.push({region: 'pooler', only: 'spacing', distance, cap: 5, owner});
   for (const cap of caps) jobs.push({region: 'unincorporated', only: 'mixed', distance, cap, owner});
  }
  for (const cap of caps) jobs.push({region: 'unincorporated', only: 'cap', distance: 0, cap, owner});
 }
 const workerCount = 4;
 const buckets = Array.from({length: workerCount}, () => []);
 for (const region of ['unincorporated', 'pooler']) {
  const regionJobs = jobs.filter(job => job.region === region);
  if (region === 'pooler') {
   buckets.push(regionJobs);
   continue;
  }
  regionJobs.forEach((job, i) => buckets[i % workerCount].push(job));
 }
 const signatures = {};
 const signatureContext = {window: {}};
 vm.createContext(signatureContext);
 vm.runInContext(fs.readFileSync(path.join(root, 'scenario_cache.js'), 'utf8'), signatureContext);
 vm.runInContext(fs.readFileSync(path.join(root, 'scenario.js'), 'utf8'), signatureContext);
 for (const region of ['unincorporated', 'pooler']) {
  vm.runInContext(fs.readFileSync(path.join(root, 'data', region + '.js'), 'utf8'), signatureContext);
  signatures[region] = signatureContext.scenarioDataSignature(signatureContext.window.JURISDICTION_DATA.parcels);
 }
 const output = {version: 1, signatures, engine: signatureContext.scenarioEngineSignature(signatureContext.scenarioWorkerMain), data: {}, meta: {}, summary: {}};
 let finished = 0, completed = 0;
 for (const bucket of buckets) {
  const region = bucket[0].region;
  const tasks = bucket.map(job => {
   const key = [job.region, Number(job.owner), job.only, job.distance, job.cap].join(':');
   return {key, only: job.only, cap: job.cap, mixedCap: job.cap, distance: job.distance,
    mixedDistance: job.distance, includeOwner: job.owner};
  });
  const worker = new Worker(__filename, {workerData: {region, jobs: tasks}});
  worker.on('message', message => {
   output.data[message.key] = message.chosen;
   const region = message.key.split(':')[0];
   output.meta[region] ||= {residential: message.residential, groups: message.groups.map(g => [g[0], g[1]])};
   output.summary[message.key] = {total: message.total, existing: message.existing, other: message.other,
    percent: Math.round(10000 * message.total / message.residential) / 100, groups: message.groups.map(g => [g[2], g[3]])};
   if (++completed % 50 === 0) console.log(`${completed}/${jobs.length} scenarios computed`);
  });
  worker.on('error', error => { console.error(error); process.exitCode = 1; });
  worker.on('exit', code => {
   if (code !== 0) { console.error(`Worker exited with ${code}`); process.exitCode = 1; }
   if (++finished !== buckets.length || process.exitCode) return;
   if (completed !== jobs.length) throw new Error(`Expected ${jobs.length} results, got ${completed}`);
   const target = path.join(root, 'data', 'precomputed_scenarios.js');
   fs.writeFileSync(target, 'window.PRECOMPUTED_SCENARIOS=' + JSON.stringify(output) + ';\n');
   console.log(`Saved ${completed} exact scenarios to ${target}`);
  });
 }
}
