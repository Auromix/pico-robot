import { createStage } from "./stage.js";

const $ = (id) => document.getElementById(id);
const { models, license, occlusion } = JSON.parse($("catalog").textContent);
const L = {
  home: ["云栖住宅", "Cloud Home"],
  library: ["资产库", "Objects"],
  all: ["全部", "All"],
  free: ["可摆放", "Movable"],
  mounted: ["活动机构", "Fixtures"],
  search: ["搜索物品或房间", "Find an object or room"],
  empty: ["没有匹配的物品", "No matching objects"],
  clear: ["清除筛选", "Clear filters"],
  help: ["使用说明", "Help"],
  model: ["外观", "Model"],
  contact: ["碰撞体", "Collision"],
  measure: ["尺寸", "Size"],
  photo: ["棚拍", "Studio"],
  save: ["下载 GLB", "Download GLB"],
  params: ["导出物理参数", "Export physics JSON"],
  plus: ["放大", "Zoom in"],
  minus: ["缩小", "Zoom out"],
  fit: ["复位视角", "Reset view"],
  previous: ["上一件", "Previous object"],
  next: ["下一件", "Next object"],
  close: ["关闭", "Close"],
  physics: ["物理属性", "Physics"],
  mesh: ["模型尺寸", "Mesh dimensions"],
  motion: ["运动方式", "Motion"],
  hinge: ["铰链", "Hinge"],
  slide: ["滑轨", "Slider"],
  fixed: ["固定", "Fixed"],
  ball: ["球关节", "Ball joint"],
  loose: ["自由刚体", "Free body"],
  spring: ["回弹滑轨", "Spring slider"],
  collide: ["碰撞体", "Colliders"],
  mass: ["质量", "Mass"],
  friction: ["滑动摩擦系数", "Friction"],
  drag: ["阻尼", "Damping"],
  faces: ["三角面", "Triangles"],
  width: ["宽度", "Width"],
  depth: ["深度", "Depth"],
  height: ["高度", "Height"],
  travel: ["预览位移", "Preview travel"],
  turn: ["预览转角", "Preview angle"],
  rest: ["归零", "Zero"],
  rotate: ["拖动旋转 · 滚轮缩放", "Drag to orbit · Scroll to zoom"],
  mobile: ["拖动旋转 · 双指缩放", "Drag to orbit · Pinch to zoom"],
  drawing: ["正在加载模型", "Loading model"],
  seen: ["Blender 离线渲染", "Blender studio render"],
  overlay: ["青绿色为碰撞形状", "Teal shows the collision shapes"],
  bounds: ["模型外轮廓 · 毫米", "Mesh bounds · mm"],
  unavailable: ["3D 视图不可用，已显示棚拍图", "3D unavailable. Showing the studio render."],
  how: [
    "拖动旋转，按住右键拖动平移，双击恢复视角。用左右方向键切换物品。触屏上可用双指平移或缩放。",
    "Drag to orbit, right-drag to pan and double-click to reset. Use the arrow keys to switch objects. Pan or zoom with two fingers on touch displays.",
  ],
  scope: [
    "外观展示应用使用的网格与材质。棚拍图用 Blender 重新导入同一份 GLB 后渲染。两种视图的灯光都与头显不同。碰撞体视图使用仿真的简化几何。滑块只预览关节运动，球关节沿示例轴旋转。",
    "The model uses the application's mesh and material inputs. Studio images are rendered from the exported GLBs in Blender. Both use lighting that differs from the headset. Collision shows simulation proxies. Sliders preview joint travel, using one reference axis for a ball joint.",
  ],
  axis: [
    "尺寸取物件自身坐标下的完整外接框，包含把手和枝叶。GLB 使用 Y 轴向上，物理参数使用 Z 轴向上，单位为米、千克、秒和弧度。",
    "Dimensions enclose the full local mesh, including handles and leaves. GLB is Y up. Physics JSON is Z up in metres, kilograms, seconds and radians.",
  ],
  licenses: ["开源许可和素材来源", "Licences and sources"],
};
let language = 0;
const t = (key) => L[key][language];
let selected,
  layer = "model",
  filter = "all",
  visible = [],
  active = 0,
  stage,
  ready = false,
  failed = false;
const physical = () => selected.physics;
const movement = () => physical().motion || "free";
const decimal = (n) =>
  new Intl.NumberFormat(language ? "en-US" : "zh-CN", { maximumFractionDigits: 2 }).format(n);
const scaled = (n, suffix) => decimal(n) + " " + suffix;
const mm = (n) => scaled(Math.round(n * 10000) / 10, "mm");
const angular = (n) => decimal((n * 180) / Math.PI) + "°";
const isJoint = () => physical().limits && physical().axis;
const motionLabel = () =>
  movement() === "free" ? t("loose") : physical().stiffness ? t("spring") : t(movement());
const urls = new Map();
const buttons = new Map();
function bytes(id) {
  const text = $("piece-" + id).textContent;
  if (Uint8Array.fromBase64) return Uint8Array.fromBase64(text);
  const binary = atob(text),
    data = new Uint8Array(binary.length);
  for (let i = 0; i < data.length; i++) data[i] = binary.charCodeAt(i);
  return data;
}
function extract(obj) {
  const data = new Uint8Array(obj.bytes);
  let offset = 0;
  for (const i of obj.parts) {
    const b = bytes(i);
    data.set(b, offset);
    offset += b.length;
  }
  if (data.length !== offset) throw Error("Invalid payload");
  return data.buffer;
}
function thumbnail(obj) {
  if (!urls.has(obj.key))
    urls.set(obj.key, URL.createObjectURL(new Blob([bytes(obj.image)], { type: "image/jpeg" })));
  return urls.get(obj.key);
}
function save(data, type, name) {
  const a = document.createElement("a");
  const url = URL.createObjectURL(new Blob([data], { type }));
  a.href = url;
  a.download = name;
  document.body.append(a);
  a.click();
  a.remove();
  setTimeout(() => URL.revokeObjectURL(url), 30000);
}
function label(obj) {
  return language ? obj.physics.en : obj.physics.name;
}
function caption(obj) {
  return obj.places.map((a) => a[language]).join(language ? ", " : "、");
}
function updatePaging() {
  const ix = visible.indexOf(selected);
  $("position").textContent =
    (ix < 0 ? "–" : String(ix + 1).padStart(2, "0")) + " / " + String(visible.length).padStart(2, "0");
  $("previous").disabled = $("next").disabled = visible.length < 2;
}
function scroll(obj) {
  const item = buttons.get(obj),
    rail = $("rail");
  if (!item || item.hidden) return;
  const a = item.getBoundingClientRect(),
    b = rail.getBoundingClientRect();
  if (a.left < b.left + 4) rail.scrollLeft -= b.left - a.left + 15;
  if (a.right > b.right - 4) rail.scrollLeft += a.right - b.right + 15;
  if (a.top < b.top + 4) rail.scrollTop -= b.top - a.top + 10;
  if (a.bottom > b.bottom - 4) rail.scrollTop += a.bottom - b.bottom + 12;
}
function populate() {
  for (const obj of models) {
    const button = document.createElement("button");
    button.className = "item";
    button.dataset.id = obj.key;
    const img = document.createElement("img");
    img.alt = "";
    img.loading = "lazy";
    img.decoding = "async";
    img.src = thumbnail(obj);
    button.append(img, document.createElement("span"));
    button.onclick = () => openItem(obj);
    buttons.set(obj, button);
    $("rail").append(button);
  }
}
function applyFilter(force = false) {
  const q = $("find").value.trim().toLowerCase();
  visible = models.filter((o) => {
    const free = (o.physics.motion || "free") === "free";
    const match = filter === "all" || (filter === "free" ? free : !free);
    const show =
      match &&
      [o.key, o.physics.name, o.physics.en, ...o.places.flat()].some((v) => v.toLowerCase().includes(q));
    buttons.get(o).hidden = !show;
    return show;
  });
  $("count").textContent = visible.length + " / " + models.length;
  $("empty").hidden = !!visible.length;
  $("rail").hidden = !visible.length;
  for (const b of $("filters").children)
    b.setAttribute("aria-pressed", String(b.dataset.filter === filter));
  if (force) {
    $("rail").scrollTop = $("rail").scrollLeft = 0;
  }
  if (visible.length && !visible.includes(selected)) openItem(visible[0]);
  else {
    updatePaging();
    if (visible.length && force) scroll(selected);
  }
}
function rows(el, data) {
  const nodes = [];
  for (const [what, value, word] of data) {
    const dt = document.createElement("dt"),
      dd = document.createElement("dd");
    dt.textContent = t(what);
    dd.textContent = value;
    if (word) dd.className = "word";
    nodes.push(dt, dd);
  }
  $(el).replaceChildren(...nodes);
}
function sizes() {
  const [a, b, c] = selected.extent || physical().size;
  rows("sizes", [
    ["width", mm(a)],
    ["depth", mm(b)],
    ["height", mm(c)],
    ["faces", decimal(selected.triangles)],
  ]);
}
function status() {
  const photo = layer === "photo";
  $("poster").hidden = !photo;
  $("tools").hidden = photo || !ready;
  $("joint").hidden = !isJoint() || photo || !ready;
  $("message").hidden = photo || ready;
  $("stage").setAttribute("aria-busy", String(!photo && !ready));
  $("message").textContent = t("drawing");
  $("tip").textContent = t(
    failed
      ? "unavailable"
      : photo
        ? "seen"
        : layer === "measure"
          ? "bounds"
          : layer === "contact"
            ? "overlay"
            : matchMedia("(pointer:coarse)").matches
              ? "mobile"
              : "rotate",
  );
  for (const b of $("mode").children) {
    b.setAttribute("aria-pressed", String(b.dataset.mode === layer));
    b.disabled = failed && b.dataset.mode !== "photo";
  }
}
function refresh() {
  const ph = physical();
  $("identifier").textContent = selected.key;
  $("name").textContent = label(selected);
  $("place").textContent = caption(selected);
  $("poster").alt = label(selected);
  $("poster").src = thumbnail(selected);
  document.title = label(selected) + " · " + t("home") + " · PICO Robot";
  const values = [
    ["motion", motionLabel(), true],
    ["mass", ph.mass < 1 ? scaled(ph.mass * 1000, "g") : scaled(ph.mass, "kg")],
    ["friction", decimal(ph.friction)],
    ["collide", String((ph.compound ? 0 : 1) + (ph.parts?.length || 0))],
  ];
  if (ph.damping != null) values.push(["drag", String(ph.damping)]);
  rows("values", values);
  sizes();
  if (isJoint()) {
    const distance = movement() === "slide";
    const units = distance ? mm : angular;
    $("jointlabel").textContent = t(distance ? "travel" : "turn");
    $("limit1").textContent = units(ph.limits[0]);
    $("limit2").textContent = units(ph.limits[1]);
    $("readout").textContent = units(Number($("angle").value));
  }
  for (const [o, b] of buttons) b.setAttribute("aria-current", String(o === selected));
  updatePaging();
  status();
}
async function openItem(obj) {
  if (obj === selected) return;
  const version = ++active;
  selected = obj;
  scroll(obj);
  $("angle").min = obj.physics.limits?.[0] ?? 0;
  $("angle").max = obj.physics.limits?.[1] ?? 1;
  $("angle").value = "0";
  ready = false;
  failed = !stage;
  if (failed) layer = "photo";
  refresh();
  if (!stage) return;
  try {
    const ext = await stage.open(obj, extract(obj));
    if (!ext || active !== version) return;
    // Both paths calculate bounds from the same GLB. Keep accurate mesh
    // extents even in development builds without the offline photo report.
    obj.extent = ext;
    ready = true;
    sizes();
    status();
  } catch (e) {
    if (active !== version) return;
    failed = true;
    console.error(e);
    changeLayer("photo");
  }
}
function changeLayer(next) {
  layer = next;
  stage?.mode(layer);
  status();
}
function languageChange() {
  document.documentElement.lang = language ? "en" : "zh-CN";
  $("language").textContent = language ? "中文" : "EN";
  $("find").placeholder = t("search");
  $("find").setAttribute("aria-label", t("search"));
  $("rail").parentElement.setAttribute("aria-label", t("library"));
  for (const el of document.querySelectorAll("[data-t]")) el.textContent = t(el.dataset.t);
  for (const n of ["fit", "plus", "minus", "previous", "next", "close"]) {
    $(n).setAttribute("aria-label", t(n));
    $(n).title = t(n);
  }
  for (const [item, b] of buttons) {
    b.lastChild.textContent = label(item);
    b.title = label(item) + " · " + caption(item);
  }
  if (selected) refresh();
}
function next(step) {
  if (visible.length > 1)
    openItem(visible[(visible.indexOf(selected) + step + visible.length) % visible.length]);
}
function angle(v) {
  const unit = movement() === "slide" ? mm : angular;
  $("readout").textContent = unit(v);
  stage?.move(v);
}
function filterBy(key) {
  filter = key;
  applyFilter(true);
}
$("language").onclick = () => {
  language = 1 - language;
  languageChange();
};
$("about").onclick = () => $("guide").showModal();
$("close").onclick = () => $("guide").close();
$("licenses").textContent = license;
$("find").oninput = () => applyFilter(true);
$("clear").onclick = () => {
  $("find").value = "";
  filterBy("all");
  $("find").focus();
};
for (const b of $("filters").children) b.onclick = () => filterBy(b.dataset.filter);
for (const b of $("mode").children) b.onclick = () => changeLayer(b.dataset.mode);
$("angle").oninput = () => angle(Number($("angle").value));
$("rest").onclick = () => {
  $("angle").value = "0";
  angle(0);
};
$("previous").onclick = () => next(-1);
$("next").onclick = () => next(1);
$("fit").onclick = () => stage?.fit();
$("plus").onclick = () => stage?.zoom(0.79);
$("minus").onclick = () => stage?.zoom(1.2658);
$("save").onclick = () => save(extract(selected), "model/gltf-binary", selected.file);
$("params").onclick = () =>
  save(
    JSON.stringify(
      {
        asset: selected.key,
        units: "m kg s rad",
        up: "Z",
        sha256: selected.sha256,
        physics: selected.physics,
      },
      null,
      2,
    ) + "\n",
    "application/json",
    selected.file.slice(0, -4) + ".json",
  );
document.addEventListener("keydown", (e) => {
  if (e.target.matches("input") || e.ctrlKey || e.altKey || e.shiftKey || e.metaKey || $("guide").open)
    return;
  if (["ArrowLeft", "ArrowRight"].includes(e.key)) {
    e.preventDefault();
    next(e.key === "ArrowRight" ? 1 : -1);
  }
});
try {
  stage = createStage($("viewport"), $("dimensions"), occlusion == null ? null : bytes(occlusion));
} catch (e) {
  console.warn("Using offline studio views.", e);
}
populate();
languageChange();
applyFilter();
