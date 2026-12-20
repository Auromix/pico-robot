// Make one self-contained page. Shared PNG/JPEG buffer views are stored just once.
// Reconstruct the exact original GLB on demand, including the digest in library.json.
import { build } from "esbuild";
import { createHash } from "node:crypto";
import { existsSync, readFileSync, writeFileSync } from "node:fs";
import { dirname, resolve } from "node:path";
import { fileURLToPath } from "node:url";
import { strict as check } from "node:assert";

const dir = dirname(fileURLToPath(import.meta.url));
const root = resolve(dir, "../..");
const directory = resolve(process.argv[2] || resolve(root, "dist/Cloud-Home-Objects"));
const output = resolve(process.argv[3] || resolve(root, "dist/Cloud-Home.html"));
const read = (file) => readFileSync(file, "utf8");
const manifest = JSON.parse(read(resolve(directory, "library.json")));
const scene = JSON.parse(read(resolve(root, "host/pico_robot/worlds.json")))[manifest.scene];
check.equal(scene.fingerprint, manifest.fingerprint, "Scene revision does not match GLB library");
const hash = (data) => createHash("sha256").update(data).digest("hex");
const assets = [];
const dictionary = new Map();
function add(bytes) {
  const digest = hash(bytes);
  if (!dictionary.has(digest)) {
    dictionary.set(digest, assets.length);
    assets.push(bytes);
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
  const spans = (gltf.images || [])
    .map((image) => {
      check.ok(!image.uri);
      const view = gltf.bufferViews[image.bufferView];
      return [28 + length + (view.byteOffset || 0), view.byteLength];
    })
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
const portraits = partial ? null : JSON.parse(read(resolve(directory, "preview/index.json")));
const models = Object.entries(manifest.models).map(([key, item]) => {
  check.match(item.file, /^[a-z0-9_-]+\.glb$/);
  const buffer = readFileSync(resolve(directory, item.file));
  const jpg = item.file.replace(/\.glb$/, ".jpg");
  const portrait = readFileSync(resolve(directory, "preview", jpg));
  check.equal(hash(buffer), item.sha256, key);
  if (!partial) {
    check.equal(portraits[key].sha256, item.sha256, key);
    check.equal(portraits[key].image_sha256, hash(portrait), key);
  }
  const places = [
    ...new Set(item.instances.map((id) => scene.instances.find((x) => x.id === id).area)),
  ].map((i) => [scene.surfaces[i].name, scene.surfaces[i].en]);
  const stamp = scene.instances.findIndex((x) => x.id === item.instances[0] && x.motion === "free");
  return {
    ...item,
    key,
    places,
    stamp,
    parts: segments(buffer),
    image: add(portrait),
    extent: portraits?.[key]?.size_m,
  };
});
const hero = [
  "camera",
  "teapot",
  "cup",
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
