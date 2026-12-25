#!/usr/bin/env node
/**
 * Captures all 7 imported Tier-S GLB landmarks on the live Taihoku 1940 web app
 * (plus composes a side-by-side contact sheet) for GLB Color Calibration QA!
 *
 * Usage:
 *   node scripts/capture_7_glbs.mjs --phase before --port 4180 --cdp-port 9235
 *   node scripts/capture_7_glbs.mjs --phase after  --port 4180 --cdp-port 9235
 */
import fs from 'node:fs';
import path from 'node:path';
import { spawn } from 'node:child_process';

const args = process.argv.slice(2);
const getArg = (flag, fallback) => {
  const idx = args.indexOf(flag);
  return idx >= 0 && idx + 1 < args.length ? args[idx + 1] : fallback;
};

const phase = getArg('--phase', 'before');
const port = Number(getArg('--port', '4180'));
const debugPort = Number(getArg('--cdp-port', '9235'));
const repoRoot = '/home/riverlupin/桌面/taihoku-1940';
const outDir = path.join(repoRoot, 'outbox/glb_color_fix', phase);
const chromeBin = '/home/riverlupin/.cache/ms-playwright/chromium-1228/chrome-linux64/chrome';

fs.mkdirSync(outDir, { recursive: true });
const sleep = (ms) => new Promise((r) => setTimeout(r, ms));

const SHOTS = [
  { id: '01_executive_yuan', era: '1940', pos: [305, 16, 224], target: [352, 9, 166], fov: 44 },
  { id: '02_osaka_shosen', era: '1940', pos: [-298, 13, 102], target: [-330, 10, 132], fov: 44 },
  { id: '03_railway_dept', era: '1940', pos: [-590, 17, -14], target: [-635, 9, -55], fov: 44 },
  { id: '04_station_3rdgen', era: '1940', pos: [-190, 14, 48], target: [-190, 8, -14], fov: 48 },
  { id: '05_station_2ndgen', era: '1938', pos: [-190, 14, 48], target: [-190, 8, -14], fov: 48 },
  { id: '06_railway_hotel', era: '1940', pos: [-192, 14, 212], target: [-140, 10, 181.5], fov: 44 },
  { id: '07_roundhouse_1940', era: '1940', pos: [92, 34, 14], target: [140, 5, 67], fov: 46 },
];

async function waitForHttp(url, timeoutMs = 20000) {
  const start = Date.now();
  while (Date.now() - start < timeoutMs) {
    try {
      const res = await fetch(url);
      if (res.ok) return;
    } catch {
      // retry
    }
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

    // Wait for workerReady AND all 6 unique GLB landmark IDs loaded
    for (let i = 0; i < 90; i++) {
      const info = await cdp.eval(`(() => {
        const eng = window.__taihokuEngine;
        const main = document.querySelector('main');
        if (!eng || !main) return null;
        return {
          worker: main.getAttribute('data-worker-ready') === 'true',
          glbs: eng.getLoadedTierSModels ? eng.getLoadedTierSModels() : [],
        };
      })()`);
      if (info && info.worker && info.glbs.length >= 6) {
        console.log(`[${phase}] ready! loaded GLBs:`, info.glbs);
        break;
      }
      await sleep(300);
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
      if (args.includes('--skip-existing') && fs.existsSync(outPath)) {
        console.log(`[${phase}] skipped existing ${s.id}.png`);
        continue;
      }
      await cdp.eval(`(() => {
        const eng = window.__taihokuEngine;
        eng.setEra('${s.era}');
        eng.setLighting('day');
        eng.flight = null;
        eng.camera.fov = ${s.fov};
        eng.camera.updateProjectionMatrix();
        eng.camera.position.set(${s.pos[0]}, ${s.pos[1]}, ${s.pos[2]});
        eng.controls.target.set(${s.target[0]}, ${s.target[1]}, ${s.target[2]});
        eng.controls.update();
        eng.renderer.render(eng.scene, eng.camera);
        return true;
      })()`);
      await sleep(140);
      const shot = await cdp.send('Page.captureScreenshot', { format: 'png' });
      fs.writeFileSync(outPath, Buffer.from(shot.data, 'base64'));
      console.log(`[${phase}] saved ${s.id}.png`);
    }
  } finally {
    if (cdp) cdp.close();
    if (chrome) chrome.kill('SIGKILL');
    preview.kill('SIGKILL');
  }
}

main()
  .then(() => process.exit(0))
  .catch((e) => {
    console.error(e);
    process.exit(1);
  });
