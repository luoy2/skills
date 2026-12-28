// Called by publish_report.py with a fresh table in a directory without the source films.
'use strict';
const fs = require('node:fs');
const assert = require('node:assert/strict');
const {pathToFileURL} = require('node:url');

async function check() {
  const {rows, browser: executablePath} = JSON.parse(fs.readFileSync(0, 'utf8'));
  const {chromium} = require(require.resolve('playwright-core', {paths: [process.cwd(), __dirname]}));
  const browser = await chromium.launch({
    headless: true, ...(executablePath ? {executablePath} : {channel: 'chrome'}),
    args: ['--disable-sync', '--disable-background-networking', '--mute-audio']
  });
  try {
    const page = await browser.newPage({
      viewport: {width: 1440, height: 960}, offline: true, serviceWorkers: 'block',
      colorScheme: 'dark', reducedMotion: 'reduce'
    });
    page.setDefaultTimeout(8000);
    const errors = [];
    page.on('pageerror', e => errors.push(e.message));
    await page.route(/^https?:/i, r => r.abort());
    // Measure the blob handed to the player, independent of the embedded ID.
    await page.addInitScript(() => {
      const make = URL.createObjectURL.bind(URL);
      const release = URL.revokeObjectURL.bind(URL);
      window.movieHashes = new Map();
      URL.createObjectURL = blob => {
        const id = make(blob);
        if (blob.type === 'video/mp4') {
          window.movieHashes.set(id, blob.arrayBuffer().then(bytes =>
            crypto.subtle.digest('SHA-256', bytes)).then(hash =>
              Array.from(new Uint8Array(hash), n => n.toString(16).padStart(2, '0')).join('')));
        }
        return id;
      };
      URL.revokeObjectURL = id => { window.movieHashes.delete(id); release(id); };
    });
    await page.goto(pathToFileURL(process.argv[2]).href);
    assert.equal(await page.locator('html').getAttribute('data-theme'), 'light');
    assert.equal(await page.evaluate(() => getComputedStyle(document.documentElement).colorScheme), 'light');
    const entries = page.locator('#rows tr.entry');
    const ids = await entries.evaluateAll(list => list.map(e => e.dataset.id));
    assert.deepEqual(ids, rows.map(row => row.key));
    if (!rows.length) assert(await page.locator('#empty').isVisible());
    const played = [];
    async function play(i) {
      const {key, clip_sha256, duration, focus} = rows[i];
      await entries.nth(i).locator('button.play').click();
      await page.waitForFunction(id => {
        const v = document.getElementById('film');
        return document.querySelector('tr.current')?.dataset.id === id &&
          v && !v.error && v.readyState >= 2 && v.videoWidth && v.currentTime > 0 &&
          (!v.paused || v.ended) && v.getVideoPlaybackQuality().totalVideoFrames > 0;
      }, key);
      const film = page.locator('#film');
      assert(await film.isVisible(), key);
      const playback = await film.evaluate(async v => ({
        sha: await window.movieHashes.get(v.currentSrc), duration: v.duration
      }));
      assert.equal(playback.sha, clip_sha256, 'Wrong clip at ' + key);
      assert(Math.abs(playback.duration - duration) < 0.26, 'Duration at ' + key);
      assert.equal(await page.locator('#whole').isVisible(), false);
      await page.locator('#freeze').click();
      await page.waitForFunction(time => {
        const v = document.getElementById('film');
        return v.paused && !v.seeking && !v.error && v.readyState >= 2 &&
          Math.abs(v.currentTime - Math.min(time, v.duration - .04)) < .12;
      }, focus);
      assert.equal(await page.locator('#error').isVisible(), false);
    }
    for (const [i, row] of rows.entries()) {
      try { await play(i); }
      catch (e) { throw new Error('Cannot verify row ' + row.key + ': ' + e.message); }
      played.push(row.key);
    }
    await page.keyboard.press('Escape');
    await page.setViewportSize({width: 390, height: 844});
    const tabs = page.locator('#statuses button');
    assert(await tabs.evaluateAll(list => list.every(t => t.scrollWidth <= t.clientWidth + 1)),
      'Source labels overlap on a phone');
    if (rows.length) await play(0);
    assert(await page.evaluate(() => document.documentElement.scrollWidth <= innerWidth + 1),
      'Table overflows a phone viewport');
    assert.deepEqual(errors, []);
    process.stdout.write(JSON.stringify({browser: browser.version(), played}));
  } finally {
    await browser.close();
  }
}
check().catch(e => { console.error(String(e).slice(0, 500)); process.exitCode = 1; });
