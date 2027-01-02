// The pictures for the previews of shared links, web/share/*.jpg: one of the wheel and one of each work of art, 1200 by 630, taken from the page while it plays.
//
//     python3 tools/build.py && node tools/share_pictures.cjs [name...]
//
// And of each a small one, web/share/small/*.jpg, 240 by 210: the middle of it, to choose it by in the gallery. To make those again from the pictures there are, without taking any:
//
//     node tools/share_pictures.cjs --small [name...]
//
// They are kept, as they take a browser and are different each time: look at them before they go in. Playwright is found as the tests find it (tests/site.cjs), and there is no sound.
const fs = require("fs"), path = require("path"), { site, browser } = require("../tests/site.cjs");
const W = 1200, H = 630, TO = path.join(__dirname, "..", "web", "share"), slug = (name) => name.toLowerCase().replace(/[^a-z0-9]+/g, "-");
// The tune, how many seconds of it, and how it fills that: it has any shape (FITS); or it is not as wide, and has its own colour beside it; or else it is as wide, and its top and
// its foot are cut off. And what else its link says, as which pattern
const FITS = "fits";
const TAKES = {
  Wheel: ["red-wing-dub", 9], SF12: ["mode-collapse-tango", 9], Glider: ["perplexity-waltz-bossa-nova", 6.2, FITS], "In Passing": ["down-yonder-gypsy-jazz", 9, FITS], Overtone: ["mode-collapse-dub", 8, "#cac4a2"],
  Substrate: ["red-wing-gypsy-jazz", 34], "Aestus Lagoon": ["cedar-point-reel", 9], Entropy: ["red-wing", 9], Harmonium: ["red-wing", 14], Flow: ["mode-collapse", 12], Reflections: ["dawn", 10, "#001621"],
  Harmongraph: ["perplexity-waltz", 9, , "pattern=HD"], "Licium Waves": ["perplexity-waltz", 9], "Pale Circles": ["down-yonder-new-orleans-jazz", 9], Rugae: ["red-wing", 9], Awaking: ["perplexity-waltz", 10],
  Orb2: ["mode-collapse-dub", 9, "#33332d"], "Rects Over": ["red-wing", 9], Autobiography: ["mode-collapse-dub", 9, "#eae7df"],
  Soundings: ["red-wing", 20.3, FITS], "Autumn leaves composite": ["red-wing", 12],
  Constraints: ["mode-collapse", 14, , "pattern=p7"], Kaleidoblot: ["mode-collapse", 49],
  Fractals: ["red-wing", 9, "#00231f", "pattern=Candle+flame"], Systems: ["mode-collapse-dub", 9, , "pattern=Electronics"],
  "Light & Ink": ["mode-collapse", 8.7, FITS], Spectrogram: ["red-wing", 10.5, FITS],
  Unravel: ["mode-collapse", 2, "#101617", "prints=still"],
  "The painted scroll": ["mode-collapse", 9, FITS, "colorBy=chord"],
};
(async () => {
  const args = process.argv.slice(2), only = args.filter((x) => x !== "--small"), ours = await site(), b = await browser("chromium"), all = Object.entries(TAKES).filter(([name]) => !only.length || only.includes(name));
  const take = async ([name, [tune, seconds, beside, more]]) => {
    const page = await (await b.newContext({ viewport: name === "Wheel" ? { width: 1700, height: 800 } : { width: W, height: 1500 } })).newPage(), art = name !== "Wheel"; page.setDefaultTimeout(40000);
    if (name === "Autumn leaves composite") await page.addInitScript(() => { const P = WebGL2RenderingContext.prototype, { getParameter } = P; P.getParameter = function (x) { const its = getParameter.call(this, x); return typeof its === "string" ? "A card" : its; }; });  // it is not shown without a graphics card. Here it may be slow
    await page.addInitScript(() => { if (location.protocol === "http:") sessionStorage.setItem("ambient.classic", "1"); });
    await page.goto(`${ours.url}${art ? `?study=${encodeURIComponent(name)}${more ? `&${more}` : ""}` : ""}#${tune}`);
    await page.waitForFunction((art) => document.getElementById("status").textContent === "stopped" && (!art || document.querySelector("#art canvas")), art);
    await page.click("#playBtn"); await page.waitForFunction(() => document.getElementById("playBtn").textContent === "Stop");
    const tall = art && !beside ? 1500 : H, ground = beside && beside !== FITS ? beside : "#0b0d12";
    await page.addStyleTag({ content: `#app, #toast, .artmix, #fillBtn, #app * { visibility: hidden !important; } body { background: ${ground} !important; } ${art ? "#art, #art canvas" : "#wheel, #wheel *"} { visibility: visible !important; }
      #art { position: fixed !important; z-index: 9; inset: 0 auto auto 0 !important; width: ${W}px !important; height: ${tall}px !important; border-radius: 0 !important; background: ${ground} !important; } #art canvas { border-radius: 0 !important; box-shadow: none !important; }` });
    if (art) await page.evaluate(() => document.body.append(document.getElementById("art")));  // out of what would cut it off
    await page.waitForTimeout(1000 * seconds);
    const [top, left] = beside ? [0, 0] : await page.evaluate(([its, W, H]) => { const r = document.querySelector(its).getBoundingClientRect(); return [r.top + (r.height - H) / 2, r.left + (r.width - W) / 2].map(Math.round); }, [art ? "#art canvas" : "#wheel svg", W, H]);
    if (Math.min(top, left) < 0) throw new Error(`${name} does not fill it: ${top}, ${left}`);
    const file = path.join(TO, `${slug(name)}.jpg`); await page.screenshot({ path: file, type: "jpeg", quality: 82, clip: { x: left, y: top, width: W, height: H } });
    await page.context().close(); console.log(`${name}: ${Math.round(fs.statSync(file).size / 1024)} KB`);
  };
  if (!args.includes("--small")) for (let i = 0; i < all.length; i += 3) await Promise.all(all.slice(i, i + 3).map(take));  // three at a time
  const page = await b.newPage({ viewport: { width: 240, height: 210 } }); fs.mkdirSync(path.join(TO, "small"), { recursive: true });
  for (const [name] of all) {
    if (name === "Light & Ink") {
      // Refit the two letters to this frame so both outside tips survive.
      await page.goto(ours.url + "?study=Light+%26+Ink");
      await page.evaluate(async () => {
        const app = JSON.parse(document.getElementById("baked").textContent).paths.app;
        const { mountStudy } = await import(new URL(app + "/stray-signals.js", document.baseURI));
        const box = document.createElement("div");
        box.style.cssText = "position:fixed;inset:0;z-index:9999";
        document.body.append(box);
        mountStudy(box, "Light & Ink");
      });
      await page.screenshot({ path: path.join(TO, "small", "light-ink.jpg"), type: "jpeg", quality: 90 });
      continue;
    }
    const zoom = { Constraints: 1.14, Spectrogram: 1.4 }[name] ?? 1;  // (they have a dark edge)
    await page.setContent(`<style>body { margin: 0; } img { display: block; width: 240px; height: 210px; object-fit: cover; transform: scale(${zoom}); }</style><img src="data:image/jpeg;base64,${fs.readFileSync(path.join(TO, `${slug(name)}.jpg`)).toString("base64")}">`);
    await page.evaluate(() => document.querySelector("img").decode()); await page.screenshot({ path: path.join(TO, "small", `${slug(name)}.jpg`), type: "jpeg", quality: 72 });
  }
  await b.close(); ours.close();
})().catch((e) => { console.error(e.message); process.exit(1); });
