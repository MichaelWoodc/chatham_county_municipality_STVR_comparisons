const assert = require('node:assert/strict');
const fs = require('node:fs');
const path = require('node:path');
const vm = require('node:vm');
const context = {window: {}, postMessage() {}};
vm.createContext(context);
for (const name of ['area_breakdown.js', 'scenario.js']) vm.runInContext(fs.readFileSync(path.join(__dirname, name), 'utf8'), context);
for (const name of ['commission_districts', 'unincorporated']) vm.runInContext(fs.readFileSync(path.join(__dirname, 'data', name + '.js'), 'utf8'), context);
vm.runInContext('scenarioWorkerMain()', context);
const data = context.window.JURISDICTION_DATA;
const areas = context.areaGeometry(context.window.COMMISSION_DISTRICTS.features, f => Number(f.properties.UNIT));
const assignments = context.assignAreas(data.parcels, areas);
let result;
context.postMessage = message => { if (message.type === 'result') result = message.result; };
context.onmessage({data: {parcels: data.parcels, region: 'unincorporated', cap: 5, mixedCap: 5, distance: 0, mixedDistance: 0, includeOwner: false, only: 'cap'}});
const groups = context.districtBreakdown(data.parcels, assignments, result, false, areas.map(area => area.name));
assert.equal(groups.length >= 8, true);
assert.equal(groups.reduce((sum, group) => sum + group.parcels, 0), data.summary.residential_parcels);
assert.equal(groups.reduce((sum, group) => sum + group.existing, 0), result.existing);
assert.equal(groups.reduce((sum, group) => sum + group.selected, 0), result.chosen.length);
assert.equal(groups.reduce((sum, group) => sum + group.existing + group.selected, 0), result.total);
assert.equal(result.total, 1755);
context.onmessage({data: {parcels: data.parcels, region: 'unincorporated', cap: 5, mixedCap: 5, distance: 0, mixedDistance: 0, includeOwner: true, only: 'cap'}});
const includingOwner = context.districtBreakdown(data.parcels, assignments, result, true, areas.map(area => area.name));
assert.equal(includingOwner.reduce((sum, group) => sum + group.existing, 0), result.existing);
assert.equal(includingOwner.reduce((sum, group) => sum + group.selected, 0), result.chosen.length);
const fixture = [{r: 1, lat: .5, lon: .5, lic: []}, {r: 1, lat: 4, lon: 4, lic: [{occupancy: 'owner_proxy'}]}];
const square = context.areaGeometry([{geometry: {type: 'Polygon', coordinates: [[[0,0],[1,0],[1,1],[0,1],[0,0]]]}, properties: {}}], () => 1);
const ids = context.assignAreas(fixture, square);
assert.equal(ids[0], 1);
assert.equal(ids[1], null);
const counts = context.districtBreakdown(fixture, ids, {chosen: [0]}, true, [1]);
assert.equal(counts[0].selected, 1);
assert.equal(counts[1].existing, 1);
vm.runInContext(fs.readFileSync(path.join(__dirname, 'data', 'savannah_historic_districts.js'), 'utf8'), context);
const districts = context.areaGeometry(context.window.SAVANNAH_HISTORIC_DISTRICTS.features.filter(feature =>
 ['SAVANNAH DOWNTOWN HISTORIC DISTRICT', 'VICTORIAN HISTORIC DISTRICT', 'STREETCAR HISTORIC DISTRICT'].includes(feature.properties.DISTRICT)), feature => feature.properties.DISTRICT);
assert.equal(context.savannahDistrictAt(districts, -81.0940412, 32.0760246), 'SAVANNAH DOWNTOWN HISTORIC DISTRICT');
assert.equal(context.savannahDistrictAt(districts, -81.097705, 32.064772), 'VICTORIAN HISTORIC DISTRICT');
assert.equal(context.savannahDistrictAt(districts, -81.099, 32.057), 'STREETCAR HISTORIC DISTRICT');
assert.equal(context.savannahDistrictAt(districts, -81.2, 32), null);
assert.equal(context.savannahDistrictAt([districts[0], districts[0]], -81.0940412, 32.0760246), null);
const boundaryPoint = context.nearestAreaBoundary(square[0], .5, -.5);
assert.equal(boundaryPoint[0], 0);
assert.equal(boundaryPoint[1], .5);
vm.runInContext(fs.readFileSync(path.join(__dirname, 'data', 'neighborhoods.js'), 'utf8'), context);
const neighborhoods = context.areaGeometry(context.window.COUNTY_NEIGHBORHOODS.features, feature => feature.properties.name);
const neighbors = context.neighboringAreas(neighborhoods), colors = context.areaColorIndexes(neighborhoods, 8);
assert.ok(neighbors.some(items => items.size > 0));
for (let i = 0; i < neighbors.length; i++) for (const neighbor of neighbors[i]) {
 assert.ok(neighbors[neighbor].has(i));
 assert.notEqual(colors[i], colors[neighbor], `${neighborhoods[i].name} / ${neighborhoods[neighbor].name}`);
}
const reviewFixture = [
 {p:'1',r:1,g:'A',flag:true,lic:[]},
 {p:'1',r:1,g:'A',flag:true,lic:[]},
 {p:'2',r:1,g:'A',flag:true,lic:[]},
 {p:'2',r:1,g:'A',flag:false,lic:[{occupancy:'owner'}]},
 {p:'3',r:0,g:'A',flag:true,lic:[]},
 {p:'',r:1,g:'A',flag:true,lic:[]},
 {p:'4',r:1,g:'B',flag:true,lic:[]},
];
const reviews = context.countyReviewCounts(reviewFixture);
assert.equal(reviews.get('A'), 1);
assert.equal(reviews.get('B'), 1);
const realReviews = context.countyReviewCounts(data.parcels);
assert.equal([...realReviews.values()].reduce((sum, count) => sum + count, 0), 81);
assert.equal(context.countyOverFive(5, 100), false);
assert.equal(context.countyOverFive(50, 1001), false);
assert.equal(context.countyOverFive(50, 999), true);
assert.equal(context.countyOverFive(1, 0), false);
console.log('District assignment and scenario reconciliation checks passed.');

const unorderedNeighborhoods = context.areaGeometry(context.window.COUNTY_NEIGHBORHOODS.features, feature => feature.properties.name, true);
assert.deepEqual(Array.from(unorderedNeighborhoods.filter(area => context.areaContains(area, -81.063207, 32.012353)), area => area.name), ['Bona Bella/Majestic Oaks']);
