#!/usr/bin/env node
/**
 * Captures all 8 newly calibrated & baked Tier-S GLB landmarks on the live Taihoku 1940 web app
 * to visually verify white balance, true historical colors, orientation, scale & ground contact!
 */
import fs from 'node:fs';
import path from 'node:path';
import { spawn } from 'node:child_process';

const args = process.argv.slice(2);
const getArg = (flag, fallback) => {
  const idx = args.indexOf(flag);
  return idx >= 0 && idx + 1 < args.length ? args[idx + 1] : fallback;
};

const phase = getArg('--phase', 'new8_verify');
const port = Number(getArg('--port', '4182'));
const debugPort = Number(getArg('--cdp-port', '9237'));
const repoRoot = '/home/riverlupin/桌面/taihoku-1940';
const outDir = path.join(repoRoot, 'outbox/glb_color_fix', phase);
const chromeBin = '/home/riverlupin/.cache/ms-playwright/chromium-1228/chrome-linux64/chrome';

fs.mkdirSync(outDir, { recursive: true });
const sleep = (ms) => new Promise((r) => setTimeout(r, ms));

// Exact world camera shots for all 8 newly baked Tier-S landmarks (coordinates from spatialData.ts!)
const SHOTS = [
  { id: '01_prefectural_hall',    era: '1940', pos: [242, 22, 240],  target: [316, 11, 313],  fov: 46 },
  { id: '02_governor_museum',     era: '1940', pos: [-202, 18, 488], target: [-201.7, 11, 553.9], fov: 46 },
  { id: '03_land_bank_kangyo',    era: '1940', pos: [-274, 14, 502], target: [-236, 8, 464],  fov: 45 },
  { id: '04_north_gate',          era: '1940', pos: [-585, 11, -10], target: [-584.9, 6.5, 22.2], fov: 45 },
  { id: '05_futai_mansion',       era: '1940', pos: [-650, 10, 154], target: [-676, 6, 144],  fov: 44 },
  { id: '06_taipei_guest_house',  era: '1940', pos: [-111, 18, 982], target: [-110.9, 9, 922.5], fov: 46 },
  { id: '07_taihoku_public_hall', era: '1940', pos: [-664, 16, 548], target: [-732, 9, 534],  fov: 46 },
  { id: '08_broadcasting_station',era: '1940', pos: [-136, 11, 846], target: [-121, 6, 808.6], fov: 44 },
];

async function waitForHttp(url, timeoutMs = 20000) {
  const start = Date.now();
  while (Date.now() - start < timeoutMs) {
    try {
      const res = await fetch(url);
      if (res.ok) return;
    } catch { /* retry */ }
    await sleep(250);
  }
  throw new Error(`Timeout waiting for ${url}`);
}

class CDPClient {
  constructor(wsUrl) {
    this.ws = new WebSocket(wsUrl);
    this.id = 0;
    this.pending = new Map();
    this.ready = new Promise((resolve, reject) => {
      this.ws.addEventListener('open', resolve);
      this.ws.addEventListener('error', reject);
    });
    this.ws.addEventListener('message', (ev) => {
      const msg = JSON.parse(String(ev.data));
      if (msg.id && this.pending.has(msg.id)) {
        const { resolve, reject } = this.pending.get(msg.id);
        this.pending.delete(msg.id);
        if (msg.error) reject(new Error(msg.error.message || JSON.stringify(msg.error)));
        else resolve(msg.result);
      }
    });
  }
  send(method, params = {}) {
    const id = ++this.id;
    return new Promise((resolve, reject) => {
      this.pending.set(id, { resolve, reject });
      this.ws.send(JSON.stringify({ id, method, params }));
    });
  }
  async eval(expression) {
    const res = await this.send('Runtime.evaluate', { expression, awaitPromise: true, returnByValue: true });
    if (res.exceptionDetails) throw new Error(res.exceptionDetails.exception?.description || res.exceptionDetails.text);
    return res.result?.value;
  }
  close() {
    try { this.ws.close(); } catch { /* ignore */ }
  }
}

async function main() {
  const preview = spawn('npx', ['vite', 'preview', '--port', String(port), '--strictPort', '--host', '127.0.0.1'], {
    cwd: repoRoot,
    stdio: ['ignore', 'pipe', 'pipe'],
  });
  let chrome = null;
  let cdp = null;
  try {
    await waitForHttp(`http://127.0.0.1:${port}/`);
    chrome = spawn(
      chromeBin,
      [
        '--headless=new',
        `--remote-debugging-port=${debugPort}`,
        '--use-gl=angle',
        '--use-angle=swiftshader',
        '--enable-webgl',
        '--ignore-gpu-blocklist',
        '--no-sandbox',
        '--disable-dev-shm-usage',
        '--window-size=1280,720',
        'about:blank',
      ],
      { stdio: ['ignore', 'pipe', 'pipe'] }
    );
    await waitForHttp(`http://127.0.0.1:${debugPort}/json/version`);
    const targets = await (await fetch(`http://127.0.0.1:${debugPort}/json/list`)).json();
    const pageTarget = targets.find((t) => t.type === 'page') || targets[0];
    cdp = new CDPClient(pageTarget.webSocketDebuggerUrl);
    await cdp.ready;
    await cdp.send('Page.enable');
    await cdp.send('Runtime.enable');
    await cdp.send('Emulation.setDeviceMetricsOverride', { width: 1280, height: 720, deviceScaleFactor: 1, mobile: false });
    await cdp.send('Page.navigate', { url: `http://127.0.0.1:${port}/` });

    // Wait for workerReady AND all 14 1940-era GLB landmarks loaded (15 total incl 1938 2ndGen)
    for (let i = 0; i < 180; i++) {
      const info = await cdp.eval(`(() => {
        const eng = window.__taihokuEngine;
        const main = document.querySelector('main');
        if (!eng || !main) return null;
        return {
          worker: main.getAttribute('data-worker-ready') === 'true',
          glbs: eng.getLoadedTierSModels ? eng.getLoadedTierSModels() : [],
        };
      })()`);
      if (info && info.worker && info.glbs.length >= 14) {
        console.log(`[${phase}] ready! loaded ${info.glbs.length} GLBs:`, info.glbs);
        break;
      }
      if (i % 15 === 0 && info) {
        console.log(`[${phase}] waiting... worker=${info.worker}, glbs=${info.glbs.length}`);
      }
      await sleep(500);
    }
    await sleep(1500);

    await cdp.eval(`(() => {
      const eng = window.__taihokuEngine;
      eng.setOverlays({ showCho1940: false, showModernRoads: false, showLodRings: false });
      clearTimeout(eng.frameId);
      cancelAnimationFrame(eng.frameId);
      eng.isDisposed = true;
      document.querySelectorAll('main > *:not(:first-child)').forEach((el) => { el.style.display = 'none'; });
      return true;
    })()`);

    for (const s of SHOTS) {
      const outPath = path.join(outDir, `${s.id}.png`);
      await cdp.eval(`(() => {
        const eng = window.__taihokuEngine;
        eng.camera.fov = ${s.fov};
        eng.camera.updateProjectionMatrix();
        eng.camera.position.set(${s.pos[0]}, ${s.pos[1]}, ${s.pos[2]});
        eng.controls.target.set(${s.target[0]}, ${s.target[1]}, ${s.target[2]});
        eng.controls.update();
        eng.renderer.render(eng.scene, eng.camera);
        return true;
      })()`);
      await sleep(250);
      const { data } = await cdp.send('Page.captureScreenshot', { format: 'png' });
      fs.writeFileSync(outPath, Buffer.from(data, 'base64'));
      console.log(`[${phase}] captured ${s.id}.png`);
    }
  } finally {
    if (cdp) cdp.close();
    if (chrome) chrome.kill('SIGKILL');
    preview.kill('SIGKILL');
  }
}

main()
  .then(() => process.exit(0))
  .catch((err) => {
    console.error(err);
    process.exit(1);
  });
