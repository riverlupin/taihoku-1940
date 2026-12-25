#!/usr/bin/env node
/**
 * Deterministic same-camera A/B screenshot & performance capture driver for Taihoku 1940 v5.3.
 * Uses local pre-installed Chromium + native Node.js WebSocket CDP (zero npm dependencies).
 *
 * Usage:
 *   node scripts/capture_v53_ab.mjs --phase before --port 4173
 *   node scripts/capture_v53_ab.mjs --phase after --port 4173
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
const onlyId = getArg('--only', '');
const port = Number(getArg('--port', '4173'));
const debugPort = Number(getArg('--cdp-port', '9229'));
const repoRoot = '/home/riverlupin/桌面/taihoku-1940';
const runDir = path.join(repoRoot, 'outbox/street_v53/run_01_sakaemachi');
const outDir = path.join(runDir, phase);
const cameraSpecPath = path.join(runDir, 'ab_cameras.json');
const chromeBin = '/home/riverlupin/.cache/ms-playwright/chromium-1228/chrome-linux64/chrome';

fs.mkdirSync(outDir, { recursive: true });
const spec = JSON.parse(fs.readFileSync(cameraSpecPath, 'utf8'));

const sleep = (ms) => new Promise((r) => setTimeout(r, ms));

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
  throw new Error(`Timed out waiting for ${url}`);
}

class CDPClient {
  constructor(wsUrl) {
    this.ws = new WebSocket(wsUrl);
    this.id = 0;
    this.pending = new Map();
    this.consoleErrors = [];
    this.pageErrors = [];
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
      } else if (msg.method === 'Runtime.consoleAPICalled' && msg.params?.type === 'error') {
        const txt = (msg.params.args || []).map((a) => a.value ?? a.description ?? '').join(' ');
        this.consoleErrors.push(txt);
      } else if (msg.method === 'Runtime.exceptionThrown') {
        const desc = msg.params?.exceptionDetails?.exception?.description || msg.params?.exceptionDetails?.text || 'exception';
        this.pageErrors.push(desc);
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
    const res = await this.send('Runtime.evaluate', {
      expression,
      awaitPromise: true,
      returnByValue: true,
    });
    if (res.exceptionDetails) {
      throw new Error(`Eval error: ${res.exceptionDetails.exception?.description || res.exceptionDetails.text}`);
    }
    return res.result?.value;
  }

  close() {
    try {
      this.ws.close();
    } catch {
      // ignore
    }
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
        `--window-size=${spec.desktopViewport.width},${spec.desktopViewport.height}`,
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
    await cdp.send('Emulation.setDeviceMetricsOverride', {
      width: spec.desktopViewport.width,
      height: spec.desktopViewport.height,
      deviceScaleFactor: 1,
      mobile: false,
    });

    const tNavStart = Date.now();
    await cdp.send('Page.navigate', { url: `http://127.0.0.1:${port}/` });

    // Wait for engine + workerReady
    let readyInfo = null;
    for (let i = 0; i < 80; i++) {
      readyInfo = await cdp.eval(`(() => {
        const eng = window.__taihokuEngine;
        const main = document.querySelector('main');
        if (!eng || !main) return null;
        return {
          workerReady: main.getAttribute('data-worker-ready') === 'true',
          isSoftwareGl: Boolean(eng.isSoftwareGl),
          loadedTierS: typeof eng.getLoadedTierSModels === 'function' ? eng.getLoadedTierSModels() : [],
          glRenderer: (() => {
            try {
              const gl = eng.renderer.getContext();
              const ext = gl.getExtension('WEBGL_debug_renderer_info');
              return ext ? String(gl.getParameter(ext.UNMASKED_RENDERER_WEBGL)) : String(gl.getParameter(gl.RENDERER));
            } catch { return 'unknown'; }
          })(),
        };
      })()`);
      if (readyInfo && readyInfo.workerReady) break;
      await sleep(300);
    }
    const loadTimeMs = Date.now() - tNavStart;
    // Allow photo textures & Tier S GLBs to settle cleanly
    await sleep(3200);

    // Hide floating HUD overlays & pause background Software-GL tick loop so deterministic captures finish fast
    await cdp.eval(`(() => {
      const eng = window.__taihokuEngine;
      eng.setOverlays({ showCho1940: false, showModernRoads: false, showLodRings: false });
      eng.setEra('${spec.era}');
      clearTimeout(eng.frameId);
      cancelAnimationFrame(eng.frameId);
      eng.isDisposed = true; // halts auto-rescheduling inside tick while keeping renderer/scene intact
      document.querySelectorAll('main > *:not(:first-child)').forEach((el) => {
        el.style.display = 'none';
      });
      return true;
    })()`);

    const metrics = {
      phase,
      capturedAt: new Date().toISOString(),
      loadTimeMs,
      readyInfo,
      shots: [],
      mobileShot: null,
      consoleErrors: [],
      pageErrors: [],
    };

    for (const cam of spec.cameras) {
      if (onlyId && cam.id !== onlyId) continue;
      const perf = await cdp.eval(`(async () => {
        const eng = window.__taihokuEngine;
        eng.setLighting('${cam.lighting}');
        eng.flight = null;
        eng.controls.minDistance = 0.4;
        eng.controls.maxPolarAngle = Math.PI * 0.62;
        eng.camera.fov = ${cam.fov};
        eng.camera.near = 0.35;
        eng.camera.updateProjectionMatrix();
        eng.camera.position.set(${cam.pos[0]}, ${cam.pos[1]}, ${cam.pos[2]});
        eng.controls.target.set(${cam.target[0]}, ${cam.target[1]}, ${cam.target[2]});
        eng.controls.update();

        // Warm-up 1 frame + time 2 frames synchronously
        eng.renderer.render(eng.scene, eng.camera);
        const times = [];
        for (let f = 0; f < 2; f++) {
          const t0 = performance.now();
          eng.renderer.render(eng.scene, eng.camera);
          times.push(performance.now() - t0);
        }
        const info = eng.renderer.info.render;
        const mem = eng.renderer.info.memory;
        return {
          avgRenderMs: Math.round((times.reduce((a, b) => a + b, 0) / times.length) * 100) / 100,
          calls: info.calls,
          triangles: info.triangles,
          geometries: mem.geometries,
          textures: mem.textures,
          loadedTierS: eng.getLoadedTierSModels ? eng.getLoadedTierSModels() : [],
        };
      })()`);

      await sleep(180);
      const shot = await cdp.send('Page.captureScreenshot', { format: 'png' });
      const outPath = path.join(outDir, `${cam.id}.png`);
      fs.writeFileSync(outPath, Buffer.from(shot.data, 'base64'));
      metrics.shots.push({ id: cam.id, label: cam.label, lighting: cam.lighting, path: outPath, ...perf });
      console.log(`[${phase}] captured ${cam.id}.png | calls=${perf.calls} tris=${perf.triangles} avgRenderMs=${perf.avgRenderMs}`);
    }

    // Mobile viewport check (390x844, camera 01) — skipped when --only targets a single desktop shot
    if (!onlyId) {
    await cdp.send('Emulation.setDeviceMetricsOverride', {
      width: spec.mobileViewport.width,
      height: spec.mobileViewport.height,
      deviceScaleFactor: 2,
      mobile: true,
    });
    await sleep(300);
    const cam0 = spec.cameras[0];
    const mobPerf = await cdp.eval(`(() => {
      const eng = window.__taihokuEngine;
      eng.camera.aspect = ${spec.mobileViewport.width} / ${spec.mobileViewport.height};
      eng.camera.fov = 58;
      eng.camera.updateProjectionMatrix();
      eng.renderer.setSize(${spec.mobileViewport.width}, ${spec.mobileViewport.height});
      eng.setLighting('${cam0.lighting}');
      eng.camera.position.set(${cam0.pos[0]}, ${cam0.pos[1]}, ${cam0.pos[2]});
      eng.controls.target.set(${cam0.target[0]}, ${cam0.target[1]}, ${cam0.target[2]});
      eng.controls.update();
      const t0 = performance.now();
      eng.renderer.render(eng.scene, eng.camera);
      const renderMs = Math.round((performance.now() - t0) * 100) / 100;
      return {
        renderMs,
        calls: eng.renderer.info.render.calls,
        triangles: eng.renderer.info.render.triangles,
      };
    })()`);
    await sleep(180);
    const mobShot = await cdp.send('Page.captureScreenshot', { format: 'png' });
    const mobPath = path.join(outDir, '09_mobile_390x844_sakaemachi.png');
    fs.writeFileSync(mobPath, Buffer.from(mobShot.data, 'base64'));
    metrics.mobileShot = { path: mobPath, ...mobPerf };
    }
    metrics.consoleErrors = cdp.consoleErrors;
    metrics.pageErrors = cdp.pageErrors;

    if (!onlyId) {
      fs.writeFileSync(path.join(outDir, 'metrics.json'), JSON.stringify(metrics, null, 2));
    }
    console.log(`[${phase}] DONE! consoleErrors=${cdp.consoleErrors.length}, pageErrors=${cdp.pageErrors.length}`);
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
