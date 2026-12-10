const fs = require('node:fs');
const path = require('node:path');
const { pathToFileURL } = require('node:url');
const ts = require('typescript');

const sourcePath = path.resolve('src/services/api.ts');
const compiledPath = path.resolve('scripts/.api-under-test.mjs');
const source = fs.readFileSync(sourcePath, 'utf8').replace(
  /\(import\.meta\.env\.VITE_API_BASE_URL as string\s*\|\s*undefined\)/,
  "'http://api.test'",
);
const compiled = ts.transpileModule(source, {
  compilerOptions: { module: ts.ModuleKind.ES2022, target: ts.ScriptTarget.ES2022 },
}).outputText;

function assert(condition, message) {
  if (!condition) throw new Error(message);
}

function validResponse(pathname) {
  if (pathname.startsWith('/forecast')) {
    return Array.from({ length: 7 }, (_, index) => ({
      item_id: 4,
      forecast_date: `2026-11-${String(index + 24).padStart(2, '0')}`,
      predicted_sales: 12 + index,
      model_version: 'test-model',
      as_of_date: '2026-11-23',
    }));
  }
  if (pathname === '/inventory') {
    return { item_id: 4, on_hand: 37, as_of_date: '2026-11-23' };
  }
  return { item_id: 4, order_qty: 8, reason: 'API fixture', lead_time_days: 2, target_stock: 45 };
}

function response(body, status = 200) {
  return { ok: status >= 200 && status < 300, status, json: async () => body };
}

async function withFetch(mock, action) {
  const originalFetch = global.fetch;
  global.fetch = mock;
  try { await action(); } finally { global.fetch = originalFetch; }
}

(async () => {
  fs.writeFileSync(compiledPath, compiled);
  try {
    const { fetchDashboard } = await import(pathToFileURL(compiledPath));

    await withFetch(async (url) => response(validResponse(new URL(url).pathname)), async () => {
      const result = await fetchDashboard(4);
      assert(result.source === 'api', 'successful API result must be marked api');
      assert(result.forecast.length === 7, 'API adapter must return seven forecast days');
      assert(result.inventory.on_hand === 37 && result.inventory.source === 'api', 'inventory row must normalize');
      assert(result.suggestion.order_qty === 8, 'order suggestion must normalize');
    });

    await withFetch(async (url) => response({ data: validResponse(new URL(url).pathname) }), async () => {
      const result = await fetchDashboard(4);
      assert(result.forecast.length === 7 && result.inventory.on_hand === 37,
        'object-wrapped API records must normalize');
    });

    await withFetch(async () => response([]), async () => {
      let message = '';
      try { await fetchDashboard(0); } catch (error) { message = error.message; }
      assert(message.includes('số nguyên dương'), 'invalid item id must be rejected before fetch');
    });

    await withFetch(async (url) => {
      const body = validResponse(new URL(url).pathname);
      if (new URL(url).pathname.startsWith('/forecast')) body.pop();
      return response(body);
    }, async () => {
      let message = '';
      try { await fetchDashboard(4); } catch (error) { message = error.message; }
      assert(message.includes('đúng 7 ngày'), 'incomplete forecast must produce a clear validation error');
    });

  await withFetch(async (url) => {
    const pathname = new URL(url).pathname;
    if (pathname === '/inventory') {
      return response([{ item_id: 1, on_hand: 20 }, { item_id: 2, on_hand: 30 }]);
    }
    return response(validResponse(pathname));
  }, async () => {
    let message = '';
    try { await fetchDashboard(4); } catch (error) { message = error.message; }
    assert(message.includes('không trả tồn kho'), 'adapter must not use another item inventory');
  });

  await withFetch(async () => ({
    ok: true,
    status: 200,
    json: async () => { throw new Error('invalid JSON'); },
  }), async () => {
    let message = '';
    try { await fetchDashboard(4); } catch (error) { message = error.message; }
    assert(message.includes('không phải JSON'), 'invalid JSON must be reported clearly');
  });

    await withFetch(async (url) => response(validResponse(new URL(url).pathname), 503), async () => {
      let message = '';
      try { await fetchDashboard(4); } catch (error) { message = error.message; }
      assert(message.includes('HTTP 503'), 'non-success HTTP response must be surfaced');
    });

    await withFetch((_url, options) => new Promise((_resolve, reject) => {
      options.signal.addEventListener('abort', () => reject(new DOMException('Aborted', 'AbortError')));
    }), async () => {
      const originalSetTimeout = global.setTimeout;
      global.setTimeout = (callback) => originalSetTimeout(callback, 5);
      let message = '';
      try { await fetchDashboard(4); } catch (error) { message = error.message; }
      finally { global.setTimeout = originalSetTimeout; }
      assert(message.includes('không phản hồi'), 'timeout must produce a friendly message');
    });

    console.log('PASS API adapter: valid and wrapped data, item validation, missing data, invalid JSON, HTTP error, timeout');
  } finally {
    fs.rmSync(compiledPath, { force: true });
  }
})().catch((error) => {
  console.error(error);
  process.exitCode = 1;
});
