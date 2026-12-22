// Films the 3D city and saves it as an animated WebP.
// Usage: node film.mjs <city.json> <city.webp> [number of frames]
import { createServer } from "node:http";
import { mkdir, readFile, stat } from "node:fs/promises";
import { dirname, extname, join, normalize } from "node:path";
import { fileURLToPath } from "node:url";
import { chromium } from "playwright-core";
import sharp from "sharp";

const ROOT = dirname(fileURLToPath(import.meta.url));
const TYPES = { ".html": "text/html", ".js": "text/javascript", ".gltf": "model/gltf+json", ".png": "image/png" };
const [input, output, count = "90"] = process.argv.slice(2);
const SECONDS = 7;

const server = createServer(async (request, response) => {
  try {
    const path = normalize(new URL(request.url, "http://localhost").pathname);
    const body = await readFile(join(ROOT, path));
    response.writeHead(200, { "Content-Type": TYPES[extname(path)] ?? "application/octet-stream" }).end(body);
  } catch {
    response.writeHead(404).end();
  }
});
await new Promise((done) => server.listen(0, "127.0.0.1", done));

const browser = await chromium.launch({
  ...(process.env.CHROME_PATH ? { executablePath: process.env.CHROME_PATH } : { channel: "chrome" }),
  args: ["--use-angle=swiftshader", "--enable-unsafe-swiftshader"],
});
try {
  const page = await browser.newPage();
  page.on("pageerror", (error) => console.error(error.message));
  await page.goto(`http://127.0.0.1:${server.address().port}/scene.html`);
  await page.waitForFunction(() => window.ready);
  await page.evaluate((data) => window.prepare(data), JSON.parse(await readFile(input, "utf8")));

  const frames = [];
  for (let i = 0; i < Number(count); i++) {
    const url = await page.evaluate((progress) => window.frame(progress), i / Number(count));
    frames.push(Buffer.from(url.split(",")[1], "base64"));
  }
  await mkdir(dirname(output), { recursive: true });
  const delay = Math.round((SECONDS * 1000) / frames.length);
  await sharp(frames, { join: { animated: true } })
    .webp({ quality: 52, alphaQuality: 60, effort: 4, loop: 0, delay: frames.map(() => delay) })
    .toFile(output);
  console.log(`${output}: ${frames.length} frames, ${Math.round((await stat(output)).size / 1024)} KB`);
} finally {
  await browser.close();
  server.close();
}
