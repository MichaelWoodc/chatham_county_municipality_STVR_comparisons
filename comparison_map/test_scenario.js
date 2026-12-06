const assert = require('node:assert/strict');
const fs = require('node:fs');
const path = require('node:path');
const vm = require('node:vm');

const context = {window: {}, postMessage() {}};
vm.createContext(context);
vm.runInContext(fs.readFileSync(path.join(__dirname, 'scenario.js'), 'utf8') + '\nscenarioWorkerMain()', context);

function run(parcels, options = {}) {
 const messages = [];
 context.postMessage = message => messages.push(message);
 context.onmessage({data: {parcels, region: 'unincorporated', cap: 5, mixedCap: 5, distance: 0, mixedDistance: 0, includeOwner: false, ...options}});
 return Object.fromEntries(messages.filter(message => message.type === 'result').map(message => [message.mode, message.result]));
}

const parcels = [];
function addGroup(name, count, licenses = []) {
 for (let i = 0; i < count; i++) parcels.push({p: name + i, g: name, r: true, x: parcels.length * 100, y: 0, rings: [], lic: licenses[i] ? [{occupancy: licenses[i]}] : []});
}
addGroup('A', 39, ['nonowner_proxy', 'nonowner_proxy']);
addGroup('B', 41, ['owner_proxy']);
addGroup('', 20, ['nonowner_proxy']);

const fixture = run(parcels);
const groups = Object.fromEntries(fixture.cap.groups.map(group => [group.name, group]));
assert.equal(groups.A.cap_limit, 1);
assert.equal(groups.A.existing, 2);
assert.equal(groups.A.selected, 0);
assert.equal(groups.B.cap_limit, 2);
assert.equal(groups.B.selected, 2);
assert.equal(groups[''].selected, 0);
assert.equal(fixture.cap.total, 5);
assert.equal(fixture.mixed.total, fixture.cap.total);
assert.equal(run(parcels, {only: 'cap', includeOwner: true}).cap.existing, 4);

vm.runInContext(fs.readFileSync(path.join(__dirname, 'data', 'unincorporated.js'), 'utf8'), context);
const county = context.window.JURISDICTION_DATA;
const cap = run(county.parcels, {only: 'cap'}).cap;
assert.equal(cap.total, 1755);
assert.equal((100 * cap.total / county.summary.residential_parcels).toFixed(2), '4.95');
for (const group of cap.groups) {
 assert.ok(group.existing + group.selected <= Math.max(group.existing, group.cap_limit), group.name);
 if (!group.name || group.existing >= group.cap_limit) assert.equal(group.selected, 0, group.name);
}
console.log('Scenario cap and owner-occupancy checks passed.');
