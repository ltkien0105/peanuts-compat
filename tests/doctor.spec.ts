// The Log Doctor in a real browser: the digest it shows is the Python command line's, line for line, and a dropped log makes no request.
// The log is written by the test (no real log is kept in the repository).
import { test, expect } from '@playwright/test';
import { spawnSync } from 'node:child_process';
import { mkdtempSync, writeFileSync } from 'node:fs';
import { tmpdir } from 'node:os';
import { join } from 'node:path';

const PYTHON = process.env.PYTHON ?? 'python';
const LOG = [
  '[nxlaunch] build peanuts-native-0.1.11 · test',
  '[nxlaunch] env DM_VK_DRIVER=system',
  "[nxlaunch] [readiness] 010055D009F78000: PASS; Adreno (TM) 740, Vulkan 1.3.0; driver Test driver, driver ID 8, version 0x1, the system's driver; RAM 16.0 GiB, Android SDK 33",
  '[nxlaunch] nxnative 0.1.11 (000000000000), host libnxhost.so; Fire Emblem: Three Houses 010055D009F78000 version 327680',
  '[nxlaunch] device AYN Thor, Android 13 (SDK 33), arm64-v8a; game x; pack y',
  '[dm] [RED] vk: depth resolve is not on Vulkan yet',
  '',
].join('\n');

test('digest in the browser equals the command line, with no request', async ({ page }) => {
  const dir = mkdtempSync(join(tmpdir(), 'doctor-'));
  const path = join(dir, '010055D009F78000-20261209-120000.log');
  writeFileSync(path, LOG);
  const cli = spawnSync(PYTHON, ['upstream/dm/tools/log_digest.py', path], { encoding: 'utf-8', env: { ...process.env, PYTHONIOENCODING: 'utf-8' } });
  expect(cli.status, cli.stderr).toBe(0);

  await page.goto('doctor/');
  await expect(page.locator('[data-status]')).toHaveText(/Ready/, { timeout: 180_000 });
  const requests: string[] = [];
  page.on('request', (r) => requests.push(r.url()));
  await page.setInputFiles('[data-file]', path);
  await expect(page.locator('[data-out]')).toBeVisible();

  const shown = (await page.locator('[data-text]').textContent()) ?? '';
  expect(shown.replace(/\r\n/g, '\n').trimEnd()).toBe(cli.stdout.replace(/\r\n/g, '\n').trimEnd());
  expect(requests).toEqual([]);
  await expect(page.locator('[data-f="game"]')).toHaveText('Fire Emblem: Three Houses 1.2.0 (010055D009F78000)');
  const link = new URL((await page.locator('[data-report]').getAttribute('href'))!);
  expect(link.searchParams.get('template')).toBe('1_game_problem.yml');
  // GitHub fills only text fields from a URL: the title and Model, with the dropdown picks written into "Anything else"
  expect(link.searchParams.get('title')).toMatch(/^Fire Emblem: Three Houses 1\.2\.0: /);
  expect(link.searchParams.get('model')).toBe('AYN Thor');
  const extra = link.searchParams.get('extra') ?? '';
  expect(extra).toContain('Game and version: Fire Emblem: Three Houses 1.2.0 (010055D009F78000)');
  expect(extra).toContain('Android version: Android 13');
  expect(extra).toContain('System driver');
  expect(link.searchParams.get('game')).toBeNull();
});

test('the Vietnamese page loads the doctor too', async ({ page }) => {
  await page.goto('vi/doctor/');
  await expect(page.locator('html')).toHaveAttribute('lang', 'vi');
  await expect(page.locator('[data-status]')).toHaveText(/Sẵn sàng/, { timeout: 180_000 });
});
