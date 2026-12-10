/** Build-time data: upstream's game catalog and the harvested reports (tools/harvest.py). */
import catalog from '../../upstream/peanuts/games.json';
import reportsFile from '../../data/reports.json';
import { readFileSync, existsSync } from 'node:fs';
import { join } from 'node:path';
import { classOf, reasonOf, type ResultClass } from './result';

export const UPSTREAM = 'https://github.com/igawa6/peanuts-native';

export interface Build { version: string; number: number; display: string }
export interface Game {
  title_id: string; name: string; builds: Build[]; companion: boolean; since?: string; note?: string;
}
export interface Report {
  issue: number; url: string; state: 'open' | 'closed'; labels: string[]; created: string; updated: string; title: string;
  title_id: string; game_version: string; app_version: string; device: string; model: string; chip: string; ram: string; android: string;
  driver: string; driver_version: string; kind: string[]; logs: number; title_from_log: boolean;
  log_driver: string; log_app_version: string; verdict: string; error: string; fps_median: number | null; result: string;
  /** this run log's place among the issue's run logs (1-based), and how many there are */
  run: number; runs: number;
  /** driver names the reporter wrote in comments: a hint, not a result */
  driver_mentions: string[];
  /** log_digest's stage the log reached (8: the game's frame loop) */
  stage: number | null;
}

export const games: Game[] = (catalog.games as Game[]).slice().sort((a, b) => a.name.localeCompare(b.name));
export const reports: Report[] = reportsFile.records as Report[];
export const generated: string = reportsFile.generated;
export const upstreamCommit: string = reportsFile.upstream_commit;
export const gameById = new Map(games.map((g) => [g.title_id, g]));

export type { ResultClass };
export type DriverKind = 'system' | 'turnip' | 'panvk' | 'radv' | 'other' | 'unknown';

export const resultClass = (r: Report): ResultClass => classOf(r.result);
export const failReason = (r: Report): string => reasonOf(r.result);

/** The kind of GPU driver: the log's word first (what was really loaded), else the form's pick. */
export function driverKind(r: Report): DriverKind {
  const text = (r.log_driver || r.driver).toLowerCase();
  if (!text) return 'unknown';
  if (text === 'system' || text.startsWith('system driver')) return 'system';
  if (text.includes('turnip') || /\bt\d{2}\b/.test(text)) return 'turnip';
  if (text.includes('panvk')) return 'panvk';
  if (text.includes('radv')) return 'radv';
  if (text.startsWith("i don't know")) return 'unknown';
  return 'other';
}

/** The driver the result belongs to: the one the log loaded, else what the form says. */
export function driverName(r: Report): string {
  return r.log_driver || r.driver_version || r.driver;
}

const STOP = /^(driver|drivers|turnip|adreno|mesa|custom|another|other|the|by|for|example|numbers|and|vulkan|android)$/;
const words = (s: string) => s.toLowerCase().split(/[^a-z0-9]+/).filter((w) => w.length > 1 && !STOP.test(w));

/** The form's driver when the log loaded another one (the reporter changed driver), else ''. */
export function formDriverIfOther(r: Report): string {
  if (!r.log_driver) return '';
  const form = r.driver_version || r.driver;
  if (!form || /^i don.t know/i.test(form)) return '';
  const formSystem = /^system\b/i.test(r.driver) && !r.driver_version;
  if ((r.log_driver === 'system') !== formSystem) return form;
  if (formSystem || !r.driver_version) return '';      // the same, or only a dropdown's family to compare with: not told apart
  const w = words(r.driver_version);
  const log = r.log_driver.toLowerCase();
  return !w.length || w.some((x) => log.includes(x)) ? '' : form;
}

const FRAME_LOOP = 8;

/** Where a failed run stopped: before the game drew (at start) or in its frame loop (while playing); '' when it did not fail. */
export function failedWhen(r: Report): 'start' | 'play' | '' {
  if (resultClass(r) !== 'fails' || r.stage == null) return '';
  return r.stage < FRAME_LOOP ? 'start' : 'play';
}

const key = (r: Report) => `${r.issue}|${r.log_driver}`;
const mixed = new Set<string>();
{
  const seen = new Map<string, Set<string>>();
  for (const r of reportsFile.records as Report[]) {
    if (!r.log_driver) continue;
    const c = classOf(r.result);
    const s = seen.get(key(r)) ?? new Set<string>();
    s.add(c === 'slow' ? 'runs' : c);
    seen.set(key(r), s);
    if (s.has('fails') && s.has('runs')) mixed.add(key(r));
  }
}

/** The same issue and driver has both a failed and a running log: the problem comes and goes. */
export const flaky = (r: Report): boolean => mixed.has(key(r));

/** How many issues the rows come from: an issue with several run logs is one report. */
export const issueCount = (rs: Report[]): number => new Set(rs.map((r) => r.issue)).size;

/** A model name grouped loosely: case and spacing do not split a device in two. */
export function modelKey(r: Report): string {
  return (r.model || r.device || '?').trim().replace(/\s+/g, ' ').toLowerCase();
}

export interface Summary { reports: number; withLog: number; runs: number; bestFps: number | null; open: number }

function summarise(rs: Report[]): Summary {
  const withLog = rs.filter((r) => resultClass(r) !== 'nolog');
  const running = withLog.filter((r) => ['runs', 'slow'].includes(resultClass(r)));
  const fps = running.map((r) => r.fps_median).filter((x): x is number => x !== null);
  return { reports: issueCount(rs), withLog: withLog.length, runs: running.length, bestFps: fps.length ? Math.max(...fps) : null,
           open: rs.filter((r) => r.state === 'open').length };
}

const byGame = new Map<string, Report[]>();
for (const r of reports) byGame.set(r.title_id, [...(byGame.get(r.title_id) ?? []), r]);

/** A game's reports, newest first. */
export function reportsFor(titleId: string): Report[] {
  return (byGame.get(titleId) ?? []).slice().sort((a, b) => b.issue - a.issue || a.run - b.run);
}

export function summaryFor(titleId: string): Summary {
  return summarise(byGame.get(titleId) ?? []);
}

/** The game's name, or its title ID when the catalog does not list it. */
export function gameName(titleId: string): string {
  return gameById.get(titleId)?.name ?? (titleId || '?');
}

/** Upstream note sections (## headings) the game page links to, when the note has them. */
export function noteSections(titleId: string): { heading: string; url: string }[] {
  const path = join(process.cwd(), 'upstream/dm/games', titleId, 'README.md');
  if (!existsSync(path)) return [];
  const headings = readFileSync(path, 'utf-8').split('\n').filter((l) => l.startsWith('## ')).map((l) => l.slice(3).trim());
  return ['Frame rate', 'Open'].filter((h) => headings.includes(h)).map((heading) => ({
    heading,
    url: `${UPSTREAM}/blob/main/dm/games/${titleId}/README.md#${heading.toLowerCase().replace(/[^a-z0-9 -]/g, '').replace(/ /g, '-')}`,
  }));
}

/** Distinct values, most common first, for a filter's options. */
export function distinct(rs: Report[], f: (r: Report) => string): string[] {
  const n = new Map<string, number>();
  for (const r of rs) { const v = f(r); if (v) n.set(v, (n.get(v) ?? 0) + 1); }
  return [...n.entries()].sort((a, b) => b[1] - a[1] || a[0].localeCompare(b[0])).map(([v]) => v);
}
