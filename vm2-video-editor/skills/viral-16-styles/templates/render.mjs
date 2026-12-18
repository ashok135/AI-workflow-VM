import http from 'node:http';
import fs from 'node:fs';
import path from 'node:path';
import { createRequire } from 'node:module';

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
fs.mkdirSync(FRAMES_DIR, { recursive: true });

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
    '--use-angle=swiftshader',
    '--enable-unsafe-swiftshader',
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

const canvasOk = await page.evaluate(() => {
  // Re-render frame 0 immediately before readback. With
  // preserveDrawingBuffer: false the canvas back-buffer is invalidated by
  // compositor presentation between evaluates, which can make readPixels
  // report an empty canvas even though the scene rendered fine.
  if (typeof window.renderAtTime === 'function') window.renderAtTime(0);
  const c = document.querySelector('canvas');
  if (!c) return { ok: false, reason: 'No <canvas> element found' };
  const gl = c.getContext('webgl2') || c.getContext('webgl');
  if (!gl) return { ok: false, reason: 'WebGL context failed (check SwiftShader flags)' };
  const px = new Uint8Array(4 * 40);
  for (let i = 0; i < 40; i++) {
    const x = Math.floor((c.width * ((i % 8) + 1)) / 9);
    const y = Math.floor((c.height * (Math.floor(i / 8) + 1)) / 6);
    gl.readPixels(x, y, 1, 1, gl.RGBA, gl.UNSIGNED_BYTE, px.subarray(i * 4, i * 4 + 4));
  }
  const vals = [];
  for (let i = 0; i < 40; i++) vals.push(px[i * 4] + px[i * 4 + 1] + px[i * 4 + 2]);
  const spread = Math.max(...vals) - Math.min(...vals);
  return { ok: spread > 10 || Math.max(...vals) > 90, spread, maxSum: Math.max(...vals) };
});
if (!canvasOk.ok || pageErrors.length > 0) {
  await browser.close();
  server.close();
  throw new Error(`WEBGL_PREFLIGHT_FAIL: ${JSON.stringify(canvasOk)} pageErrors=${JSON.stringify(pageErrors)}`);
}
console.log(`WebGL preflight OK (${WIDTH}x${HEIGHT} @ ${FPS}fps, spread=${canvasOk.spread}). Rendering ${totalFrames} frames...`);

for (let i = 0; i < totalFrames; i++) {
  const frameName = `frame_${String(i).padStart(4, '0')}.png`;
  const framePath = path.join(FRAMES_DIR, frameName);
  if (fs.existsSync(framePath)) {
    continue;
  }
  const t = i / FPS;
  await page.evaluate((time) => window.renderAtTime(time), t);
  await page.screenshot({ path: framePath, timeout: 60000, animations: 'disabled' });
  if (i % 72 === 0) {
    console.log(`Rendered frame ${i}/${totalFrames}`);
  }
}

await browser.close();
server.close();
console.log('Done rendering frames.');
