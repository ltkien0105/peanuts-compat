// Copies what the Log Doctor runs in the browser into public/digest/ (not committed):
// upstream's log_digest.py with every file it reads, at the same relative paths, and the site's harvest.py,
// whose digest_fields/result_of give the same result words as the compatibility pages.
import { cpSync, rmSync, existsSync, readdirSync, writeFileSync } from 'node:fs';
import { join, dirname, relative, sep } from 'node:path';
import { fileURLToPath } from 'node:url';

const root = join(dirname(fileURLToPath(import.meta.url)), '..');
const out = join(root, 'public/digest');
const copies = [
  ['upstream/dm/tools', 'repo/dm/tools'],
  ['upstream/docs', 'repo/docs'],
  ['upstream/scripts', 'repo/scripts'],
  ['tools/harvest.py', 'site/harvest.py'],
  ['tools/issue_form.py', 'site/issue_form.py'],
];
rmSync(out, { recursive: true, force: true });
for (const [from, to] of copies) {
  const src = join(root, from);
  if (!existsSync(src)) throw new Error(`copy-digest: ${from} is missing; run tools/sync_upstream.py first`);
  cpSync(src, join(out, to), { recursive: true, filter: (p) => !p.includes('__pycache__') });
}
// the page cannot list a folder on a static host: it fetches the files named here
const files = readdirSync(out, { recursive: true, withFileTypes: true })
  .filter((d) => d.isFile())
  .map((d) => relative(out, join(d.parentPath, d.name)).split(sep).join('/'))
  .sort();
writeFileSync(join(out, 'files.json'), JSON.stringify(files, null, 1) + '\n');
console.log(`copy-digest: ${files.length} files into public/digest/`);
