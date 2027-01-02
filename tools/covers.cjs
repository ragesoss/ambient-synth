// Export the Spindle openings one at a time, outside the site build.
// node tools/covers.cjs
const fs = require("node:fs"), path = require("node:path");
const { execFileSync } = require("node:child_process");
const { site, browser, assert } = require("../tests/site.cjs");
const root = path.join(__dirname, "..");

(async function exportOpenings() {
  const folder = path.join(root, "web/covers");
  const scores = JSON.parse(execFileSync("python3", [path.join(__dirname, "sleeves.py")]));
  const missing = scores.filter(({ file }) => !fs.existsSync(path.join(folder, file)));
  if (!missing.length) return;
  fs.mkdirSync(folder, { recursive:true });
  const b = await browser("chromium");
  const host = await site(path.join(root, "web"));
  try {
    const context = await b.newContext();
    const page = await context.newPage();
    await page.route(host.url, route => route.fulfill({ contentType:"text/html", body:"<!doctype html>" }));
    await page.goto(host.url);
    for (const { file, score } of missing) {
      const encoded = await page.evaluate(async score => {
        const { openingPNG } = await import("./unravel-0.20.0/study.js");
        const image = await createImageBitmap(await openingPNG(score));
        const canvas = document.createElement("canvas");
        canvas.width = image.width;
        canvas.height = image.height;
        canvas.getContext("2d").drawImage(image, 0, 0);
        image.close();
        if (canvas.width !== 256 || canvas.height !== 256) throw Error("Unexpected cover size");
        return canvas.toDataURL("image/webp", .95);
      }, score);
      assert(encoded.startsWith("data:image/webp;base64,"));
      const bytes = Buffer.from(encoded.split(",")[1], "base64");
      fs.writeFileSync(path.join(folder, file), bytes, { flag:"wx" });
      console.log(file, bytes.length);
    }
  } finally {
    await b.close();
    host.close();
  }
})().catch(error => { console.error(error); process.exitCode = 1; });
