import nodeTitles from "../author/part_names.json";
import { createStage } from "./stage.js";

const $ = (id) => document.getElementById(id);
const { models, license, occlusion } = JSON.parse($("catalog").textContent);
const L = {
  home: ["云栖住宅", "Cloud Home"],
  library: ["资产库", "Objects"],
  all: ["全部", "All"],
  free: ["可摆放", "Movable"],
  mounted: ["机构", "Joints"],
  furniture: ["家具", "Furniture"],
  assembly: ["家具结构", "Assembly"],
  pieces: ["部件数", "Parts"],
  isolate: ["单独查看部件", "Inspect a part"],
  inspect: ["点选部件 · 拖动旋转", "Select a part · Drag to orbit"],
  complete: ["整件家具", "Complete assembly"],
  saveAssembly: ["下载完整 GLB", "Full GLB"],
  saveNode: ["下载部件 GLB", "Part GLB"],
  exportNode: ["导出部件位置", "Part placement JSON"],
  exportAssembly: ["导出部件与摆放参数", "Export placement JSON"],
  partSize: ["部件尺寸", "Part dimensions"],
  partFaces: ["部件三角面", "Part triangles"],
  search: ["搜索物品、部件或房间", "Find objects, parts or rooms"],
  empty: ["没有匹配的物品", "No matching objects"],
  clear: ["清除筛选", "Clear filters"],
  help: ["使用说明", "Help"],
  model: ["外观", "Model"],
  contact: ["碰撞体", "Collision"],
  measure: ["尺寸", "Size"],
  photo: ["棚拍", "Studio"],
  save: ["下载 GLB", "Download GLB"],
  params: ["导出物理参数", "Export physics JSON"],
  sun: ["移动侧光 (L)", "Raking light (L)"],
  azimuth: ["光向", "Angle"],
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
    "拖动旋转，按住右键拖动平移，双击恢复视角。用左右方向键切换物品。触屏上可用双指平移或缩放。点太阳图标或按 L，拖动光向滑块观察织纹、釉面和金属高光。再次点按恢复默认照明。",
    "Drag to orbit, right-drag to pan and double-click to reset. Use the arrow keys to switch objects. Pan or zoom with two fingers on touch displays. Tap the sun icon or press L, then move the light to inspect weave, glaze and metal. Tap again to restore the studio lighting.",
  ],
  scope: [
    "外观展示应用使用的网格与材质。棚拍图用 Blender 重新导入同一份 GLB 后渲染。两种视图的灯光都与头显不同。碰撞体视图使用仿真的简化几何。滑块只预览关节运动，球关节沿示例轴旋转。",
    "The model uses the application's mesh and material inputs. Studio images are rendered from the exported GLBs in Blender. Both use lighting that differs from the headset. Collision shows simulation proxies. Sliders preview joint travel, using one reference axis for a ball joint.",
  ],
  axis: [
    "在整件家具上点选部件即可放大。点左下角的「整件家具」或按 Esc 返回。家具在住宅中固定。按按钮上的标识下载当前部件或整件家具。部件的位置文件附有原始装配偏移。尺寸取物件自身坐标下的完整外接框，包含把手和枝叶。GLB 使用 Y 轴向上，物理参数使用 Z 轴向上，单位为米、千克、秒和弧度。",
    "Tap any part of a multi-part item to inspect it. Use Complete assembly or Esc to return. Furniture stays fixed in the home. The download button identifies the part or full assembly. A separate part carries its offset in the original assembly. Dimensions enclose the full local mesh, including handles and leaves. GLB is Y up. Physics JSON is Z up in metres, kilograms, seconds and radians.",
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
const physical = () => selected.physics || selected.furniture;
const matchedParts = new Map();
let sideLight = false;
let section = "";
let detached = false;
let sectionDimensions = null;
const current = () => selected.components?.[section] ?? selected;
function nodeLabel(key) {
  const stem = key.replace(/_\d+$/, "");
  const number = key.slice(stem.length + 1);
  return (nodeTitles[stem]?.[language] || stem) + (number ? " " + number : "");
}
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
  const data = obj.physics || obj.furniture;
  return language ? data.en : data.name;
}
function caption(obj) {
  return obj.places.map((a) => a[language]).join(language ? ", " : "、");
}
function updatePaging() {
  const ix = visible.indexOf(selected);
  $("position").textContent =
    (ix < 0 ? "–" : String(ix + 1).padStart(2, "0")) +
    " / " +
    String(visible.length).padStart(2, "0");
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
  matchedParts.clear();
  const matches = (strings) => strings.some((s) => s.toLowerCase().includes(q));
  visible = models.filter((o) => {
    const data = o.physics || o.furniture;
    const group = o.furniture
      ? "furniture"
      : (data.motion || "free") === "free"
        ? "free"
        : "motion";
    const match = filter === "all" || filter === group;
    const whole = match && matches([o.key, data.name, data.en, ...o.places.flat()]);
    const parts =
      match && !whole
        ? (o.furniture?.parts || []).filter((name) => {
            const piece = o.components?.[name];
            return matches(
              piece
                ? [name, piece.key, piece.furniture.name, piece.furniture.en]
                : [name, ...(nodeTitles[name.replace(/_\d+$/, "")] || [])],
            );
          })
        : [];
    if (o.components && parts.length === 1) matchedParts.set(o, parts[0]);
    const show = whole || !!parts.length;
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
    if (visible.length && force) {
      const target = matchedParts.get(selected) ?? "";
      if (target !== section) selectPart(target);
      scroll(selected);
    }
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
  const item = current();
  const [a, b, c] = sectionDimensions || item.extent || item.furniture?.size || physical().size;
  $("measureTitle").textContent = t(section ? "partSize" : "mesh");
  rows("sizes", [
    ["width", mm(a)],
    ["depth", mm(b)],
    ["height", mm(c)],
    [
      section ? "partFaces" : "faces",
      decimal((section || detached) && ready ? stage.triangles() : item.triangles),
    ],
  ]);
}
function status() {
  const photo = layer === "photo";
  $("poster").hidden = !photo;
  $("tools").hidden = photo || !ready;
  $("sun").hidden = layer !== "model";
  $("lightBox").hidden = layer !== "model" || !sideLight;
  const inspect = selected.components
    ? ready || failed
    : ready && !photo && selected.furniture?.parts.length > 1;
  $("nodes").hidden = !inspect;
  $("whole").hidden = !section || !inspect;
  $("inspected").textContent = section ? nodeLabel(section) : "";
  const trim = selected.decoration;
  $("dressing").hidden = !trim || !ready || photo;
  $("dressing").textContent = trim ? (detached ? trim.attach : trim.remove)[language] : "";
  $("tip").parentElement.hidden = !$("whole").hidden || !$("dressing").hidden;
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
            : !$("nodes").hidden
              ? "inspect"
              : matchMedia("(pointer:coarse)").matches
                ? "mobile"
                : "rotate",
  );
  for (const b of $("mode").children) {
    b.setAttribute("aria-pressed", String(b.dataset.mode === layer));
    b.hidden = !!selected.furniture && b.dataset.mode === "contact";
    b.disabled = b.hidden || (failed && b.dataset.mode !== "photo");
  }
}
function refresh() {
  const ph = physical();
  const item = current();
  const part = item !== selected;
  $("identifier").textContent = item.key;
  $("name").textContent = label(item);
  $("place").textContent = (part ? label(selected) + " · " : "") + caption(selected);
  $("poster").alt = label(item);
  $("poster").src = thumbnail(item);
  document.title = label(item) + " · " + t("home") + " · PICO Robot";
  $("properties").textContent = t(selected.furniture ? "assembly" : "physics");
  $("params").textContent = t(
    part ? "exportNode" : selected.furniture ? "exportAssembly" : "params",
  );
  $("save").querySelector("span").textContent = t(
    part ? "saveNode" : selected.furniture || detached ? "saveAssembly" : "save",
  );
  if (selected.furniture) {
    $("node").replaceChildren(
      new Option(t("complete"), ""),
      ...ph.parts.map((name) => new Option(nodeLabel(name), name)),
    );
    $("node").value = section;
  }
  const values = selected.furniture
    ? [
        ["motion", t("fixed"), true],
        ["pieces", String(ph.parts.length)],
      ]
    : [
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
function applyPartMatch() {
  const part = matchedParts.get(selected);
  if (part && section !== part) selectPart(part);
}
async function openItem(obj) {
  if (obj === selected) {
    applyPartMatch();
    return;
  }
  const version = ++active;
  selected = obj;
  detached = false;
  section = "";
  sectionDimensions = null;
  if (obj.furniture && layer === "contact") {
    layer = "model";
    stage?.mode(layer);
  }
  scroll(obj);
  $("angle").min = physical().limits?.[0] ?? 0;
  $("angle").max = physical().limits?.[1] ?? 1;
  $("angle").value = "0";
  ready = false;
  failed = !stage;
  if (failed) layer = "photo";
  refresh();
  if (!stage) {
    applyPartMatch();
    return;
  }
  try {
    const ext = await stage.open(
      obj,
      extract(obj),
      obj.lighting == null ? null : bytes(obj.lighting),
    );
    if (!ext || active !== version) return;
    // Both paths calculate bounds from the same GLB. Keep accurate mesh
    // extents even in development builds without the offline photo report.
    obj.extent = ext;
    ready = true;
    applyPartMatch();
    sizes();
    status();
  } catch (e) {
    if (active !== version) return;
    failed = true;
    console.error(e);
    changeLayer("photo");
    applyPartMatch();
  }
}
function selectPart(name) {
  if (
    !selected.furniture ||
    (!ready && !failed) ||
    (layer === "photo" && !selected.components) ||
    (name && !physical().parts.includes(name))
  )
    return;
  section = name;
  sectionDimensions = ready ? stage.isolate(name) : null;
  refresh();
}
function dress(off) {
  if (!ready || !selected.decoration) return;
  detached = off;
  sectionDimensions = stage.isolate("", off);
  refresh();
}
$("dressing").onclick = () => dress(!detached);
$("whole").onclick = () => selectPart("");
function hintPart(key, x, y) {
  const hint = $("partHint");
  hint.hidden = !key || !selected?.furniture || !ready || !!section;
  if (hint.hidden) return;
  hint.textContent = nodeLabel(key);
  const box = $("viewport").getBoundingClientRect();
  hint.style.left =
    Math.max(6, Math.min(box.width - hint.offsetWidth - 6, x - box.left + 14)) + "px";
  hint.style.top = Math.max(6, y - box.top - hint.offsetHeight - 12) + "px";
}
$("node").onchange = () => selectPart($("node").value);
function changeLayer(next) {
  if (next === "photo" && detached) dress(false);
  if (next === "photo" && section && !selected.components) selectPart("");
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
  for (const n of ["fit", "plus", "minus", "previous", "next", "close", "sun"]) {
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
function aimLight() {
  const degrees = Number($("lightAngle").value);
  $("lightReadout").textContent = degrees + "°";
  $("lightAngle").setAttribute("aria-valuetext", degrees + "°");
  stage?.relight(sideLight ? degrees : null);
}
function toggleLight() {
  if (!ready || layer !== "model") return;
  sideLight = !sideLight;
  $("sun").setAttribute("aria-pressed", String(sideLight));
  aimLight();
  status();
}
$("sun").onclick = toggleLight;
$("lightAngle").oninput = aimLight;
$("fit").onclick = () => stage?.fit();
$("plus").onclick = () => stage?.zoom(0.79);
$("minus").onclick = () => stage?.zoom(1.2658);
$("save").onclick = () => {
  const item = current();
  save(extract(item), "model/gltf-binary", item.file);
};
$("params").onclick = () => {
  const item = current();
  save(
    JSON.stringify(
      {
        asset: item.key,
        units: "m kg s rad",
        up: "Z",
        sha256: item.sha256,
        physics: item.physics,
        furniture: item.furniture,
      },
      null,
      2,
    ) + "\n",
    "application/json",
    item.file.slice(0, -4) + ".json",
  );
};
document.addEventListener("keydown", (e) => {
  if (
    (e.target.matches("input") && !(e.target === $("lightAngle") && e.key === "l")) ||
    (e.target.matches("select") && e.key !== "Escape") ||
    e.ctrlKey ||
    e.altKey ||
    e.shiftKey ||
    e.metaKey ||
    $("guide").open
  )
    return;
  if (e.key.toLowerCase() === "l" && !e.repeat) toggleLight();
  if (e.key === "Escape" && section) {
    e.preventDefault();
    selectPart("");
  }
  if (["ArrowLeft", "ArrowRight"].includes(e.key)) {
    e.preventDefault();
    next(e.key === "ArrowRight" ? 1 : -1);
  }
});
try {
  stage = createStage($("viewport"), $("dimensions"), occlusion == null ? null : bytes(occlusion), {
    inspect: selectPart,
    hint: hintPart,
  });
} catch (e) {
  console.warn("Using offline studio views.", e);
}
$("fixedFilter").hidden = !models.some((item) => item.furniture);
populate();
languageChange();
applyFilter();
