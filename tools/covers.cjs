// Export the evaluation kit's openings one at a time, outside the site build.
// node tools/covers.cjs path/to/stray-signals-unravel-0.19.0.zip
const fs = require("node:fs"), path = require("node:path"), { createHash } = require("node:crypto");
const { execFileSync } = require("node:child_process");
const { site, browser, assert } = require("../tests/site.cjs");
const root = path.join(__dirname, "..");
const zip = process.argv[2];
const sha = "fa9da8a3179f658f54900ac9e31544098a8abb625ae841e8f1b5d62f9103556a";

(async function exportOpenings() {
  const folder = path.join(root, "web/covers");
  const scores = JSON.parse(execFileSync("python3", [path.join(__dirname, "sleeves.py")]));
  const missing = scores.filter(({ file }) => !fs.existsSync(path.join(folder, file)));
  if (!missing.length) return;
  assert(zip, "Supply the Stray Signals Unravel 0.19.0 evaluation ZIP");
  assert.equal(createHash("sha256").update(fs.readFileSync(zip)).digest("hex"), sha, "Wrong Unravel kit");
  const work = path.join(root, ".cache/unravel-0.19.0");
  fs.mkdirSync(folder, { recursive:true });
  fs.mkdirSync(work, { recursive:true });
  execFileSync("unzip", ["-qo", path.resolve(zip), "-d", work]);
  const b = await browser("chromium");
  const host = await site(work);
  try {
    const context = await b.newContext();
    const page = await context.newPage();
    await page.route(host.url, route => route.fulfill({ contentType:"text/html", body:"<!doctype html>" }));
    await page.goto(host.url);
    for (const { file, score } of missing) {
      const encoded = await page.evaluate(async score => {
        const { openingPNG } = await import("./unravel/study.js");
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
