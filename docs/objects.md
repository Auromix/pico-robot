# Cloud Home · household objects

The [release](https://github.com/Auromix/pico-robot/releases) includes `Cloud-Home-Objects.zip`. Pick any GLB and import it directly into a glTF 2.0 viewer, Blender or another scene. For a first inspection, try `household-camera.glb`, `household-teapot.glb` and `household-ottoman.glb` under a broad light. Look along the lens rings, the joint between handle and pot, and the ottoman piping at arm's length.

The pack has 31 self-contained models representing 38 interactive instances. It uses the same meshes as the app. Material constants, embedded surface maps, vertex shading and tangents travel with the object. Room lighting, reflections, support shadows and the robot stay in their own systems. Set up lights and an environment in the receiving scene. The editable room is a separate Blender file.

## Inspect the actual objects offline

Download `Cloud-Home.html` from the [same release](https://github.com/Auromix/pico-robot/releases). Save the page locally and open it in a current browser. Its images, renderer, collisions, interface and models are all embedded. Select **EN** for English. It works with networking turned off. Allow JavaScript and WebGL 2 for 3D. If a GPU context is unavailable you can still view studio renders and download individual files.

- Search by asset or room name in either language. Use the arrow keys to step through the results, drag to orbit, and double-click to reset. Use two fingers on a touch display to zoom and pan.
- **Model** imports the same GLB you can download. The viewer uses its own lighting and the scene's resting contact masks. **Studio** is a separate Cycles render of that GLB reimported into a new Blender scene. Neither view predicts headset frame rate or lighting.
- **Size** shows local mesh bounds, including handles and leaves. **Collision** overlays the simplified bodies used for physical contact. Try the cup to inspect the gap inside the handle. The joint control previews the kinematic limits. Springs are not simulated here and the ball joint uses one example axis.
- Download the GLB and its physics JSON separately. The JSON gives the digest for the matching GLB. Mass, damping and friction are simulation settings. These values are not measured material data.

## Scale and dynamics

- Lengths are metres, angles are radians, masses are kilograms. The mesh uses glTF's right-handed Y-up frame. The simulation uses right-handed Z-up. Convert a point, direction or pivot from simulation to glTF with `(x, z, -y)`.
- `library.json` maps asset IDs such as `household/camera` to file names, SHA-256 digests, instance IDs and physics parameters. The same physics entry is in `nodes[0].extras.picoRobot.asset` in each GLB.
- Keep the object's local origin when mounting it. Use `pivot` and `axis` where specified. A mesh's bounding box can include a spout or handle beyond its primary collider. Use the listed parts as collision proxies and the model for drawing.
- glTF viewers normally ignore the custom physics data. To simulate an item, map the collision shapes and constraints to your engine. The PICO app reads its compiled scene. Import new models at authoring time as described in the [repository guide](https://github.com/Auromix/pico-robot/blob/main/docs/authoring.md).
- Keep `LICENSE`, `NOTICE.md` and the texture provenance in `tools/author/maps.lock.json` with redistributed copies. All geometry here belongs to the authored household library. Robot datasets are separate.

## Rebuild from source

From the repository root with Python 3.12, run

```sh
python -m pip install -e '.[author]'
python tools/author/library.py
```

This reads the checked-in scene and writes `dist/Cloud-Home-Objects/` and `dist/Cloud-Home-Objects.zip`. It does not launch Unreal or Blender. Change `--scene` and `--out` to compile another pack.

To reproduce the optional viewer, also install Blender 4.5 LTS and Node.js with npm. From the repository root after the export, run

```sh
blender --background --factory-startup --python-exit-code 1 \
    -P tools/author/showroom.py -- --width 1440 --samples 84
npm ci --prefix tools/inspector --ignore-scripts
node tools/inspector/build.mjs
```

The Blender script verifies triangle counts and free-body support heights, then writes a studio portrait and bounds for each GLB. The builder checks the scene revision, model and image hashes and reconstructs each model byte for byte before writing `dist/Cloud-Home.html`. The optional viewer bundles [Three.js](https://threejs.org/) and includes its MIT licence under **Help**. The ZIP and the Unreal app are independent of this viewer.

For an optional browser test, make Playwright and Chromium available to Node and run `node tools/inspector/verify.cjs`. Set `BROWSER_CHANNEL=chrome` to use an installed Chrome. The test serves the file temporarily on loopback, turns off networking in the test context and exercises both the WebGL and image-only paths. It compares each downloaded model byte for byte with the source GLB, checks the exported physics and compares the displayed dimensions to Blender.

## 中文使用说明

下载 [Releases](https://github.com/Auromix/pico-robot/releases) 里的 `Cloud-Home.html`，可在浏览器中离线查看。按物品名或房间搜索，拖动旋转，双击复位。**外观** 直接读取可下载的 GLB，**棚拍** 是把同一个模型重新导入 Blender 后渲染的图片。查看器和头显使用各自的光照。浏览器需要开启 JavaScript 和 WebGL 2。没有可用的 WebGL 环境时仍可查看棚拍图、下载模型和参数。

**尺寸** 标注包含把手和枝叶的完整模型外轮廓，**碰撞体** 显示仿真中参与接触的简化几何。可以选择抽屉、冰箱门或回弹按钮，拖动滑块预览行程。这里仅演示关节运动，不求解受力或回弹。球关节沿一条示例轴预览。

需要整个模型库时，下载 `Cloud-Home-Objects.zip`。解压后可以单独导入任意一个 GLB。相机、茶壶和皮质脚凳分别适合检查金属、釉面和皮革的细节。模型沿用应用中的几何与材质输入，导入后需为新场景设置灯光与反射环境。

`library.json` 保留了资产编号、实例名、质量、尺寸、摩擦和适用的碰撞体与关节参数。同一份物理描述也写在每个 GLB 的节点附加数据中。单位为米、千克和弧度。把仿真坐标转换到 glTF 时，按 `(x, z, -y)` 转换位置、方向与转轴。普通查看器只会显示模型，物理引擎需要根据这些参数创建碰撞体和约束。
