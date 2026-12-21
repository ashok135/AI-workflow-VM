import http from 'node:http';
import fs from 'node:fs';
import path from 'node:path';
import { createRequire } from 'node:module';
import { once } from 'node:events';

const ROOT = process.cwd();
const SHARED_DIR = '/data/workspace/video-editor';
const req = createRequire(
  fs.existsSync(path.join(ROOT, 'node_modules/playwright'))
    ? path.join(ROOT, 'package.json')
    : path.join(SHARED_DIR, 'package.json')
);
const { chromium } = req('playwright');

const HTML_FILE = process.argv[2] || 'scene_full.html';
const OUT_DIR = process.argv[3] || 'frames';
const TIMINGS_FILE = process.argv[4] || 'timings_full.json';
const FRAMES_DIR = path.join(ROOT, OUT_DIR);
const stream = OUT_DIR === '-';
const gpu = process.env.RENDER_REQUIRE_GPU === '1';
const log = stream ? console.error : console.log;
if (!stream) fs.mkdirSync(FRAMES_DIR, { recursive: true });

const timings = JSON.parse(fs.readFileSync(path.join(ROOT, TIMINGS_FILE), 'utf8'));
const WIDTH = Number(process.env.RENDER_WIDTH || timings.width || 720);
const HEIGHT = Number(process.env.RENDER_HEIGHT || timings.height || 1280);
const FPS = Number(process.env.RENDER_FPS || timings.fps || 24);
const totalFrames = Math.ceil(timings.duration * FPS);

const mimeTypes = {
  '.html': 'text/html',
  '.js': 'application/javascript',
  '.mjs': 'application/javascript',
  '.json': 'application/json',
  '.css': 'text/css',
  '.png': 'image/png',
  '.jpg': 'image/jpeg',
};

const server = http.createServer((reqHttp, res) => {
  const urlPath = (reqHttp.url || '/').split('?')[0].replace(/^\/+/, '');
  const relPath = urlPath === '' ? HTML_FILE : urlPath;
  let filePath = path.join(ROOT, relPath);
  if ((!fs.existsSync(filePath) || fs.statSync(filePath).isDirectory()) && relPath.startsWith('node_modules/')) {
    filePath = path.join(SHARED_DIR, relPath);
  }
  if (!fs.existsSync(filePath) || fs.statSync(filePath).isDirectory()) {
    res.writeHead(404);
    res.end('Not found');
    return;
  }
  const ext = path.extname(filePath);
  res.writeHead(200, { 'Content-Type': mimeTypes[ext] || 'application/octet-stream' });
  fs.createReadStream(filePath).pipe(res);
});

await new Promise((resolve) => server.listen(0, '127.0.0.1', resolve));
const { port } = server.address();
const baseUrl = `http://127.0.0.1:${port}/${HTML_FILE}`;

const executablePath = [
  '/usr/bin/chromium',
  '/usr/bin/chromium-browser',
  '/usr/bin/google-chrome',
  'C:\\Program Files\\Google\\Chrome\\Application\\chrome.exe',
].find((p) => fs.existsSync(p));

const browser = await chromium.launch({
  ...(executablePath ? { executablePath } : {}),
  headless: true,
  args: [
    '--no-sandbox',
    '--disable-dev-shm-usage',
    '--enable-webgl',
    '--use-gl=angle',
    ...(gpu ? ['--enable-gpu', '--use-angle=vulkan', '--enable-features=Vulkan', '--disable-software-rasterizer']
            : ['--use-angle=swiftshader', '--enable-unsafe-swiftshader']),
    '--ignore-gpu-blocklist',
  ],
});

const page = await browser.newPage({
  viewport: { width: WIDTH, height: HEIGHT },
  deviceScaleFactor: 1,
});

const pageErrors = [];
page.on('pageerror', (err) => {
  pageErrors.push(err.message);
  console.error('PAGE ERROR:', err);
});

await page.goto(baseUrl, { waitUntil: 'networkidle' });
await page.waitForFunction(() => typeof window.setTimings === 'function', { timeout: 15000 });
await page.evaluate(async (data) => {
  window.setTimings(data);
  if (typeof window.loadKeyframes === 'function') {
    await window.loadKeyframes(data.beats.map((b) => b.kf));
  }
  window.renderAtTime(0);
}, timings);

const canvasOk = await page.evaluate((requireGPU) => {
  // Re-render frame 0 immediately before readback. With
  // preserveDrawingBuffer: false the canvas back-buffer is invalidated by
  // compositor presentation between evaluates, which can make readPixels
  // report an empty canvas even though the scene rendered fine.
  if (typeof window.renderAtTime === 'function') window.renderAtTime(0);
  const canvases = Array.from(document.querySelectorAll('canvas'));
  if (!canvases.length) return { ok: false, reason: 'No <canvas> element found' };
  const vals = [];
  let mode = 'none';
  for (const c of canvases) {
    const gl = c.getContext('webgl2') || c.getContext('webgl');
    if (gl) {
      mode = 'webgl';
      if (requireGPU) {
        const ext = gl.getExtension('WEBGL_debug_renderer_info');
        const renderer = ext && gl.getParameter(ext.UNMASKED_RENDERER_WEBGL);
        if (!renderer || !/nvidia/i.test(renderer) || /swiftshader|llvmpipe/i.test(renderer))
          return { ok: false, reason: 'Hardware WebGL unavailable', renderer };
      }
      const px = new Uint8Array(4);
      for (let i = 0; i < 40; i++) {
        const x = Math.floor((c.width * ((i % 8) + 1)) / 9);
        const y = Math.floor((c.height * (Math.floor(i / 8) + 1)) / 6);
        gl.readPixels(x, y, 1, 1, gl.RGBA, gl.UNSIGNED_BYTE, px);
        vals.push(px[0] + px[1] + px[2]);
      }
      break;
    }
    const ctx2d = c.getContext('2d');
    if (ctx2d) {
      mode = '2d';
      for (let i = 0; i < 40; i++) {
        const x = Math.floor((c.width * ((i % 8) + 1)) / 9);
        const y = Math.floor((c.height * (Math.floor(i / 8) + 1)) / 6);
        const d = ctx2d.getImageData(x, y, 1, 1).data;
        vals.push(d[0] + d[1] + d[2]);
      }
      break;
    }
  }
  if (!vals.length) return { ok: false, reason: 'Neither WebGL nor 2D context available on <canvas>' };
  if (requireGPU && mode !== 'webgl') return { ok: false, reason: 'Not WebGL' };
  const spread = Math.max(...vals) - Math.min(...vals);
  return { ok: spread > 10 || Math.max(...vals) > 90, mode, spread, maxSum: Math.max(...vals) };
}, gpu);
if (!canvasOk.ok || pageErrors.length > 0) {
  await browser.close();
  server.close();
  throw new Error(`WEBGL_PREFLIGHT_FAIL: ${JSON.stringify(canvasOk)} pageErrors=${JSON.stringify(pageErrors)}`);
}
log(`WebGL preflight OK (${WIDTH}x${HEIGHT} @ ${FPS}fps, spread=${canvasOk.spread}). Rendering ${totalFrames} frames...`);

// Composite outside the scene so every portrait style gets one timed end cue.
const cueStart = Math.max(0, timings.duration - Math.min(2.6, timings.duration / 3));
const endCue = HEIGHT > WIDTH && timings.endCue !== false ? await page.evaluateHandle((width) => {
  const panel = document.createElement('div');
  panel.style.cssText = 'position:fixed;left:47%;top:83%;z-index:2147483647;pointer-events:none;opacity:0;transform-origin:top center';
  panel.style.transform = 'translateX(-50%) scale(' + width / 720 + ')';
  panel.attachShadow({mode:'open'}).innerHTML = `
    <style>
      section{display:flex;align-items:center;gap:14px;background:#101520f2;color:white;
        padding:8px 16px;border-radius:36px;font:700 25px Arial,sans-serif;box-shadow:0 3px 12px #0005}
      b{position:relative;background:#cf1929;padding:9px 20px;border-radius:28px}
      i{position:absolute;inset:-3px;border:3px solid #ffcc66;border-radius:32px;opacity:0}
      svg{width:32px;height:32px;fill:currentColor}
    </style>
    <section><svg viewBox="0 0 24 24"><path d="M1 10h4v12H1zM7 10l5-8q4 0 2 7h6q4 0 2 5l-2 6q-.5 2-3 2H7z"/></svg>Like
    <b>Subscribe<i></i></b>
    <svg viewBox="0 0 24 24"><path d="M10 4a2 2 0 1 1 4 0q5 1 5 8v3l3 4H2l3-4v-3q0-7 5-8M9 20h6a3 3 0 0 1-6 0"/></svg></section>`;
  document.body.append(panel);
  return panel;
}, WIDTH) : null;

for (let i = 0; i < totalFrames; i++) {
  const frameName = `frame_${String(i).padStart(4, '0')}.png`;
  const framePath = path.join(FRAMES_DIR, frameName);
  if (!stream && fs.existsSync(framePath)) {
    continue;
  }
  const t = i / FPS;
  await page.evaluate((time) => window.renderAtTime(time), t);
  if (endCue && t >= cueStart) {
    await endCue.evaluate((panel, age) => {
      const [like, bell] = panel.shadowRoot.querySelectorAll('svg');
      const enter = Math.min(1, age / .28);
      panel.style.opacity = Math.min(1, age * 7);
      panel.style.translate = '0 ' + 22*(1-enter)**3 + 'px';
      const button = panel.shadowRoot.querySelector('b');
      const pulse = panel.shadowRoot.querySelector('i');
      const phase = Math.max(0, Math.min(1, (age-.65)/.58));
      const press = Math.sin(phase * Math.PI * 2);
      button.style.transform = 'scale(' + (1 - .095 * press) + ')';
      pulse.style.opacity = Math.sin(Math.PI * phase);
      pulse.style.transform = 'scale(' + (1 + phase * .22) + ')';
      like.style.transform = 'scale(' + (1+.3*Math.sin(Math.PI*Math.min(1,age/.6))) + ')';
      like.style.color = age > .35 ? '#70ceff' : 'white';
      const ring = Math.max(0, age - 1.15);
      bell.style.color = ring ? '#ffcf51' : 'white';
      bell.style.transform = 'rotate(' + 24 * Math.sin(ring * 28) * Math.exp(-ring * 4) + 'deg)';
    }, t - cueStart);
  }
  const frame = await page.screenshot({ ...(stream ? {} : {path: framePath}), timeout: 60000, animations: 'disabled' });
  if (pageErrors.length) throw new Error(pageErrors[0]);
  if (stream && !process.stdout.write(frame)) await once(process.stdout, 'drain');
  if (i % 72 === 0) {
    log(`Rendered frame ${i}/${totalFrames}`);
  }
}

await browser.close();
server.close();
log('Done rendering frames.');
