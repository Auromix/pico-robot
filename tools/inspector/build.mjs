// Store every shared buffer view once, including mesh attributes and embedded maps.
// Reconstruct the exact original GLB on demand, including the digest in library.json.
import { build } from "esbuild";
import { createHash } from "node:crypto";
import { existsSync, readFileSync, writeFileSync } from "node:fs";
import { dirname, resolve } from "node:path";
import { fileURLToPath } from "node:url";
import { strict as check } from "node:assert";

const dir = dirname(fileURLToPath(import.meta.url));
const root = resolve(dir, "../..");
const includeParts = process.argv.includes("--parts");
const includeFurniture = includeParts || process.argv.includes("--furniture");
const args = process.argv.slice(2).filter((arg) => !["--furniture", "--parts"].includes(arg));
const directory = resolve(args[0] || resolve(root, "dist/Cloud-Home-Objects"));
const output = resolve(args[1] || resolve(root, "dist/Cloud-Home.html"));
const read = (file) => readFileSync(file, "utf8");
const manifest = JSON.parse(read(resolve(directory, "library.json")));
const scene = JSON.parse(read(resolve(root, "host/pico_robot/worlds.json")))[manifest.scene];
check.equal(scene.fingerprint, manifest.fingerprint, "Scene revision does not match GLB library");
const hash = (data) => createHash("sha256").update(data).digest("hex");
const decorations = new Map();
for (const name of scene.library) {
  check.match(name, /^[a-z][a-z0-9_]*$/);
  const catalog = JSON.parse(read(resolve(root, "assets", name + ".json")));
  for (const [local, options] of Object.entries(catalog.decorations || {})) {
    decorations.set(name + "/" + local, options);
  }
}
// Only the local viewer changes visibility. The source model is always exported intact.
function accessory(key, buffer) {
  const options = decorations.get(key);
  if (!options) return undefined;
  const gltf = JSON.parse(buffer.toString("utf8", 20, 20 + buffer.readUInt32LE(12)));
  check.equal(gltf.meshes.length, 1);
  const { primitives } = gltf.meshes[0];
  const groups = primitives.map((p) => gltf.materials[p.material].name.split("-")[0]);
  for (const name of options.surfaces) check.ok(groups.includes(name), key + " lacks " + name);
  const optional = groups.map((name) => options.surfaces.includes(name));
  check.ok(optional.includes(false), "Missing base on " + key);
  return {
    optional,
    remove: [options.remove, options.remove_en],
    attach: [options.attach, options.attach_en],
  };
}
const assets = [];
const dictionary = new Map();
function add(bytes) {
  const digest = hash(bytes);
  if (!dictionary.has(digest)) {
    dictionary.set(digest, assets.length);
    assets.push(Buffer.from(bytes));
  }
  return dictionary.get(digest);
}

function segments(raw) {
  check.equal(raw.toString("ascii", 0, 4), "glTF");
  check.equal(raw.readUInt32LE(4), 2);
  check.equal(raw.readUInt32LE(8), raw.length);
  const length = raw.readUInt32LE(12);
  const gltf = JSON.parse(raw.toString("utf8", 20, 20 + length));
  check.ok(gltf.buffers.length === 1 && !gltf.buffers[0].uri);
  check.ok((gltf.images || []).every((image) => !image.uri));
  const spans = gltf.bufferViews
    .map((view) => [28 + length + (view.byteOffset || 0), view.byteLength])
    .sort((a, b) => a[0] - b[0]);
  const result = [];
  let start = 0;
  for (const [offset, n] of spans) {
    check.ok(offset >= start && offset + n <= raw.length);
    if (offset > start) result.push(add(raw.subarray(start, offset)));
    result.push(add(raw.subarray(offset, offset + n)));
    start = offset + n;
  }
  if (start < raw.length) result.push(add(raw.subarray(start)));
  check.equal(hash(Buffer.concat(result.map((i) => assets[i]))), hash(raw));
  return result;
}

const footprint = resolve(root, "scenes", manifest.scene, "textures/supports.png");
const occlusion = existsSync(footprint) ? add(readFileSync(footprint)) : null;
const partial = process.env.PREVIEW_ONLY === "1";
function loadModels(directory, catalog) {
  check.equal(catalog.fingerprint, manifest.fingerprint);
  check.equal(catalog.scene, manifest.scene);
  if (catalog.source_sha256) {
    check.equal(
      catalog.source_sha256,
      hash(readFileSync(resolve(root, "scenes", catalog.scene, "model.prscene"))),
    );
  }
  const portraits = partial ? null : JSON.parse(read(resolve(directory, "preview/index.json")));
  return Object.entries(catalog.models).map(([key, item]) => {
    check.match(item.file, /^[a-z0-9_-]+\.glb$/);
    const buffer = readFileSync(resolve(directory, item.file));
    const jpg = item.file.replace(/\.glb$/, ".jpg");
    const portrait = readFileSync(resolve(directory, "preview", jpg));
    check.equal(hash(buffer), item.sha256, key);
    if (!partial) {
      check.equal(portraits[key].sha256, item.sha256, key);
      check.equal(portraits[key].image_sha256, hash(portrait), key);
    }
    let lighting;
    if (item.furniture && !item.furniture.parent) {
      const light = readFileSync(
        resolve(directory, "preview", item.file.replace(/\.glb$/, ".light")),
      );
      check.equal(
        light.subarray(0, 32).toString("hex"),
        item.sha256,
        "Recompute furniture light for " + key,
      );
      check.equal(light.length, 40 + 2 * light.readUInt32LE(32) + light.readUInt32LE(36) ** 2, key);
      lighting = add(light);
    }
    const places = item.furniture
      ? [item.furniture.room ?? ["客厅", "Living room"]]
      : [...new Set(item.instances.map((id) => scene.instances.find((x) => x.id === id).area))].map(
          (i) => [scene.surfaces[i].name, scene.surfaces[i].en],
        );
    const stamp = item.furniture
      ? -1
      : scene.instances.findIndex((x) => x.id === item.instances[0] && x.motion === "free");
    return {
      ...item,
      key,
      places,
      stamp,
      lighting,
      decoration: accessory(key, buffer),
      parts: segments(buffer),
      image: add(portrait),
      extent: portraits?.[key]?.size_m,
      view: portraits?.[key]?.view_deg,
    };
  });
}
const models = loadModels(directory, manifest);
if (includeFurniture) {
  const furniture = resolve(directory, "../Cloud-Home-Furniture");
  models.push(...loadModels(furniture, JSON.parse(read(resolve(furniture, "library.json")))));
}
if (includeParts) {
  const directoryParts = resolve(directory, "../Cloud-Home-Parts");
  const index = JSON.parse(read(resolve(directoryParts, "library.json")));
  const byKey = new Map(models.map((obj) => [obj.key, obj]));
  for (const part of loadModels(directoryParts, index)) {
    const link = part.furniture.parent;
    const parent = byKey.get(link.asset);
    check.equal(parent.sha256, link.sha256, "Stale assembly " + link.asset);
    check.equal(part.key, "parts/" + link.asset.split("/")[1] + "/" + link.node);
    check.deepEqual(part.furniture.parts, [link.node]);
    check.equal(part.furniture.pivot, "center");
    check.ok(parent.furniture.parts.includes(link.node));
    parent.components ??= {};
    check.ok(!Object.hasOwn(parent.components, link.node));
    parent.components[link.node] = part;
  }
  for (const obj of models.filter((item) => item.furniture)) {
    const parts = Object.values(obj.components);
    check.equal(parts.length, obj.furniture.parts.length, obj.key);
    check.equal(
      parts.reduce((n, m) => n + m.triangles, 0),
      obj.triangles,
      obj.key,
    );
  }
}
const hero = [
  "camera",
  "sectional",
  "teapot",
  "cup",
  "lounge_chair",
  "stool",
  "remote",
  "hamper",
  "clock",
  "train",
  "tea",
  "book",
  "door",
  "drawer",
  "bottle",
  "vessel",
];
function rank(m) {
  const i = hero.indexOf(m.key.split("/")[1]);
  return i < 0 ? hero.length : i;
}
models.sort((a, b) => rank(a) - rank(b));

const source = await build({
  entryPoints: [resolve(dir, "view.js")],
  bundle: true,
  write: false,
  minify: true,
  format: "iife",
  target: "es2021",
  legalComments: "inline",
  charset: "utf8",
});
const safe = (text) => text.replace(/</g, "\\u003c");
const sourceCode = source.outputFiles[0].text.replace(/<\/script/gi, "<\\/script");
const payload = assets
  .map(
    (bytes, i) =>
      `<script type="application/octet-stream" id="piece-${i}">${bytes.toString("base64")}</script>`,
  )
  .join("\n");
const license = [
  read(resolve(root, "NOTICE.md")),
  read(resolve(root, "LICENSE")),
  "Three.js · https://threejs.org",
  read(resolve(dir, "node_modules/three/LICENSE")),
].join("\n\n");
const fields = {
  STYLE: read(resolve(dir, "view.css")),
  DATA: safe(JSON.stringify({ models, license, occlusion, scene: manifest.scene })),
  PACK: payload,
  VIEW: sourceCode,
};
const page = read(resolve(dir, "view.html")).replace(/<!--([A-Z]+)-->/g, (_, name) => fields[name]);
check.ok(!page.includes("undefined</script>"));
check.ok(!page.includes("/" + "Users/") && !page.includes("/" + "home/"));
writeFileSync(output, page);
console.log(
  models.length,
  "objects,",
  assets.length,
  "unique blocks,",
  Math.round(Buffer.byteLength(page) / 1048576),
  "MiB",
);
