// Browser end-to-end test: drives the real site in headless Chrome, through the same
// HTTPS origin players use. Two players race (one on a phone-sized screen, joining by
// invite link), a third watches, one reloads mid-race. See README.md.
//
//   E2E_BASE_URL  site to test (default https://localhost:8443; self-signed certs accepted)
//   CHROME_PATH   Chrome / Chromium / Edge executable (default: the usual install paths)
//   E2E_BANK      bank file with the problems' reference solutions
//                 (default ../../bank-seed/starter-bank.json)
//   E2E_SHOTS     screenshot folder (default ./shots)
//   E2E_HEADFUL=1 show the browser windows
import { existsSync, mkdirSync, readFileSync } from 'node:fs';
import path from 'node:path';
import { fileURLToPath } from 'node:url';
import puppeteer from 'puppeteer-core';

const here = path.dirname(fileURLToPath(import.meta.url));
const BASE = (process.env.E2E_BASE_URL ?? 'https://localhost:8443').replace(/\/+$/, '');
const BANK = process.env.E2E_BANK ?? path.join(here, '../../bank-seed/starter-bank.json');
const SHOTS = process.env.E2E_SHOTS ?? path.join(here, 'shots');
const JUDGE_TIMEOUT = 60_000;
const SUBMIT_COOLDOWN_MS = 3000; // game server default
mkdirSync(SHOTS, { recursive: true });

const t0 = Date.now();
const log = (...a) => console.log(`+${((Date.now() - t0) / 1000).toFixed(1)}s`, ...a);
const suffix = Math.random().toString(36).slice(2, 6);

// The player's solution for each problem is the bank's own reference program, so this
// file never goes out of date when problems change. A race on a problem that isn't in
// the bank file (a generated one) can't be solved by the test and fails clearly.
const SOLUTIONS = new Map(
  JSON.parse(readFileSync(BANK, 'utf8')).problems.map((p) => [p.title, p.programs.find((g) => g.kind === 'reference')?.source]),
);
// Prints a negative number: wrong for every starter problem, but runs fine.
const WRONG = 'print(-1)\n';
// "Select all" is Cmd+A on macOS and Ctrl+A everywhere else (Chrome follows the OS).
const SELECT_ALL_KEY = process.platform === 'darwin' ? 'Meta' : 'Control';

function findChrome() {
  if (process.env.CHROME_PATH) return process.env.CHROME_PATH;
  const candidates = [
    'C:/Program Files/Google/Chrome/Application/chrome.exe',
    'C:/Program Files (x86)/Google/Chrome/Application/chrome.exe',
    'C:/Program Files (x86)/Microsoft/Edge/Application/msedge.exe',
    '/Applications/Google Chrome.app/Contents/MacOS/Google Chrome',
    '/Applications/Chromium.app/Contents/MacOS/Chromium',
    '/usr/bin/google-chrome',
    '/usr/bin/google-chrome-stable',
    '/usr/bin/chromium',
    '/usr/bin/chromium-browser',
  ];
  const found = candidates.find((c) => existsSync(c));
  if (!found) throw new Error('no Chrome found: set CHROME_PATH to a Chrome, Chromium or Edge executable');
  return found;
}

const browser = await puppeteer.launch({
  executablePath: findChrome(),
  headless: process.env.E2E_HEADFUL !== '1',
  // The local stack uses a self-signed certificate.
  acceptInsecureCerts: true,
  args: ['--no-first-run', '--no-default-browser-check', '--ignore-certificate-errors'],
});

// Console errors fail the run, except the one the test causes on purpose: the browser
// logs the 401 of the deliberately wrong log-in.
const consoleProblems = [];
let expected401 = 0;
async function newPage(name, viewport = { width: 1280, height: 860 }) {
  const ctx = await browser.createBrowserContext();
  const page = await ctx.newPage();
  await page.setViewport(viewport);
  page.on('console', (m) => {
    if (!['error', 'warn', 'warning'].includes(m.type())) return;
    if (expected401 > 0 && m.text().includes('status of 401')) {
      expected401 -= 1;
      return;
    }
    consoleProblems.push(`[${name}] ${m.type()}: ${m.text()}`);
  });
  page.on('pageerror', (e) => consoleProblems.push(`[${name}] uncaught: ${e.message}`));
  return page;
}

const shot = (page, name) => page.screenshot({ path: path.join(SHOTS, `${name}.png`), fullPage: true });
async function waitText(page, needle, timeout = 20_000) {
  try {
    await page.waitForFunction((n) => document.body.innerText.includes(n), { timeout }, needle);
  } catch {
    await shot(page, `fail-${needle.replace(/\W+/g, '_').slice(0, 30)}`);
    throw new Error(`timed out waiting for "${needle}" on ${page.url()}`);
  }
}
async function waitPath(page, pathname, timeout = 15_000) {
  try {
    await page.waitForFunction((p) => location.pathname === p, { timeout }, pathname);
  } catch {
    await shot(page, `fail-path-${pathname.replace(/\W+/g, '_')}`);
    throw new Error(`expected to reach ${pathname}, still on ${page.url()}`);
  }
}
/** Clicks the enabled button or link with exactly this text, waiting for it to appear. */
async function click(page, label, timeout = 10_000) {
  const ok = await page
    .waitForFunction(
      (l) => {
        const el = [...document.querySelectorAll('button, a')].find((x) => x.textContent.trim() === l && !x.disabled);
        el?.click();
        return Boolean(el);
      },
      { timeout },
      label,
    )
    .then(
      () => true,
      () => false,
    );
  if (!ok) {
    await shot(page, `fail-click-${label.replace(/\W+/g, '_')}`);
    const buttons = await page.evaluate(() => [...document.querySelectorAll('button')].map((x) => `${x.textContent.trim()}${x.disabled ? ' (disabled)' : ''}`));
    throw new Error(`no enabled button or link "${label}" on ${page.url()}; buttons: ${buttons.join(' | ')}`);
  }
}
async function type(page, selector, value) {
  await page.click(selector, { clickCount: 3 });
  await page.keyboard.press('Backspace');
  await page.type(selector, value);
}
async function setCode(page, code) {
  await page.click('.cm-content');
  await page.keyboard.down(SELECT_ALL_KEY);
  await page.keyboard.press('a');
  await page.keyboard.up(SELECT_ALL_KEY);
  await page.evaluate((c) => document.execCommand('insertText', false, c), code);
}
async function signup(page, username) {
  await page.goto(`${BASE}/signup`);
  await type(page, '#email', `${username}@example.com`);
  await type(page, '#username', username);
  await type(page, '#password', 'correct-horse-1');
  await page.click('form button[type=submit]');
  await waitPath(page, '/home');
}
const lastLine = (code) => code.trim().split('\n').at(-1).trim();

let failed = false;
try {
  log(`testing ${BASE} with solutions from ${path.relative(process.cwd(), BANK)} (${SOLUTIONS.size} problems)`);

  // ------------------------------------------------------------ guests
  const a = await newPage('alice');
  const landing = await a.goto(BASE);
  if (!landing?.ok()) throw new Error(`${BASE} answered ${landing?.status()}`);
  await waitText(a, 'First to pass wins');
  await shot(a, '01-landing');
  log('landing page');

  await a.goto(`${BASE}/signup`);
  await type(a, '#email', 'not-an-email');
  await type(a, '#username', 'Bad Name');
  await type(a, '#password', 'short');
  await a.click('form button[type=submit]');
  await waitText(a, 'Enter a valid email.');
  await shot(a, '02-signup-errors');
  log('sign-up form errors shown before sending');

  await a.goto(`${BASE}/login`);
  await type(a, '#email', 'nobody@example.com');
  await type(a, '#password', 'wrong-password');
  expected401 += 1;
  await a.click('form button[type=submit]');
  await waitText(a, 'Wrong email or password.');
  log("server's log-in refusal shown");

  await a.goto(`${BASE}/room`);
  await waitPath(a, '/login');
  log('guest sent from /room to the log-in page');

  // ------------------------------------------------------------ the race
  const alice = `e2e_alice_${suffix}`;
  const bob = `e2e_bob_${suffix}`;
  const erin = `e2e_erin_${suffix}`;
  await signup(a, alice);
  await waitText(a, `Welcome back, ${alice}`);
  await shot(a, '03-home');
  log(`${alice} signed up`);

  await click(a, 'Create a room');
  await waitPath(a, '/room');
  await waitText(a, 'Waiting for players');
  const code = await a.$eval('[data-testid=room-code]', (el) => el.textContent.trim());
  log('room created:', code);

  const b = await newPage('bob', { width: 390, height: 844, isMobile: true, hasTouch: true });
  await signup(b, bob);
  await b.goto(`${BASE}/r/${code}`);
  await waitPath(b, '/room');
  await waitText(a, bob);
  await shot(a, '04-lobby');
  await shot(b, '04-lobby-mobile');
  log(`${bob} joined with the invite link, on a phone-sized screen`);

  await click(a, "I'm ready");
  await click(b, "I'm ready");
  await waitText(a, 'Starting in', 5000)
    .then(() => shot(a, '05-countdown'))
    .catch(() => log('(countdown not captured)'));
  await a.waitForSelector('.cm-content', { timeout: 15_000 });
  await a.waitForFunction(() => !document.querySelector('[data-testid=problem-title]')?.textContent.includes('Loading'), { timeout: 15_000 });
  const title = await a.$eval('[data-testid=problem-title]', (el) => el.textContent.trim());
  const solution = SOLUTIONS.get(title);
  if (!solution) throw new Error(`the race picked "${title}", which isn't in ${BANK}: no solution to submit`);
  log(`race running on "${title}"`);

  const e = await newPage('erin');
  await signup(e, erin);
  await e.waitForSelector('#room-code', { timeout: 10_000 });
  await type(e, '#room-code', code);
  await click(e, 'Watch');
  await waitPath(e, '/room');
  await waitText(e, 'you are watching');
  log(`${erin} is watching`);

  await setCode(a, solution);
  await click(a, 'Run samples');
  await waitText(a, 'Samples pass', JUDGE_TIMEOUT);
  log('alice: Run passes the samples (sandboxed judge)');
  await setCode(a, WRONG);
  await click(a, 'Submit');
  await waitText(a, 'hidden tests passed', JUDGE_TIMEOUT);
  log('alice: wrong submission judged and rejected');
  await waitText(e, '1 try');
  log('erin: sees the attempt on the live board');
  await shot(a, '06-race-desktop');
  await shot(e, '06-race-spectator');

  await a.reload();
  await a.waitForSelector('.cm-content', { timeout: 15_000 });
  await waitText(a, 'hidden tests passed', 10_000);
  log('alice: after a reload, her submissions and the board came back');

  await setCode(b, solution);
  await click(b, 'Submit');
  await waitText(b, 'Solved in', JUDGE_TIMEOUT);
  await shot(b, '07-race-mobile-solved');
  const shown = await b.$eval('.cm-content', (el) => el.innerText);
  if (!shown.includes(lastLine(solution))) throw new Error(`the editor lost bob's solved code: ${shown.slice(0, 80)}`);
  await click(b, 'board');
  await shot(b, '07-race-mobile-board');
  log('bob: solved; his code stays in the (now read-only) editor');

  await new Promise((r) => setTimeout(r, SUBMIT_COOLDOWN_MS + 200));
  await setCode(a, solution);
  await click(a, 'Submit');
  await waitText(a, 'Final results', JUDGE_TIMEOUT);
  await shot(a, '08-results');
  await waitText(b, 'Final results', 10_000);
  await shot(b, '08-results-mobile');
  await waitText(e, 'Final results', 10_000);
  const placing = (await a.evaluate(() => document.body.innerText)).match(/Your placing\s+(\S+)/)?.[1];
  log(`race over for all three; alice placed ${placing}`);

  // ------------------------------------------------------------ avatars
  // A first finished race unlocks Hello World; the results page says so.
  await waitText(a, 'New avatar unlocked!');
  await waitText(b, 'New avatar unlocked!');
  await click(a, 'See your avatars');
  await waitPath(a, '/avatars');
  await click(a, 'Equip');
  await waitText(a, 'EQUIPPED');
  await shot(a, '08-avatars');
  log('alice: Hello World unlocked by the race, then equipped');

  // ------------------------------------------------------------ after the race
  await a.goto(`${BASE}/u/${alice}`);
  await waitText(a, 'Match history');
  await waitText(a, title);
  await shot(a, '09-profile');
  const matchHref = await a.$eval('a[href^="/matches/"]', (el) => el.getAttribute('href'));
  await a.goto(BASE + matchHref);
  await waitText(a, 'Shown because you raced');
  await shot(a, '10-match');
  await a.goto(`${BASE}/leaderboard`);
  await waitText(a, alice);
  // alice's row shows her equipped avatar.
  await a.waitForFunction(
    (name) => [...document.querySelectorAll('a')].some((l) => l.textContent === name && l.closest('li, tr')?.querySelector('img[src$="/hello_world.svg"]')),
    { timeout: 5000 },
    alice,
  );
  await shot(a, '11-leaderboard');
  await a.goto(`${BASE}/privacy`);
  await waitText(a, 'Privacy');
  await shot(a, '12-privacy');
  await a.goto(`${BASE}/terms`);
  await waitText(a, 'Terms');
  await a.goto(`${BASE}/home`);
  await waitText(a, 'Your recent races');
  await waitText(a, title);
  await shot(a, '13-home-after');
  await a.goto(`${BASE}/nowhere`);
  await waitText(a, "doesn't exist");
  log('profile, match detail, leaderboard, legal pages, 404');
} catch (err) {
  failed = true;
  console.log(`\nFAIL: ${err.message}`);
} finally {
  await browser.close();
}

if (consoleProblems.length > 0) {
  failed = true;
  console.log(`\nFAIL: ${consoleProblems.length} console error(s) or warning(s):\n${consoleProblems.join('\n')}`);
}
console.log(failed ? `\nRESULT: FAIL (screenshots in ${SHOTS})` : `\nRESULT: PASS in ${((Date.now() - t0) / 1000).toFixed(0)} s (screenshots in ${SHOTS})`);
process.exitCode = failed ? 1 : 0;
