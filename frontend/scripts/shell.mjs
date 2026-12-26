import { readdir, readFile, writeFile } from 'node:fs/promises';
import { createHash } from 'node:crypto';
const assets = (await readdir('dist/assets')).map((a) => '/assets/' + a);
const shell = [
  '/index.html',
  '/mark.svg',
  '/manifest.webmanifest',
  '/icon-192.png',
  '/icon-512.png',
  '/mask-192.png',
  '/mask-512.png',
  ...assets,
];
const worker = await readFile('scripts/worker.js', 'utf8');
const hash = createHash('sha256').update(worker);
for (const path of shell) hash.update(await readFile('dist' + path));
await writeFile(
  'dist/sw.js',
  'const version="krik-' +
    hash.digest('hex').slice(0, 16) +
    '",shell=' +
    JSON.stringify(shell) +
    ';\n' +
    worker,
);
