const assert = require('node:assert/strict');
const fs = require('node:fs');
const path = require('node:path');
const vm = require('node:vm');

const context = {window: {}};
vm.createContext(context);
vm.runInContext(fs.readFileSync(path.join(__dirname, 'savannah_scenario.js'), 'utf8'), context);

function ward(name, x) {
 return {properties: {Name_Full: name}, geometry: {type: 'Polygon', coordinates: [[[x, 0], [x + 1, 0], [x + 1, 1], [x, 1], [x, 0]]]}};
}
const parcels = [];
function add(count, group, x, eligible, occupancies = []) {
 for (let i = 0; i < count; i++) parcels.push({r: 1, year_built: 1950, lat: .5, lon: x, eligible, g: group, lic: occupancies[i] ? [{occupancy: occupancies[i]}] : []});
}
add(11, 'A', .5, true, ['nonowner', 'nonowner', 'nonowner']);
add(10, 'B', 2.5, true, ['nonowner', 'owner']);
add(2, '', 2.5, false, ['nonowner']);
add(1, '', 99, false);
parcels.push({r: 1, year_built: null, lat: .5, lon: .5, eligible: true, g: 'A', lic: []});
const result = context.savannahScreeningScenario(parcels, [ward('A', 0), ward('B', 2)]);
const groups = Object.fromEntries(result.groups.map(group => [group.name, group]));
assert.equal(result.residentialBuildings, 24);
assert.equal(groups.A.cap, 2);
assert.equal(groups.A.existing, 3);
assert.equal(groups.A.selected, 0);
assert.equal(groups.B.selected, 1);
assert.equal(result.total, 5);
assert.equal(result.outsideExisting, 1);
assert.equal(result.outsideUnassigned, 1);
assert.ok(result.chosen.every(index => parcels[index].eligible && !parcels[index].lic.length));
assert.equal(result.outsideGroups[0].name, 'B');
assert.equal(result.outsideGroups[0].parcels, 2);
const displayParcels = [
 {r: 1, eligible: true, g: 'A', lic: [{occupancy: 'nonowner'}]},
 {r: 1, eligible: true, g: 'A', lic: [{occupancy: 'owner'}]},
 {r: 1, eligible: true, g: 'A', lic: []},
 {r: 0, eligible: true, g: 'A', lic: [{occupancy: 'nonowner'}]},
 {r: 1, eligible: false, g: 'A', lic: [{occupancy: 'nonowner'}]},
 {r: 1, eligible: true, g: 'C', lic: []},
];
let display = context.savannahWardComparison(displayParcels, result, false, 'C');
assert.equal(display.length, 2);
assert.equal(display[0].name, 'A');
assert.equal(display[0].residential, 3);
assert.equal(display[0].counted, 1);
assert.equal(display[0].parcels, groups.A.parcels);
assert.equal(display[1].name, 'C');
assert.equal(display[1].counted, 0);
assert.equal(display[1].parcels, 0);
display = context.savannahWardComparison(displayParcels, result, true, null);
assert.equal(display.length, 1);
assert.equal(display[0].counted, 2);
display = context.savannahWardComparison(displayParcels, result, false, null, true);
assert.equal(display.find(group => group.name === 'C').counted, 0);
assert.equal(display.find(group => group.name === 'C').residential, 1);

for (const name of ['savannah_wards', 'city_of_savannah']) {
 vm.runInContext(fs.readFileSync(path.join(__dirname, 'data', name + '.js'), 'utf8'), context);
}
const county = context.window.JURISDICTION_DATA;
const actual = context.savannahScreeningScenario(county.parcels, context.window.SAVANNAH_WARDS.features);
assert.equal(actual.residentialBuildings, 43899);
assert.equal(actual.existing, 742);
assert.equal(actual.total, 995);
assert.equal((100 * actual.total / actual.residentialBuildings).toFixed(2), '2.27');
assert.equal(actual.chosen.length, 253);
assert.ok(actual.chosen.every(index => county.parcels[index].eligible && county.parcels[index].g && !county.parcels[index].lic.length));
for (const group of actual.groups) {
 assert.ok(group.existing + group.selected <= Math.max(group.existing, group.cap), group.name);
}
console.log('Savannah screening and outside-ward checks passed.');
