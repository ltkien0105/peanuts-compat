/**
 * The Log Doctor, in the browser only: Pyodide runs upstream's log_digest.py on the dropped file,
 * and the site's harvest.py turns its JSON into the same result words as the compatibility pages.
 * The log is written to Pyodide's in-memory file system and never sent anywhere.
 */
import { classOf, reasonOf } from '../lib/result';

const PYODIDE = 'https://cdn.jsdelivr.net/pyodide/v314.0.8/full/';
// pyodide.js is checked against this hash: a changed file on the CDN does not run (it would see the dropped log)
const PYODIDE_SRI = 'sha384-0Tw0jFeRF+UzB1HbzjzDi5ZNMyMclQPHmYkEquv9V+lAj/rZBHxu1c35Uq28kDPo';
const MAX_LOG = 64 << 20;   // what the harvester reads at most, as upstream does
const ISSUE_FORM = 'https://github.com/igawa6/peanuts-native/issues/new';
const ROOT = '/digest';

// log_digest.main is the command line itself: its output is caught the same way a shell would see it
const GLUE = `
import sys, io, json, contextlib
sys.path[:0] = ['${ROOT}/repo/dm/tools', '${ROOT}/site']
import log_digest, harvest

def _main(args):
    o, e = io.StringIO(), io.StringIO()
    with contextlib.redirect_stdout(o), contextlib.redirect_stderr(e):
        try:
            rc = log_digest.main(args)
        except SystemExit as x:
            rc = x.code
        except Exception as x:
            rc, e = 2, io.StringIO(f'{type(x).__name__}: {x}')
    return o.getvalue(), rc, e.getvalue().strip()

def site_digest(path):
    out = {}
    out['json'], out['json_rc'], out['json_err'] = _main([path, '--json'])
    out['text'], out['text_rc'], out['text_err'] = _main([path])
    if out['json_rc'] == 0:
        d = json.loads(out['json'])
        g = harvest.digest_fields(d)
        out['fields'], out['result'], out['header'] = g, harvest.result_of(g), d.get('header') or {}
    del out['json']
    return json.dumps(out)
`;

interface Fields { title_id?: string; game_build?: number | null; log_driver?: string; log_app_version?: string; verdict?: string;
  verdict_kind?: string; error?: string; fps_median?: number | null; stage?: number | null; failed?: string }
interface Out { text: string; text_rc: number; text_err: string; json_rc: number; json_err: string;
  fields?: Fields; result?: string; header?: Record<string, string> }
interface Data {
  reports: { issue: number; url: string; state: string; title: string; title_id: string; error: string; cls: string; result: string }[];
  form: Record<string, string[]>;
  labels: Record<string, string>;
  games: Record<string, { name: string; builds: Record<string, string> }>;
  base: string;
}
interface Pyodide {
  FS: { mkdirTree(p: string): void; writeFile(p: string, d: string | Uint8Array): void; unlink(p: string): void };
  runPython(code: string): unknown;
  globals: { get(name: string): (...a: unknown[]) => string };
}
declare global { interface Window { loadPyodide?: (o: { indexURL: string }) => Promise<Pyodide> } }

const $ = <T extends Element>(sel: string, root: ParentNode = document) => root.querySelector<T>(sel)!;
const fill = (s: string, vars: Record<string, string>) => s.replace(/\{(\w+)\}/g, (_, k) => vars[k] ?? '');

function loadScript(src: string): Promise<void> {
  return new Promise((ok, fail) => {
    const s = document.createElement('script');
    s.src = src; s.integrity = PYODIDE_SRI; s.crossOrigin = 'anonymous'; s.onload = () => ok(); s.onerror = () => fail(new Error(`cannot load ${src}`));
    document.head.append(s);
  });
}

async function boot(data: Data, status: (s: string) => void, S: Record<string, string>): Promise<Pyodide> {
  await loadScript(PYODIDE + 'pyodide.js');
  const py = await window.loadPyodide!({ indexURL: PYODIDE });
  status(S['doctor.status.files']);
  const files: string[] = await (await fetch(`${data.base}digest/files.json`)).json();
  await Promise.all(files.map(async (f) => {
    const r = await fetch(`${data.base}digest/${f}`);
    if (!r.ok) throw new Error(`${f}: HTTP ${r.status}`);
    const path = `${ROOT}/${f}`;
    py.FS.mkdirTree(path.slice(0, path.lastIndexOf('/')));
    py.FS.writeFile(path, new Uint8Array(await r.arrayBuffer()));
  }));
  py.runPython(GLUE);
  return py;
}

// ---------------------------------------------------------------- the pre-filled issue link

/** The form's option for a value, or undefined when none fits. */
const option = (data: Data, id: string, test: (o: string) => boolean) => data.form[id]?.find(test);

/** The form's dropdown options the log points to, by field id: GitHub cannot pick a dropdown from a URL, so these are written out for the reporter. */
export function picks(data: Data, f: Fields, h: Record<string, string>): Record<string, string> {
  const q: Record<string, string> = {};
  const set = (id: string, v: string | undefined) => { if (v) q[id] = v; };
  const tid = f.title_id ?? '';
  const display = f.game_build != null ? data.games[tid]?.builds[String(f.game_build)] : undefined;
  set('game', display ? option(data, 'game', (o) => o.endsWith(`(${tid})`) && o.includes(` ${display} (`)) : undefined);
  const app = (f.log_app_version ?? '').trim();
  set('release', app ? option(data, 'release', (o) => o === app || o.startsWith(`${app} `)) : undefined);
  const device = h.device ?? '';
  const model = device.split(',')[0].toLowerCase();
  const DEVICES: [RegExp, string][] = [[/\bthor\b/, 'AYN Thor'], [/\bodin/, 'AYN Odin'], [/retroid pocket duo|\brp ?duo\b/, 'Retroid Pocket Duo'],
    [/pocket ds/, 'AYANEO Pocket DS']];
  const dv = DEVICES.find(([rx]) => rx.test(model));
  set('device', dv ? option(data, 'device', (o) => o.startsWith(dv[1])) : undefined);
  const adreno = /Adreno \(TM\) (\d{3})/.exec(h.gpu ?? '')?.[1];
  if (adreno) {
    const hits = data.form.chip?.filter((o) => new RegExp(`Adreno ${adreno}\\b`).test(o)) ?? [];
    if (hits.length === 1) set('chip', hits[0]);
  }
  const android = /Android (\d+)/.exec(device)?.[1];
  if (android) set('android', option(data, 'android', (o) => o === `Android ${android}` || o.startsWith(`Android ${android} `)));
  const kind = (h.driver_kind ?? '').toLowerCase();
  const drv = (f.log_driver ?? '').toLowerCase();
  let driver: string | undefined;
  if (kind === 'system') driver = 'System driver';
  else if (/turnip/.test(drv) && /\bt\d{2}\b|purple/.test(drv)) driver = 'Turnip by Mr. Purple';
  else if (/turnip/.test(drv) && /gen ?8|\bv\d{2}\b/.test(drv)) driver = 'Turnip Gen8 by StevenMXZ';
  else if (/turnip|mesa/.test(drv)) driver = 'Another Turnip';
  else if (/panvk/.test(drv)) driver = 'PanVK';
  else if (/radv/.test(drv)) driver = 'RADV';
  else if (kind.startsWith('custom')) driver = 'Another custom driver';
  set('driver', driver ? option(data, 'driver', (o) => o.startsWith(driver!)) : undefined);
  return q;
}

/**
 * Query parameters for the Game problem form. GitHub fills only text fields from a URL (title, input and textarea ids),
 * so the title, Model and Driver name are filled, and the dropdown picks go into "Anything else" for the reporter to choose.
 */
export function prefill(data: Data, f: Fields, h: Record<string, string>, result: string): Record<string, string> {
  const q: Record<string, string> = {};
  const tid = f.title_id ?? '';
  const game = data.games[tid];
  const display = f.game_build != null ? game?.builds[String(f.game_build)] : undefined;
  const name = game ? `${game.name}${display ? ` ${display}` : ''}` : h.game ?? '';
  if (name) q.title = `${name}: ${result}`;
  const model = (h.device ?? '').split(',')[0].trim();
  if (model) q.model = model;
  if (f.log_driver && f.log_driver !== 'system') q.driver_version = f.log_driver;
  const p = picks(data, f, h);
  const lines = Object.entries(p).map(([id, v]) => `- ${data.labels[id] ?? id}: ${v}`);
  if (lines.length) q.extra = ['From the log (unofficial Log Doctor); the dropdowns above to pick:', ...lines].join('\n');
  return q;
}

// ---------------------------------------------------------------- the page

export function start(): void {
  const data: Data = JSON.parse($('#doctor-data').textContent!);
  const S: Record<string, string> = JSON.parse($('#doctor-strings').textContent!);
  const box = $<HTMLElement>('#doctor');
  const statusEl = $<HTMLElement>('[data-status]', box);
  const errorEl = $<HTMLElement>('[data-error]', box);
  const out = $<HTMLElement>('[data-out]', box);
  const status = (s: string) => { statusEl.textContent = s; };
  const ready = boot(data, status, S);
  ready.then(() => status(S['doctor.status.ready']), (e) => status(fill(S['doctor.status.failed'], { error: String(e?.message ?? e) })));

  const fail = (msg: string) => { out.hidden = true; errorEl.hidden = false; errorEl.textContent = msg; status(S['doctor.status.ready']); };

  async function handle(file: File) {
    try { await read(file); } catch (e) { fail(fill(S['doctor.cannot'], { error: String((e as Error)?.message ?? e) })); }
  }

  async function read(file: File) {
    errorEl.hidden = true;
    if (file.size > MAX_LOG) { fail(S['doctor.cannot.too_big']); return; }
    const py = await ready;
    status(fill(S['doctor.status.reading'], { name: file.name }));
    const name = file.name.replace(/[^\w.-]/g, '_') || 'log';
    const path = `/work/${name}`;
    py.FS.mkdirTree('/work');
    py.FS.writeFile(path, new Uint8Array(await file.arrayBuffer()));
    let o: Out;
    try { o = JSON.parse(py.globals.get('site_digest')(path)); } finally { py.FS.unlink(path); }
    status(S['doctor.status.ready']);
    if (o.text_rc !== 0) { fail(fill(S['doctor.cannot'], { error: o.text_err || o.json_err || String(o.text_rc) })); return; }
    show(o);
  }

  function show(o: Out) {
    const f = o.fields && !o.fields.failed ? o.fields : {};
    const h = o.header ?? {};
    const tid = f.title_id ?? '';
    const game = data.games[tid];
    const display = f.game_build != null ? game?.builds[String(f.game_build)] : undefined;
    // a log the digest read but could not place (no game line) shows as Unclear, not as "No log"
    const result = o.result && o.result !== 'No log' ? o.result : 'Unclear';
    const why = (r: string) => (reasonOf(r) ? `: ${S[`reason.${reasonOf(r)}`] ?? reasonOf(r)}` : '');
    const set = (k: string, v: string) => { $<HTMLElement>(`[data-f="${k}"]`, out).textContent = v || '–'; };
    set('game', game ? `${game.name} ${display ?? `v${f.game_build ?? '?'}`} (${tid})` : h.game ?? tid);
    set('result', S[`result.${classOf(result)}`] + why(result));
    set('verdict', f.verdict ?? '');
    set('error', f.error ?? '');
    set('fps', f.fps_median != null ? String(f.fps_median) : '');
    set('driver', f.log_driver ?? '');
    set('app', f.log_app_version ?? '');
    $<HTMLElement>('[data-text]', out).textContent = o.text;

    const cls = classOf(result);
    const known = data.reports
      .filter((r) => r.title_id === tid && ((f.error && f.error !== 'unknown' && r.error === f.error) || r.cls === cls))
      .filter((r, i, all) => all.findIndex((x) => x.issue === r.issue) === i)     // an issue with several matching run logs once
      .sort((a, b) => Number(b.state === 'open') - Number(a.state === 'open') || b.issue - a.issue)
      .slice(0, 20);
    const ul = $<HTMLUListElement>('[data-known]', out);
    ul.replaceChildren(...(known.length ? known.map((r) => {
      const li = document.createElement('li');
      const a = Object.assign(document.createElement('a'), { href: r.url, textContent: `#${r.issue} ${r.title}` });
      li.append(a, ` (${S[`state.${r.state}`]}; ${S[`result.${r.cls}`]}${why(r.result)}${r.error ? `; ${r.error}` : ''})`);
      return li;
    }) : [Object.assign(document.createElement('li'), { textContent: S['doctor.known.none'] })]));

    const q = new URLSearchParams({ template: '1_game_problem.yml', ...prefill(data, f, h, result) });
    $<HTMLAnchorElement>('[data-report]', out).href = `${ISSUE_FORM}?${q}`;
    out.hidden = false;
  }

  const input = $<HTMLInputElement>('[data-file]', box);
  input.addEventListener('change', () => { if (input.files?.[0]) handle(input.files[0]); });
  const drop = $<HTMLElement>('[data-drop]', box);
  drop.addEventListener('dragover', (e) => { e.preventDefault(); drop.classList.add('over'); });
  drop.addEventListener('dragleave', () => drop.classList.remove('over'));
  drop.addEventListener('drop', (e) => {
    e.preventDefault(); drop.classList.remove('over');
    const f = e.dataTransfer?.files?.[0];
    if (f) handle(f);
  });
  const copy = $<HTMLButtonElement>('[data-copy]', box);
  copy.addEventListener('click', async () => {
    await navigator.clipboard.writeText($<HTMLElement>('[data-text]', out).textContent ?? '');
    copy.textContent = S['doctor.copied'];
    setTimeout(() => { copy.textContent = S['doctor.copy']; }, 1500);
  });
}
