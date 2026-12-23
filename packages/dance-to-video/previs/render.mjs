// Renders the previs of one block: local HTTP server (page + three + depth frames) → headless Chrome (puppeteer-core)
// → one JPEG per frame → ffmpeg builds the mp4 at the exact fps and length, with the block's music slice. No outside
// network calls.
//   node render.mjs <config.json> <out.mp4>
// config: {w, h, fps, frames[], hud, labels[], block, n_shots, dancers, depth?: {dir, …}, audio?: {file, t0},
//            chrome, node_modules}  — written by previs.py (Chrome path found automatically, node_modules in .packages-cache).
import { spawn } from "node:child_process";
import fs from "node:fs";
import http from "node:http";
import path from "node:path";
import { createRequire } from "node:module";
import { fileURLToPath, pathToFileURL } from "node:url";

const HERE = path.dirname(fileURLToPath(import.meta.url));
const [, , pCfg, outPath] = process.argv;
const cfg = JSON.parse(fs.readFileSync(pCfg, "utf8"));
const NM = cfg.node_modules || path.join(HERE, "node_modules");
const req = createRequire(path.join(NM, "_.js"));
const { default: puppeteer } = await import(pathToFileURL(req.resolve("puppeteer-core")).href);
const ROUTES = { "/three/": path.join(NM, "three", "build"), "/depth/": cfg.depth ? cfg.depth.dir : null, "/": HERE };
const MIME = { ".html": "text/html", ".js": "text/javascript", ".jpg": "image/jpeg" };

const server = http.createServer((q, r) => {
  const u = decodeURIComponent(new URL(q.url, "http://x").pathname);
  const k = Object.keys(ROUTES).find((g) => u.startsWith(g) && ROUTES[g]);
  const p = k && path.resolve(ROUTES[k], "." + u.slice(k.length - 1));
  if (!p || !p.startsWith(path.resolve(ROUTES[k])) || !fs.existsSync(p) || fs.statSync(p).isDirectory()) {
    r.writeHead(404); return r.end();
  }
  r.writeHead(200, { "content-type": MIME[path.extname(p)] || "application/octet-stream" });
  fs.createReadStream(p).pipe(r);
});
await new Promise((resolve) => server.listen(0, "127.0.0.1", resolve));
const base = `http://127.0.0.1:${server.address().port}`;

const browser = await puppeteer.launch({
  executablePath: cfg.chrome, headless: true,
  args: ["--use-angle=swiftshader", "--enable-unsafe-swiftshader", "--ignore-gpu-blocklist", "--no-first-run",
    `--window-size=${cfg.w},${cfg.h}`],
});
const n = cfg.frames.length, dur = (n / cfg.fps).toFixed(4);
const ff = ["-v", "error", "-y", "-f", "image2pipe", "-framerate", String(cfg.fps), "-c:v", "mjpeg", "-i", "-"];
if (cfg.audio) ff.push("-ss", cfg.audio.t0.toFixed(4), "-t", dur, "-i", cfg.audio.file);
ff.push("-map", "0:v", ...(cfg.audio ? ["-map", "1:a", "-c:a", "aac", "-b:a", "192k", "-af", "apad"] : ["-an"]),
  "-frames:v", String(n), "-t", dur, "-c:v", "libx264", "-preset", "medium", "-crf", "18", "-pix_fmt", "yuv420p",
  "-r", String(cfg.fps), "-movflags", "+faststart", outPath);
const f = spawn("ffmpeg", ff, { stdio: ["pipe", "inherit", "inherit"] });
const done = new Promise((resolve, reject) => f.on("close", (c) => (c === 0 ? resolve() : reject(new Error(`ffmpeg exited with ${c}`)))));
try {
  const page = await browser.newPage();
  await page.setViewport({ width: cfg.w, height: cfg.h });
  page.on("pageerror", (e) => console.error("page error:", e.message));
  await page.goto(`${base}/scene.html`, { waitUntil: "load" });
  await page.waitForFunction(() => typeof window.init === "function", { timeout: 20000 });
  const c = { ...cfg, depth: cfg.depth ? { ...cfg.depth, url: `${base}/depth` } : null };
  await page.evaluate((c) => window.init(c), c);
  const t0 = Date.now();
  for (let i = 0; i < n; i++) {
    const url = await page.evaluate((i) => window.draw(i), i);
    if (!f.stdin.write(Buffer.from(url.slice(url.indexOf(",") + 1), "base64"))) {
      await new Promise((resolve) => f.stdin.once("drain", resolve));
    }
  }
  f.stdin.end();
  await done;
  const s = (Date.now() - t0) / 1000;
  console.log(JSON.stringify({ frames: n, seconds: +s.toFixed(2), s_per_frame: +(s / n).toFixed(4) }));
} finally {
  await browser.close();
  server.close();
}
