const fs = require('node:fs');
const path = require('node:path');

const chunkPath = path.join(
  __dirname,
  '..',
  'node_modules',
  'vite',
  'dist',
  'node',
  'chunks',
  'dep-BK3b2jBa.js',
);

if (!fs.existsSync(chunkPath)) {
  console.log('[smartstock] Vite Windows child-process workaround skipped (chunk not found).');
  process.exit(0);
}

let source = fs.readFileSync(chunkPath, 'utf8');
if (source.includes('smartstock Windows realpath fallback')) {
  console.log('[smartstock] Vite Windows realpath workaround is active.');
  process.exit(0);
}

const start = source.indexOf('function optimizeSafeRealPathSync() {');
const end = source.indexOf('\nfunction ensureWatchedFile', start);
if (start < 0 || end < 0 || !source.slice(start, end).includes('exec("net use"')) {
  console.warn('[smartstock] Vite Windows workaround could not match this Vite version.');
  process.exit(0);
}

source = `${source.slice(0, start)}function optimizeSafeRealPathSync() {\n  // smartstock Windows realpath fallback avoids child processes in restricted shells.\n  safeRealpathSync = fs__default.realpathSync.native;\n}${source.slice(end)}`;
fs.writeFileSync(chunkPath, source);
console.log('[smartstock] Patched Vite Windows net-use lookup for restricted shells.');
