/* Optional offline integration test. Run with Node and a Playwright installation. */
const assert = require("node:assert/strict");
const { createServer } = require("node:http");
const { once } = require("node:events");
const path = require("node:path");
const { createReadStream, readFileSync } = require("node:fs");
const { chromium } = require("playwright");
const { setTimeout: delay } = require("node:timers/promises");

// Python serializes a flipped coordinate as -0.0. JSON.stringify emits 0
// for either signed zero. Compare placement values in that representation.
// The binary checks below still compare every byte of each source GLB.
function readLibrary(directory) {
  return JSON.parse(readFileSync(path.join(directory, "library.json")), (_, value) =>
    Object.is(value, -0) ? 0 : value,
  ).models;
}

const root = path.resolve(__dirname, "../../dist");
const folder = path.join(root, "Cloud-Home-Objects");
const file = path.join(root, "Cloud-Home.html");
const models = readLibrary(folder);
const gallery = JSON.parse(readFileSync(path.join(folder, "preview/index.json")));
const fixed = path.join(root, "Cloud-Home-Furniture");
const includeParts = process.argv.includes("--parts");
const includeFurniture = includeParts || process.argv.includes("--furniture");
const components = path.join(root, "Cloud-Home-Parts");
const pieces = includeParts ? readLibrary(components) : {};
const shots = includeParts
  ? JSON.parse(readFileSync(path.join(components, "preview/index.json")))
  : {};
if (includeFurniture) {
  Object.assign(models, readLibrary(fixed));
  Object.assign(gallery, JSON.parse(readFileSync(path.join(fixed, "preview/index.json"))));
}
const expected = Object.keys(models);

async function inspect(url, render) {
  const browser = await chromium.launch({
    ...(process.env.BROWSER_CHANNEL ? { channel: process.env.BROWSER_CHANNEL } : {}),
    headless: true,
    args: render
      ? ["--enable-unsafe-swiftshader", "--use-angle=swiftshader", "--ignore-gpu-blocklist"]
      : ["--disable-webgl"],
  });
  try {
    const context = await browser.newContext({
      viewport: { width: 1070, height: 736 },
      acceptDownloads: true,
      hasTouch: true,
    });
    const page = await context.newPage();
    page.setDefaultTimeout(60000);
    const errors = [],
      calls = [];
    page.on("pageerror", (e) => errors.push(e.message.slice(0, 150)));
    page.on("console", (m) => {
      if (m.type() === "error" && (render || !m.text().includes("WebGL context")))
        errors.push(m.text().slice(0, 150));
    });
    page.on("request", (req) => {
      if (/^https?:/.test(req.url())) calls.push(req.url());
    });
    await page.goto(url);
    await context.setOffline(true);
    const $ = (s) => page.locator(s);
    const click = (s) => $(s).click();
    const finish = async () => {
      await $("#message").waitFor({ state: "hidden" });
      await $(render ? "#tools" : "#poster").waitFor({ state: "visible" });
      await page.evaluate(
        () => new Promise((resolve) => requestAnimationFrame(() => requestAnimationFrame(resolve))),
      );
    };
    let previousDownload = -Infinity;
    const save = async (selector, ident) => {
      // Hundreds of downloads from one origin can trip a browser's rate limit.
      const remaining = 180 - (performance.now() - previousDownload);
      if (remaining > 0) await delay(remaining);
      previousDownload = performance.now();
      try {
        const [download] = await Promise.all([page.waitForEvent("download"), click(selector)]);
        return { name: download.suggestedFilename(), bytes: readFileSync(await download.path()) };
      } catch (error) {
        throw new Error(ident + " " + selector + " " + error.message);
      }
    };
    await finish();
    const keys = await $(".item").evaluateAll((items) => items.map((item) => item.dataset.id));
    assert.deepEqual([...keys].sort(), [...expected].sort());
    await click("#language");
    assert.equal(await page.locator("html").getAttribute("lang"), "en");
    if (!render) {
      await $("#poster").evaluate((img) => img.decode());
      assert.ok(await $("[data-mode=model]").isDisabled());
    }
    let partCount = 0;
    for (const key of keys) {
      const model = models[key];
      const pic = gallery[key];
      await click(`.item[data-id="${key}"]`);
      await finish();
      assert.equal(await $("#identifier").innerText(), key);
      assert.equal(await $("#name").innerText(), (model.physics || model.furniture).en);
      const dimensions = await $("#sizes dd").allTextContents();
      const number = (v) => Number.parseFloat(v.replaceAll(",", ""));
      pic.size_m.forEach((metres, i) =>
        assert.ok(Math.abs(1000 * metres - number(dimensions[i])) < 0.051, key),
      );
      assert.equal(number(dimensions[3]), model.triangles);
      if (render && key === "household/vessel") {
        assert.equal(await $("#dressing").innerText(), "Remove stems");
        await click("#dressing");
        const dry = (await $("#sizes dd").allTextContents()).map(number);
        assert.equal(dry[2], 256);
        assert.equal(dry[3], 14080);
        assert.equal(await $("#save").innerText(), "Full GLB");
        await click("[data-mode=contact]");
        await click("[data-mode=measure]");
        assert.equal(await $("#dressing").innerText(), "Add stems");
        assert.deepEqual((await $("#sizes dd").allTextContents()).map(number), dry);
        await click("#dressing");
        assert.deepEqual(await $("#sizes dd").allTextContents(), dimensions);
        await click("#dressing");
        await click("[data-mode=photo]");
        assert.ok(await $("#dressing").isHidden());
        assert.deepEqual(await $("#sizes dd").allTextContents(), dimensions);
        await click("[data-mode=model]");
      } else assert.ok(await $("#dressing").isHidden());
      if (!render) {
        await $("#poster").evaluate((img) => img.decode());
        if (!includeParts || !model.furniture) continue;
      }
      const checkDownloads = async (item, dir, ident) => {
        const glb = await save("#save", ident);
        assert.equal(glb.name, item.file);
        assert.ok(
          glb.bytes.equals(readFileSync(path.join(dir, item.file))),
          "Model differs: " + ident,
        );
        const data = JSON.parse((await save("#params", ident)).bytes);
        assert.equal(data.asset, ident);
        assert.equal(data.sha256, item.sha256);
        assert.deepEqual(data.physics, item.physics);
        assert.deepEqual(data.furniture, item.furniture);
      };
      await checkDownloads(model, model.furniture ? fixed : folder, key);
      if (model.furniture) {
        assert.ok(await $("[data-mode=contact]").isHidden());
        const names = model.furniture.parts;
        if (includeParts || names.length > 1) {
          assert.equal(await $("#node option").count(), names.length + 1);
          let total = 0;
          for (const name of names) {
            await $("#node").selectOption(name);
            const metrics = await $("#sizes dd").allTextContents();
            assert.ok(
              metrics.every((v) => number(v) > 0),
              name,
            );
            if (includeParts) {
              const ident = key.replace("furniture/", "parts/") + "/" + name;
              const part = pieces[ident];
              assert.equal(await $("#identifier").innerText(), ident);
              assert.equal(await $("#name").innerText(), part.furniture.en);
              assert.equal(await $("#save span").innerText(), "Part GLB");
              assert.equal(part.furniture.parent.sha256, model.sha256);
              assert.equal(number(metrics[3]), part.triangles);
              shots[ident].size_m.forEach((d, i) =>
                assert.ok(Math.abs(d * 1000 - number(metrics[i])) < 0.051, ident),
              );
              if (!render) {
                const hash = await $("#poster").evaluate(async (img) => {
                  await img.decode();
                  const bytes = await (await fetch(img.src)).arrayBuffer();
                  const digest = new Uint8Array(await crypto.subtle.digest("SHA-256", bytes));
                  return [...digest].map((x) => x.toString(16).padStart(2, "0")).join("");
                });
                assert.equal(hash, shots[ident].image_sha256);
              }
              await checkDownloads(part, components, ident);
              partCount++;
            }
            total += number(metrics[3]);
          }
          assert.equal(total, model.triangles);
          await $("#node").focus();
          await page.keyboard.press("Escape");
          assert.equal(await $("#node").inputValue(), "");
          assert.deepEqual(await $("#sizes dd").allTextContents(), dimensions);
          assert.equal(await $("#identifier").innerText(), key);
          assert.equal(await $("#save span").innerText(), "Full GLB");
        } else {
          assert.ok(await $("#nodes").isHidden());
        }
      } else if (model.physics.axis) {
        await $("#angle").focus();
        await page.keyboard.press("End");
        assert.equal(Number(await $("#angle").inputValue()), model.physics.limits[1]);
        await click("#rest");
        assert.equal(Number(await $("#angle").inputValue()), 0);
      }
      console.log("GLB", key, dimensions.join(" "));
    }
    if (render && includeFurniture) {
      await page.setViewportSize({ width: 1280, height: 720 });
      await click('.item[data-id="furniture/sectional"]');
      await finish();
      const { x, y, width, height } = await $("#viewport").boundingBox();
      const point = (u, v) => [x + width * u, y + height * v];
      const pillow = point(0.279, 0.492);
      await page.mouse.move(...pillow);
      await $("#partHint").waitFor();
      assert.equal(await $("#partHint").innerText(), "Check pillow");
      await page.mouse.click(...pillow);
      assert.equal(await $("#node").inputValue(), "pillow_check");
      await page.keyboard.press("Escape");
      assert.equal(await $("#node").inputValue(), "");
      await page.touchscreen.tap(...point(0.334, 0.592));
      assert.equal(await $("#node").inputValue(), "throw");
      await click("#whole");
      await finish();
      assert.equal(await $("#node").inputValue(), "");
      // Returning to the same point at the end of an orbit is still a drag.
      await page.mouse.move(...pillow);
      await page.mouse.down();
      await page.mouse.move(...point(0.36, 0.472), { steps: 4 });
      await page.mouse.move(...pillow, { steps: 4 });
      await page.mouse.up();
      assert.equal(await $("#node").inputValue(), "");
      assert.ok(await $("#whole").isHidden());
      await page.setViewportSize({ width: 1070, height: 736 });
    }
    if (render) {
      await $("#find").fill("camera");
      await finish();
      await click("#sun");
      await $("#lightBox").waitFor();
      assert.equal(await $("#sun").getAttribute("aria-pressed"), "true");
      const modelCenter = async () => {
        const { x, y, width, height } = await $("#viewport").boundingBox();
        return page.screenshot({
          clip: {
            x: x + width * 0.24,
            y: y + height * 0.3,
            width: width / 2,
            height: height * 0.4,
          },
        });
      };
      await finish();
      const fromLeft = await modelCenter();
      await $("#lightAngle").focus();
      await page.keyboard.press("End");
      await finish();
      assert.equal(await $("#lightReadout").innerText(), "180°");
      assert.ok(!(await modelCenter()).equals(fromLeft));
      await page.keyboard.press("l");
      assert.ok(await $("#lightBox").isHidden());
      assert.equal(await $("#sun").getAttribute("aria-pressed"), "false");
      await click("[data-mode=measure]");
      assert.ok(await $("#sun").isHidden());
      await $("#dimensions text").first().waitFor();
      assert.equal(await $("#dimensions text").count(), 3);
      await click("[data-mode=contact]");
      assert.ok(await $("#dimensions").isHidden());
      await click("[data-mode=photo]");
      await $("#poster").evaluate((img) => img.decode());
      await click("[data-mode=model]");
      await click("#language");
      await $("#find").fill("不存在的资产");
      assert.ok(await $("#empty").isVisible());
      await click("#clear");
      await page.setViewportSize({ width: 390, height: 844 });
      await click("[data-filter=motion]");
      await finish();
      assert.equal(
        await $(".item:visible").count(),
        keys.filter((k) => models[k].physics?.axis).length,
      );
      assert.ok(await page.evaluate(() => document.documentElement.scrollWidth <= innerWidth));
      if (includeFurniture) {
        await click("[data-mode=contact]");
        await click("[data-filter=furniture]");
        await finish();
        assert.equal(
          await $(".item:visible").count(),
          keys.filter((k) => models[k].furniture).length,
        );
        assert.ok(await $("[data-mode=contact]").isHidden());
        assert.equal(await $("[data-mode=model]").getAttribute("aria-pressed"), "true");
        await $("#node").selectOption("pillow_check");
        await click("[data-mode=measure]");
        await $("#dimensions text").first().waitFor();
        await click("[data-mode=photo]");
        assert.equal(await $("#node").inputValue(), includeParts ? "pillow_check" : "");
        await $("#poster").evaluate((img) => img.decode());
        await click("#language");
        for (const width of [320, 390, 820, 1024, 1440]) {
          await page.setViewportSize({ width, height: 844 });
          assert.ok(
            await page.evaluate(() => document.documentElement.scrollWidth <= innerWidth),
            String(width),
          );
        }
      }
    }
    if (includeParts) {
      assert.equal(partCount, Object.keys(pieces).length);
      await click("[data-filter=all]");
      await $("#find").fill("格纹抱枕");
      assert.equal(await $(".item:visible").count(), 1);
      assert.equal(await $(".item:visible").getAttribute("data-id"), "furniture/sectional");
      await $("#node").waitFor();
      assert.equal(await $("#node").inputValue(), "pillow_check");
      await $("#find").fill("Riveted leather strap 4");
      await $("#node").waitFor();
      assert.equal(await $("#identifier").innerText(), "parts/lounge_chair/sling_4");
      await $("#find").fill("sling_3");
      assert.equal(await $("#node").inputValue(), "sling_3");
      await $("#find").fill("lounge_chair");
      assert.equal(await $("#node").inputValue(), "");
    }
    assert.deepEqual(calls, [url]);
    assert.deepEqual(errors, []);
    console.log(
      render ? "WEBGL" : "FALLBACK",
      keys.length,
      "models and",
      partCount,
      "standalone parts verified offline",
    );
  } finally {
    await browser.close();
  }
}

async function main() {
  const server = createServer((req, res) => {
    if (req.url !== "/") {
      res.writeHead(404).end();
      return;
    }
    res.writeHead(200, { "Content-Type": "text/html; charset=utf-8" });
    createReadStream(file).pipe(res);
  });
  server.listen(0, "127.0.0.1");
  await once(server, "listening");
  const url = `http://localhost:${server.address().port}/`;
  try {
    await inspect(url, false);
    await inspect(url, true);
  } finally {
    server.close();
  }
}
main().catch((e) => {
  console.error(String(e).slice(0, 900));
  process.exitCode = 1;
});
