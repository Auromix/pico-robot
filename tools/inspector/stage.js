import * as T from "three";
import { OrbitControls } from "three/addons/controls/OrbitControls.js";
import { GLTFLoader } from "three/addons/loaders/GLTFLoader.js";
import { RoomEnvironment } from "three/addons/environments/RoomEnvironment.js";

const vec = (x, y, z) => new T.Vector3(x, y, z);
const convert = ([x, y, z]) => vec(x, z, -y);
const radians = T.MathUtils.degToRad;
const up = new T.Quaternion().setFromAxisAngle(vec(1, 0, 0), -Math.PI / 2);
const digital = (n) => +(n * 1000).toFixed(1);
const svgNS = "http://www.w3.org/2000/svg";

function dispose(root) {
  const removed = new Set();
  function drop(item) {
    if (item && !removed.has(item)) {
      removed.add(item);
      item.dispose?.();
      item.source?.data?.close?.();
    }
  }
  root.traverse((o) => {
    drop(o.geometry);
    for (const m of [o.material ?? []].flat()) {
      for (const value of Object.values(m)) if (value?.isTexture) drop(value);
      drop(m);
    }
  });
  root.removeFromParent();
}

// Render the same primitive shapes as the MJCF exporter. Local pitch, roll
// and yaw are extrinsic rotations about X, Y and Z in the robot's Z-up frame.
function proxies(physics) {
  const group = new T.Group();
  const parts = [...(physics.compound ? [] : [physics]), ...(physics.parts || [])];
  const surface = new T.MeshBasicMaterial({
    color: 0x1ebbb2,
    transparent: true,
    opacity: 0.22,
    depthWrite: false,
    side: T.DoubleSide,
    polygonOffset: true,
    polygonOffsetFactor: 1,
  });
  const ink = new T.LineBasicMaterial({
    color: 0x006967,
    transparent: true,
    opacity: 0.91,
    depthWrite: false,
  });
  for (const p of parts) {
    const [a, b, h] = p.size;
    const shape = p.shape || "box";
    const geometry =
      shape === "box"
        ? new T.BoxGeometry(a, b, h)
        : shape === "sphere"
          ? new T.SphereGeometry(a / 2, 20, 12)
          : shape === "capsule"
            ? new T.CapsuleGeometry(a / 2, Math.max(0, h - a), 6, 16)
            : new T.CylinderGeometry(a / 2, a / 2, h, 24);
    if (shape === "capsule" || shape === "cylinder") geometry.rotateX(Math.PI / 2);
    const body = new T.Mesh(geometry, surface);
    body.position.copy(convert(p.center || [0, 0, 0]));
    body.quaternion
      .setFromEuler(new T.Euler(p.pitch || 0, p.roll || 0, p.yaw || 0, "ZYX"))
      .premultiply(up);
    const edge = new T.EdgesGeometry(geometry, shape === "box" ? 20 : 10);
    const lines = new T.LineSegments(edge, ink);
    lines.renderOrder = 3;
    body.renderOrder = 2;
    body.add(lines);
    group.add(body);
  }
  return group;
}

function prepareMaterials(root) {
  root.traverse((o) => {
    if (o.isMesh) {
      o.castShadow = true;
      o.receiveShadow = true;
      for (const m of [o.material].flat()) {
        if (m.map) m.map.anisotropy = 4;
      }
    }
  });
}

// The exported modifiers are applied only to the in-memory inspection mesh.
// GLB downloads remain identical to the input file, with no neighbouring
// surfaces baked into any material.
function assemblyLight(loaded, bytes) {
  const view = new DataView(bytes.buffer, bytes.byteOffset, bytes.byteLength);
  const count = view.getUint32(32, true),
    tile = view.getUint32(36, true);
  const values = bytes.subarray(40, 40 + 2 * count);
  const map = bytes.subarray(40 + 2 * count);
  if (map.length !== tile * tile) throw Error("Invalid assembly lighting");
  const rgba = new Uint8Array(4 * map.length);
  for (let i = 0; i < map.length; ++i) rgba[i * 4 + 1] = map[i];
  const alpha = new T.DataTexture(rgba, tile, tile);
  alpha.flipY = true;
  alpha.generateMipmaps = true;
  alpha.magFilter = T.LinearFilter;
  alpha.minFilter = T.LinearMipmapLinearFilter;
  alpha.needsUpdate = true;
  let start = 0;
  const primitives = [];
  loaded.scene.traverse((o) => {
    if (!o.isMesh) return;
    const part = loaded.parser.associations.get(o);
    const length = o.geometry.getAttribute("position").count;
    const color = new T.Uint8BufferAttribute(new Uint8Array(length * 3), 3, true);
    o.geometry.setAttribute("color", color);
    for (const m of [o.material].flat()) m.vertexColors = true;
    primitives.push({ mesh: part.meshes, id: part.primitives, color });
  });
  primitives.sort((a, b) => a.mesh - b.mesh || a.id - b.id);
  for (const p of primitives) {
    p.start = start;
    start += p.color.count;
  }
  if (start !== count) throw Error("Mismatched lighting vertex count");
  return {
    alpha,
    update(alone) {
      for (const { start, color } of primitives) {
        for (let i = 0; i < color.count; ++i) {
          const visibility = values[2 * (start + i) + Number(alone)] / 255;
          const v = Math.round(255 * (0.32 + 0.68 * visibility ** 1.65));
          color.array.fill(v, i * 3, i * 3 + 3);
        }
        color.needsUpdate = true;
      }
    },
  };
}

// Only an unmoved primary pointer can peel a piece away from the full
// assembly. OrbitControls owns capture, including multi-finger gestures.
function inspectParts(canvas, camera, assembly, { inspect, hint }) {
  const ray = new T.Raycaster();
  const ndc = new T.Vector2();
  let press = null,
    hover = 0;
  function pick(x, y) {
    const group = assembly();
    if (!group) return "";
    const rect = canvas.getBoundingClientRect();
    ndc.set((2 * (x - rect.left)) / rect.width - 1, 1 - (2 * (y - rect.top)) / rect.height);
    if (Math.abs(ndc.x) > 1 || Math.abs(ndc.y) > 1) return "";
    camera.updateMatrixWorld();
    ray.setFromCamera(ndc, camera);
    // A part can have a child mesh for every glTF material primitive.
    let node = ray.intersectObject(group, true)[0]?.object;
    while (node && node.parent !== group) node = node.parent;
    return node?.name || "";
  }
  function clear() {
    cancelAnimationFrame(hover);
    hover = 0;
    press = null;
    canvas.classList.remove("pick");
    hint("");
  }
  function moved(e) {
    return (
      e.pointerId !== press.id ||
      Math.hypot(e.clientX - press.x, e.clientY - press.y) > press.tolerance
    );
  }
  canvas.addEventListener("pointerdown", (e) => {
    clear();
    if (!assembly() || !e.isPrimary || e.button !== 0) return;
    press = {
      id: e.pointerId,
      x: e.clientX,
      y: e.clientY,
      tolerance: e.pointerType === "touch" ? 9 : 4,
    };
  });
  canvas.addEventListener("pointermove", (e) => {
    if (press && moved(e)) clear();
    if (e.buttons || !assembly() || e.pointerType === "touch") return;
    cancelAnimationFrame(hover);
    hover = requestAnimationFrame(() => {
      const key = pick(e.clientX, e.clientY);
      canvas.classList.toggle("pick", !!key);
      hint(key, e.clientX, e.clientY);
    });
  });
  canvas.addEventListener("pointerup", (e) => {
    const key =
      press && !moved(e) && e.isPrimary && !e.buttons && e.button === 0
        ? pick(e.clientX, e.clientY)
        : "";
    clear();
    if (key) inspect(key);
  });
  for (const type of ["pointerleave", "pointercancel", "lostpointercapture", "wheel"]) {
    canvas.addEventListener(type, clear);
  }
  window.addEventListener("blur", clear);
  return clear;
}

export function createStage(node, overlay, occlusion, parts) {
  const renderer = new T.WebGLRenderer({
    alpha: true,
    antialias: true,
    preserveDrawingBuffer: false,
  });
  renderer.setClearColor(0, 0);
  renderer.toneMapping = T.ACESFilmicToneMapping;
  renderer.toneMappingExposure = 1.04;
  renderer.shadowMap.enabled = true;
  renderer.shadowMap.type = T.PCFShadowMap;
  const canvas = renderer.domElement;
  node.append(canvas);
  const scene = new T.Scene();
  const room = new RoomEnvironment();
  const generator = new T.PMREMGenerator(renderer);
  const environment = generator.fromScene(room, 0, 0.1, 100, { size: 128 });
  scene.environment = environment.texture;
  scene.environmentIntensity = 0.83;
  generator.dispose();
  room.dispose();

  const camera = new T.PerspectiveCamera(27, 1, 0.01, 100);
  camera.position.set(2, 1, 3);
  const orbit = new OrbitControls(camera, canvas);
  orbit.enablePan = true;
  orbit.enableDamping = false;
  orbit.screenSpacePanning = true;
  orbit.zoomSpeed = 1.1;
  const main = new T.DirectionalLight(0xfff1df, 2.25);
  main.position.set(-3.8, 6.2, 4.4);
  main.castShadow = true;
  main.shadow.mapSize.set(1024, 1024);
  Object.assign(main.shadow.camera, {
    left: -1.95,
    right: 1.95,
    top: 1.95,
    bottom: -1.95,
    near: 0.1,
    far: 15,
  });
  main.shadow.camera.updateProjectionMatrix();
  main.shadow.normalBias = 0.0015;
  main.shadow.bias = -0.00005;
  main.shadow.radius = 5;
  const edge = new T.DirectionalLight(0xdfeefa, 1.6);
  edge.position.set(2.3, 3.1, -4);
  const fill = new T.HemisphereLight(0xe6edff, 0xe8dac7, 0.48);
  const floor = new T.Mesh(
    new T.PlaneGeometry(22, 22),
    new T.ShadowMaterial({ opacity: 0.13, color: 0x0e2424, depthWrite: false }),
  );
  floor.rotation.x = -Math.PI / 2;
  floor.receiveShadow = true;
  scene.add(main, edge, fill, floor);
  // The same 8 × 8 cosine-weighted footprint atlas as the headset. One mask
  // per scene instance, even when several instances share the same GLB.
  const footprint = new T.Mesh(
    new T.PlaneGeometry(),
    new T.MeshBasicMaterial({
      color: 0x06171a,
      transparent: true,
      opacity: 0.55,
      depthWrite: false,
    }),
  );
  footprint.rotation.x = -Math.PI / 2;
  footprint.renderOrder = 1;
  scene.add(footprint);
  const baseShadow = new T.Mesh(footprint.geometry, footprint.material.clone());
  baseShadow.rotation.copy(footprint.rotation);
  baseShadow.renderOrder = 1;
  baseShadow.visible = false;
  baseShadow.material.opacity = 0.42;
  scene.add(baseShadow);
  let lighting = null;
  let azimuth = null;
  // A low key brings out tangent-space relief. Leave the mesh, finish,
  // tone curve and exposure untouched when rotating the inspection light.
  function relight(degrees = azimuth) {
    azimuth = degrees;
    const raking = degrees != null && layer === "model";
    if (raking) {
      const angle = radians(degrees);
      main.position.set(7.5 * Math.sin(angle), 2.7, 7.5 * Math.cos(angle));
    } else {
      main.position.set(-3.8, 6.2, 4.4);
    }
    main.intensity = raking ? 3.65 : 2.25;
    edge.intensity = raking ? 0.58 : 1.6;
    scene.environmentIntensity = (lighting ? 0.53 : 0.83) * (raking ? 0.67 : 1);
    fill.intensity = (lighting ? 0.25 : 0.48) * (raking ? 0.72 : 1);
    invalidate();
  }
  if (occlusion) {
    const url = URL.createObjectURL(new Blob([occlusion], { type: "image/png" }));
    const finish = () => {
      URL.revokeObjectURL(url);
      invalidate();
    };
    const atlas = new T.TextureLoader().load(url, finish, undefined, finish);
    atlas.repeat.set(1 / 8, 1 / 8);
    footprint.material.alphaMap = atlas;
  }
  const manager = new T.LoadingManager();
  manager.setURLModifier((url) => {
    if (!/^(?:data|blob):/.test(url))
      throw Error("The offline viewer accepts only embedded resources");
    return url;
  });
  const loader = new GLTFLoader(manager);
  const root = new T.Group(),
    joint = new T.Group(),
    body = new T.Group();
  scene.add(root);
  root.add(joint);
  joint.add(body);
  let model = null,
    focus = null,
    hulls = null,
    record = null,
    diameter = 1,
    extent = null,
    base = null,
    anchor = null;
  let layer = "model",
    serial = 0,
    frame = 0,
    pose = 0;
  let sweep = null;
  const isMeasure = () => layer === "measure";
  let assemblyView = null;
  const clearPick = inspectParts(
    canvas,
    camera,
    () =>
      model && model === focus && record.furniture?.parts.length > 1 && layer !== "photo"
        ? model.children[0]
        : null,
    parts,
  );
  const center = new T.Vector3();
  const size = new T.Vector3();

  function visibleBounds() {
    if (!record.decoration) return new T.Box3().setFromObject(focus, true);
    // Box3.setFromObject also measures hidden children. A removed branch
    // must not shift the orbit centre, reported size or camera fit.
    const box = new T.Box3();
    const p = new T.Vector3();
    focus.updateWorldMatrix(true, true);
    focus.traverseVisible((o) => {
      const points = o.geometry?.attributes.position;
      if (!points) return;
      for (let i = 0; i < points.count; i++)
        box.expandByPoint(p.fromBufferAttribute(points, i).applyMatrix4(o.matrixWorld));
    });
    return box;
  }
  function setCamera() {
    if (!model) return;
    // Use the portrait's front and elevation. A leather sling, for
    // example, should first open on the side showing its metal rivets.
    const isolated = focus !== model && record.components?.[focus.name];
    const [heading, b] = ((isolated && isolated.view) || record.view || [26, 21]).map(radians);
    const direction = vec(
      Math.sin(heading) * Math.cos(b),
      Math.sin(b),
      Math.cos(heading) * Math.cos(b),
    );
    const rot = new T.Quaternion()
      .setFromRotationMatrix(new T.Matrix4().lookAt(direction, vec(0, 0, 0), vec(0, 1, 0)))
      .invert();
    const narrow = node.clientWidth < 485;
    const fit = isMeasure() ? (narrow ? 0.62 : 0.68) : narrow ? 0.71 : 0.79;
    const maxH = Math.min(fit, 1 - (node.clientHeight < 490 ? 136 : 180) / node.clientHeight);
    const scale = Math.tan(radians(camera.fov) / 2);
    let distance = 1;
    const p = vec(0, 0, 0);
    const bounds = sweep ? new T.Box3().setFromPoints(sweep) : visibleBounds();
    bounds.getCenter(center);
    function fitVertex(point) {
      point.sub(center).applyQuaternion(rot);
      distance = Math.max(
        distance,
        point.z +
          Math.max(
            Math.abs(point.x) / camera.aspect / fit,
            Math.abs(point.y) / Math.max(0.36, maxH),
          ) /
            scale,
      );
    }
    if (sweep) for (const point of sweep) fitVertex(p.copy(point));
    else
      focus.traverseVisible((o) => {
        if (!o.geometry?.attributes?.position) return;
        const positions = o.geometry.attributes.position;
        for (let i = 0; i < positions.count; i++) {
          fitVertex(p.fromBufferAttribute(positions, i).applyMatrix4(o.matrixWorld));
        }
      });
    orbit.minDistance = Math.max(distance * 0.14, 0.3);
    orbit.maxDistance = distance * 4;
    orbit.target.copy(center);
    camera.position.copy(center).addScaledVector(direction, distance * 1.04);
    camera.lookAt(center);
    orbit.update();
    invalidate();
  }
  function resize() {
    const w = node.clientWidth,
      h = node.clientHeight;
    if (!w || !h) return;
    assemblyView = null;
    clearPick();
    // Narrow stitched edges can fall between pixels on standard-DPI panels.
    // Supersample small viewports, with a pixel budget for larger displays.
    const scale = Math.min(2, Math.max(1, Math.sqrt(3000000 / (w * h))));
    renderer.setDrawingBufferSize(w, h, scale);
    camera.aspect = w / h;
    camera.updateProjectionMatrix();
    setCamera();
    invalidate();
  }
  function measure() {
    overlay.replaceChildren();
    if (!isMeasure() || !model) return;
    const w = node.clientWidth,
      h = node.clientHeight;
    overlay.setAttribute("viewBox", `0 0 ${w} ${h}`);
    const project = (v) => {
      const p = body.localToWorld(v.clone()).project(camera);
      return [((1 + p.x) * w) / 2, ((1 - p.y) * h) / 2];
    };
    const point = (name, attrs, parent = overlay) => {
      const obj = document.createElementNS(svgNS, name);
      for (const [k, v] of Object.entries(attrs)) obj.setAttribute(k, v);
      parent.append(obj);
      return obj;
    };
    const c = body.worldToLocal(camera.position.clone());
    const coordinates = ["x", "y", "z"];
    const pos = extent.getSize(size);
    const top = extent.max,
      bottom = extent.min;
    const x = c.x < base.x ? bottom.x : top.x;
    const z = c.z < base.z ? bottom.z : top.z;
    const otherX = x === bottom.x ? top.x : bottom.x;
    const otherZ = z === bottom.z ? top.z : bottom.z;
    const y = c.y < base.y ? top.y : bottom.y;
    const origin = vec(x, y, z);
    const pairs = [
      [origin, vec(otherX, y, z)],
      [vec(otherX, bottom.y, z), vec(otherX, top.y, z)],
      [origin, vec(x, y, otherZ)],
    ];
    const labels = [];
    pairs.forEach(([a, b], i) => {
      const [x1, y1] = project(a),
        [x2, y2] = project(b);
      const length = Math.hypot(x2 - x1, y2 - y1);
      if (length < 8) return;
      point("line", { x1, y1, x2, y2 });
      for (const [cx, cy] of [
        [x1, y1],
        [x2, y2],
      ])
        point("circle", { cx, cy, r: 3.1 });
      const caption = digital(pos[coordinates[i]]) + " mm";
      const width = caption.length * 7.4 + 13;
      const midX = (x1 + x2) / 2,
        midY = (y1 + y2) / 2;
      const left = Math.min(w - width - 6, Math.max(6, midX - width / 2 + (i === 1 ? -23 : 0)));
      let dy = Math.max(87, Math.min(h - 66, midY + (i === 1 ? -3 : 17)));
      if (labels.some(([xx, yy]) => Math.abs(xx - left) < width && Math.abs(yy - dy) < 26))
        dy -= 28;
      labels.push([left, dy, width, caption]);
    });
    for (const [x, y, width, value] of labels) {
      point("rect", { x, y: y - 13, width, height: 24 });
      point("text", { x: x + width * 0.5, y: y + 3 }).textContent = value;
    }
  }
  function draw() {
    frame = 0;
    if (!model || layer === "photo") return;
    floor.visible = camera.position.y > floor.position.y + 0.003;
    baseShadow.visible = floor.visible && !!lighting && focus === model;
    footprint.visible = floor.visible && record.stamp >= 0 && !!footprint.material.alphaMap;
    renderer.render(scene, camera);
    measure();
  }
  function invalidate() {
    if (!frame) frame = requestAnimationFrame(draw);
  }
  function mode(next) {
    if (layer !== next) {
      clearPick();
      assemblyView = null;
    }
    const changed = isMeasure() !== (next === "measure");
    layer = next;
    relight();
    overlay.toggleAttribute("hidden", !isMeasure());
    node.hidden = layer === "photo";
    if (!model) return;
    hulls.visible = next === "contact";
    model.traverse((o) => {
      if (!o.isMesh) return;
      for (const m of [o.material].flat()) {
        m.transparent = hulls.visible;
        m.opacity = hulls.visible ? 0.23 : 1;
        m.depthWrite = !hulls.visible;
        m.needsUpdate = true;
      }
    });
    floor.material.opacity = hulls.visible ? 0.025 : record.stamp >= 0 ? 0.05 : 0.09;
    footprint.material.opacity = hulls.visible ? 0.07 : 0.55;
    if (changed && next !== "photo") setCamera();
    invalidate();
  }
  function setPose(value) {
    joint.position.copy(anchor);
    joint.quaternion.identity();
    const p = record.physics || record.furniture;
    if (p.axis) {
      const axis = convert(p.axis).normalize();
      if (p.motion === "slide") joint.position.addScaledVector(axis, value);
      else joint.quaternion.setFromAxisAngle(axis, value);
    }
    root.updateMatrixWorld(true);
  }
  // Frame the full motion once, keeping the camera fixed as the slider moves.
  // Otherwise translating a drawer and recentering the camera cancel out.
  function sweptCorners() {
    const { limits, axis, motion } = record.physics || record.furniture;
    if (!limits || !axis) return null;
    const n = motion === "slide" ? 1 : 32;
    const result = [];
    for (let i = 0; i <= n; i++) {
      setPose(T.MathUtils.lerp(limits[0], limits[1], i / n));
      for (let mask = 0; mask < 8; mask++) {
        const a = extent.min,
          b = extent.max;
        const v = vec(mask & 1 ? a.x : b.x, mask & 2 ? a.y : b.y, mask & 4 ? a.z : b.z);
        result.push(v.applyMatrix4(body.matrixWorld));
      }
    }
    return result;
  }
  function transform(value) {
    pose = value;
    setPose(value);
    invalidate();
  }
  async function open(item, raw, light) {
    clearPick();
    assemblyView = null;
    const id = ++serial;
    if (lighting) {
      lighting.alpha.dispose();
      baseShadow.material.alphaMap = null;
      baseShadow.visible = false;
      lighting = null;
    }
    if (model) {
      dispose(model);
      dispose(hulls);
      focus = model = hulls = null;
    }
    renderer.clear();
    overlay.replaceChildren();
    const loaded = await loader.parseAsync(raw, "");
    if (id !== serial) {
      dispose(loaded.scene);
      return false;
    }
    record = item;
    model = loaded.scene;
    prepareMaterials(model);
    if (item.decoration) {
      model.traverse((node) => {
        if (!node.isMesh) return;
        const index = loaded.parser.associations.get(node)?.primitives;
        const optional = item.decoration.optional[index];
        if (optional === undefined) throw Error("Missing surface binding");
        node.userData.optional = optional;
      });
    }
    // Light fabric facing a room full of bright cards needs detail
    // in the highlights, especially on the pale cushions.
    renderer.toneMappingExposure = light ? 0.68 : 1.04;
    if (light) {
      lighting = assemblyLight(loaded, light);
      baseShadow.material.alphaMap = lighting.alpha;
      baseShadow.material.needsUpdate = true;
    }
    anchor = convert(record.physics?.pivot || [0, 0, 0]);
    body.position.copy(anchor).negate();
    hulls = record.furniture ? new T.Group() : proxies(record.physics);
    body.add(hulls);
    return isolate();
  }
  function isolate(part = "", detached = false) {
    const item = record;
    clearPick();
    if (part && focus === model) {
      assemblyView = { eye: camera.position.clone(), aim: orbit.target.clone() };
    }
    model.removeFromParent();
    focus = part ? model.getObjectByName(part) : model;
    if (!focus) throw Error("Missing assembly node");
    if (record.furniture) {
      const assembly = model.children[0];
      for (const node of assembly.children) node.visible = !part || node === focus;
    }
    model.updateMatrixWorld(true);
    if (item.decoration) {
      model.traverse((o) => {
        if (o.isMesh) o.visible = !detached || !o.userData.optional;
      });
    }
    extent = visibleBounds();
    extent.getSize(size);
    base = extent.getCenter(new T.Vector3());
    diameter = Math.max(size.x, size.y, size.z);
    if (!(diameter > 0 && Number.isFinite(diameter))) throw Error("Invalid model size");
    const factor = 2 / diameter;
    root.scale.setScalar(factor);
    root.position.copy(base).multiplyScalar(-factor);
    body.add(model);
    floor.position.y = -size.y / diameter - 0.0007;
    if (lighting) {
      lighting.update(!!part);
      baseShadow.scale.set(factor * 2.11 * size.x, factor * 2.11 * size.z, 1);
      baseShadow.position.set(0, floor.position.y + 0.0001, 0);
    }
    if (footprint.material.alphaMap && item.stamp >= 0) {
      const [x, y] = item.physics.size;
      footprint.scale.set(factor * 2.11 * x, factor * 2.11 * y, 1);
      footprint.position.copy(root.position);
      footprint.position.y = floor.position.y + 0.0001;
      footprint.material.alphaMap.offset.set(
        (item.stamp % 8) / 8,
        (7 - Math.floor(item.stamp / 8)) / 8,
      );
    }
    sweep = sweptCorners();
    transform(0);
    mode(layer);
    setCamera();
    if (!part && assemblyView) {
      camera.position.copy(assemblyView.eye);
      orbit.target.copy(assemblyView.aim);
      orbit.update();
      assemblyView = null;
    }
    return [size.x, size.z, size.y];
  }
  function zoom(factor) {
    camera.position.sub(orbit.target).multiplyScalar(factor).add(orbit.target);
    orbit.update();
    invalidate();
  }
  orbit.addEventListener("change", invalidate);
  canvas.addEventListener("dblclick", setCamera);
  new ResizeObserver(resize).observe(node);
  resize();
  return {
    open,
    isolate,
    triangles: () => {
      let count = 0;
      focus.traverseVisible((o) => {
        if (o.isMesh)
          count += (o.geometry.index?.count ?? o.geometry.attributes.position.count) / 3;
      });
      return count;
    },
    mode,
    relight,
    zoom,
    fit: setCamera,
    move: (value) => {
      if (model && value !== pose) transform(value);
    },
  };
}
