const fs = require('node:fs');
const Module = require('node:module');
const path = require('node:path');
const ts = require('typescript');

const sourcePath = path.resolve('src/data/mock.ts');
const source = fs.readFileSync(sourcePath, 'utf8');
const output = ts.transpileModule(source, {
  compilerOptions: { module: ts.ModuleKind.CommonJS, target: ts.ScriptTarget.ES2020 },
}).outputText;
const compiled = new Module(path.resolve('src/data/mock.cjs'), module);
compiled.filename = path.resolve('src/data/mock.cjs');
compiled.paths = module.paths;
compiled._compile(output, compiled.filename);
const { makeMock, products, simulatePolicies } = compiled.exports;

function assert(condition, message) {
  if (!condition) throw new Error(message);
}

for (const product of products) {
  const data = makeMock(product.id);
  assert(data.forecast.length === 7, `item ${product.id} forecast must have 7 days`);
  assert(data.itemId === product.id, 'item id mismatch');
  assert(data.forecast.every((day) => Number.isFinite(day.forecast) && day.forecast >= 0
    && Number.isFinite(Date.parse(day.date))), 'invalid forecast row');
  assert(new Set(data.forecast.map((day) => day.date)).size === 7, 'forecast dates must be unique');
}

const data = makeMock(1);
const expectedOrder = Math.max(0, data.forecast.slice(0, 2)
  .reduce((sum, day) => sum + day.forecast, 0) + 30 - data.inventory.on_hand);
assert(data.suggestion.order_qty === expectedOrder, 'suggested quantity formula mismatch');
assert(data.policies.length === 2, 'expected two policy comparisons');
assert(data.policies.every((policy) => policy.stockoutRate >= 0 && policy.stockoutRate <= 1
  && policy.averageInventory >= 0 && policy.orderCount >= 0 && policy.timeline.length === 7),
'invalid simulation metrics');
assert(data.source === 'mock', 'mock source should be identified');

const highDemand = Array.from({ length: 7 }, (_, index) => ({
  date: `2026-11-${String(index + 1).padStart(2, '0')}`,
  forecast: 100,
  model: 'test',
}));
const fixedPolicy = simulatePolicies(highDemand, 0)[0];
assert(fixedPolicy.timeline[0].order_qty === 150, 'threshold policy should place the fixed order on day 1');
assert(fixedPolicy.timeline[0].stockout === 100, 'same-day demand must not consume an order before lead time');
assert(fixedPolicy.timeline[1].stockout === 100, 'two-day lead time must keep the shipment pending on day 2');
assert(fixedPolicy.timeline[2].stockout === 0, 'the first shipment should arrive on day 3');

console.log('PASS mock data: 10 products, 7-day forecasts, suggested quantity, policy KPIs, two-day lead time');
