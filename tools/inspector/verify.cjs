/* Optional offline integration test. Run with Node and a Playwright installation. */
const assert = require("node:assert/strict");
const { createServer } = require("node:http");
const { once } = require("node:events");
const path = require("node:path");
const { createReadStream, readFileSync } = require("node:fs");
const { chromium } = require("playwright");

const root = path.resolve(__dirname, "../../dist");
const folder = path.join(root, "Cloud-Home-Objects");
const file = path.join(root, "Cloud-Home.html");
const { models } = JSON.parse(readFileSync(path.join(folder, "library.json")));
const gallery = JSON.parse(readFileSync(path.join(folder, "preview/index.json")));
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
    const save = async (selector) => {
      const [download] = await Promise.all([page.waitForEvent("download"), click(selector)]);
      return { name: download.suggestedFilename(), bytes: readFileSync(await download.path()) };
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
    for (const key of keys) {
      const model = models[key];
      const pic = gallery[key];
      await click(`.item[data-id="${key}"]`);
      await finish();
      assert.equal(await $("#identifier").innerText(), key);
      assert.equal(await $("#name").innerText(), model.physics.en);
      const dimensions = await $("#sizes dd").allTextContents();
      const number = (v) => Number.parseFloat(v.replaceAll(",", ""));
      pic.size_m.forEach((metres, i) =>
        assert.ok(Math.abs(1000 * metres - number(dimensions[i])) < 0.051, key),
      );
      assert.equal(number(dimensions[3]), model.triangles);
      if (!render) {
        await $("#poster").evaluate((img) => img.decode());
        continue;
      }
      const glb = await save("#save");
      assert.equal(glb.name, model.file);
      assert.ok(glb.bytes.equals(readFileSync(path.join(folder, model.file))), "Model differs: " + key);
      const data = JSON.parse((await save("#params")).bytes);
      assert.equal(data.sha256, model.sha256);
      assert.deepEqual(data.physics, model.physics);
      if (model.physics.axis) {
        await $("#angle").focus();
        await page.keyboard.press("End");
        assert.equal(Number(await $("#angle").inputValue()), model.physics.limits[1]);
        await click("#rest");
        assert.equal(Number(await $("#angle").inputValue()), 0);
      }
      console.log("GLB", key, dimensions.join(" "));
    }
    if (render) {
      await $("#find").fill("camera");
      await finish();
      await click("[data-mode=measure]");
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
      assert.equal(await $(".item:visible").count(), keys.filter((k) => models[k].physics.axis).length);
      assert.ok(await page.evaluate(() => document.documentElement.scrollWidth <= innerWidth));
    }
    assert.deepEqual(calls, [url]);
    assert.deepEqual(errors, []);
    console.log(render ? "WEBGL" : "FALLBACK", keys.length, "verified offline");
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
