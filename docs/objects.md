# Cloud Home · household objects

The [release](https://github.com/Auromix/pico-robot/releases) includes `Cloud-Home-Objects.zip`. Pick any GLB and import it directly into a glTF 2.0 viewer, Blender or another scene. For a first inspection, try `household-camera.glb`, `household-teapot.glb` and `household-ottoman.glb` under a broad light. Look along the lens rings, the joint between handle and pot, and the ottoman piping at arm's length.

The pack has 31 self-contained models representing 38 interactive instances. It uses the same meshes as the app. Material constants, embedded surface maps, vertex shading and tangents travel with the object. Room lighting, reflections, support shadows and the robot stay in their own systems. Set up lights and an environment in the receiving scene. The editable room is a separate Blender file.

| Pinch the neck | Turn the pepper mill over | Look inside the stone bowl |
| --- | --- | --- |
| ![Clay vase with olive branches](images/vessel.jpg) | ![Turned wood with brass adjuster](images/grinder.jpg) | ![Carved stone bowl](images/bowl.jpg) |

These are Blender Cycles renders of the exported GLBs with a studio backdrop. In the viewer choose **Collision** to see the 14 stacked cylinders on the flower vase and the cavity inside the stone bowl. Their radial profiles affect contact. The leaves, the mill's brass adjuster and its recessed cutter are visual details.

## Furniture and bedding

`Cloud-Home-Furniture.zip` contains 11 fixed assemblies with 95 named parts. Choose `furniture-sectional.glb` in Blender, expand the assembly in the Outliner and select `pillow_check`, `seat_1` or `throw`. Each has its own origin. The other assemblies are the lounge chair, coffee table, side table with flowers, lamp, planter, rug, dining set and three beds.

Select `sling_1` through `sling_6` to inspect the leather straps behind the lounge chair. The dining set contains a tabletop, two pedestals and six chairs. Each bed includes its own frame, headboard, mattress, duvet, woven runner and three pairs of pillows. Each size uses a separate drape. Resizing a complete bed in a viewer also scales the thickness of its piping and hems.

The root sits at the horizontal centre of the complete bounding box, on its lowest point. Each child pivots about the centre of its own mesh bounds. The assembly's `library.json` and `nodes[0].extras.picoRobot.furniture` supply the dimensions, names and original station placement. To recover a station point from an assembled glTF point `(x,y,z)`, convert it to `(x,-z,y)`, rotate around station Z by `yaw` radians and add `position`. Transform individual children to root space first.

These meshes are extracted from the fixed room geometry. The separate [room collision model](https://github.com/Auromix/pico-robot/blob/main/scenes/cloud_home/collision.json) remains in station coordinates. The furniture exports carry placement data only. To move fixed upholstery or a table in the app, revise the authored scene, update the supporting surfaces and collision shapes, then rebake its lighting. Unpack each archive in a separate directory. Each one has its own `library.json`.

### Reuse one part

`Cloud-Home-Parts.zip` provides the same 95 pieces as individual GLBs. For example, `part-sectional-pillow_check.glb` contains just the checked pillow, with its original geometry, woven fabric, piping, normals and centred pivot. The local orientation matches the sectional. No neighbouring cushions or shadows are included.

- In another scene, place its pivot where the centre of the pillow should be. The pivot is halfway up the model's local bounds.
- To replace the original node in a glTF application, verify `furniture.parent.sha256` against the complete GLB. Remove the named child from your own working copy and place the part under the same assembly at `furniture.parent.translation_y_up_m`. That offset already uses the parent's Y-up coordinate frame.
- To restore it directly into the Z-up station, use the part's own `furniture.position` and `yaw` with the point conversion above. This placement already includes the parent transform. For a movable version, separately specify mass and colliders in a scene library.

## Inspect the actual objects offline

Download `Cloud-Home.html` from the [same release](https://github.com/Auromix/pico-robot/releases). Save the page locally and open it in a current browser. Its images, renderer, collisions, interface and models are all embedded. Select **EN** for English. It works with networking turned off. Allow JavaScript and WebGL 2 for 3D. If a GPU context is unavailable you can still view studio renders and download individual files.

- Search by asset, part or room name in either language. A unique part match opens directly. Try `pillow_check` or `Riveted leather strap 4`. Use the arrow keys to step through the results, drag to orbit, and double-click to reset. Use two fingers on a touch display to zoom and pan.
- **Model** imports the same GLB you can download. The viewer uses its own lighting and the scene's resting contact masks. **Studio** is a separate Cycles render of that GLB reimported into a new Blender scene. Neither view predicts headset frame rate or lighting.
- In **Model**, select the sun icon or press **L**. Sweep the side light across the cushion or the lens ring to check relief and reflections. Press **L** again to restore the studio lights. This only changes the viewer.
- Choose **Clay vase → Remove stems** to examine the inside wall and the 256 mm body. Drag above the lip and check the opening with the side light. **Add stems** restores the 554.2 mm arrangement. The studio portrait and GLB download always contain the complete model.
- **Size** shows the bounds of the visible geometry, including handles and attached leaves. **Collision** overlays the simplified bodies used for physical contact. Try the cup to inspect the gap inside the handle. The joint control previews the kinematic limits. Springs are not simulated here and the ball joint uses one example axis.
- Under **Furniture**, open the sectional. Tap the check pillow in the 3D view, or select it from **Inspect a part**. Inspect the edge in **Size**. Open **Studio** to see the individual pillow with the same pivot. **Part GLB** and **Part placement JSON** download the selected piece and its coordinates. Press Esc or choose **Complete assembly** to see it in place and download the whole sectional. Selection and download also work in the image-only viewer.
- For interactive objects, download the GLB and its physics JSON separately. The JSON gives the digest for the matching GLB. Mass, damping and friction are simulation settings. These values are not measured material data.

## Scale and dynamics

- Lengths are metres, angles are radians, masses are kilograms. The mesh uses glTF's right-handed Y-up frame. The simulation uses right-handed Z-up. Convert a point, direction or pivot from simulation to glTF with `(x, z, -y)`.
- `library.json` maps asset IDs such as `household/camera` to file names, SHA-256 digests, instance IDs and physics parameters. The same physics entry is in `nodes[0].extras.picoRobot.asset` in each GLB.
- Multiple placements can share a model ID. The exporter checks each copy against the library and compares local triangles, surface parameters, texture coordinates and vertex data. Give variants different asset IDs if their mesh or material changes.
- Keep the object's local origin when mounting it. Use `pivot` and `axis` where specified. A mesh's bounding box can include a spout or handle beyond its primary collider. Use the listed parts as collision proxies and the model for drawing.
- glTF viewers normally ignore the custom physics data. To simulate an item, map the collision shapes and constraints to your engine. The PICO app reads its compiled scene. Import new models at authoring time as described in the [repository guide](https://github.com/Auromix/pico-robot/blob/main/docs/authoring.md).
- Keep `LICENSE`, `NOTICE.md` and the texture provenance in `tools/author/maps.lock.json` with redistributed copies. All geometry here belongs to the authored household library. Robot datasets are separate.

## Rebuild from source

From the repository root with Python 3.12, run

```sh
python -m pip install -e '.[author]'
python tools/author/library.py
python tools/author/furniture.py
python -m tools.author.components
python -m tools.author.check_models --parts
```

The exporters read the checked-in scene and write `dist/Cloud-Home-Objects/`, `dist/Cloud-Home-Furniture/` and `dist/Cloud-Home-Parts/` with their ZIP files. They run independently of Unreal and Blender. The last command reopens all three ZIP files, checks metadata and compares the GLBs with the compiled scene. It reverses the coordinate conversion and each part's placement, then checks positions within 3 μm, normals within one degree, triangle order, material assignments and texture coordinates. It resolves each part's local buffer and texture references and compares its mesh attributes, embedded images and material settings byte for byte with the same node in the complete assembly. To check downloaded archives from a matching tag, add `--folder /path/to/archives`. For another interactive pack specify `--scene` and `--out` on `library.py`. The furniture index belongs to the Cloud Home recipe. `furniture.py --index` rebuilds it from the Blender intermediate files and verifies the source triangles against `model.prscene`.

To reproduce the optional viewer, also install Blender 4.5 LTS and Node.js with npm. From the repository root after the export, run

```sh
blender --background --factory-startup --python-exit-code 1 \
    -P tools/author/showroom.py -- --width 1440 --samples 84
blender --background --factory-startup --python-exit-code 1 \
    -P tools/author/showroom.py -- --folder dist/Cloud-Home-Furniture --width 1800 --samples 112
blender --background --factory-startup --python-exit-code 1 \
    -P tools/author/showroom.py -- --folder dist/Cloud-Home-Parts --width 1280 --samples 88
python -m tools.author.studio_light
npm ci --prefix tools/inspector --ignore-scripts
node tools/inspector/build.mjs --parts
```

[Studio light](../tools/author/studio_light.py) calculates short-range occlusion for the complete furniture and again for each part in isolation. Returning to the full assembly restores the neighbours' shadows and the contact footprint under the furniture. These lighting buffers are used only by the viewer. The downloads contain the original unlit furniture materials.

The Blender script verifies triangle counts and free-body support heights, then writes a studio portrait and bounds for each GLB. The builder checks the scene revision, model and image hashes and reconstructs each model byte for byte before writing `dist/Cloud-Home.html`. The optional viewer bundles [Three.js](https://threejs.org/) and includes its MIT licence under **Help**. The ZIP and the Unreal app are independent of this viewer.

For an optional browser test, make Playwright and Chromium available to Node and run `node tools/inspector/verify.cjs --parts`. Set `BROWSER_CHANNEL=chrome` to use an installed Chrome. The test serves the file temporarily on loopback, turns off networking in the test context and exercises both the WebGL and image-only paths. It compares each downloaded model byte for byte with the source GLB, checks the exported physics and compares the displayed dimensions to Blender.

## 中文使用说明

下载 [Releases](https://github.com/Auromix/pico-robot/releases) 里的 `Cloud-Home.html`，可在浏览器中离线查看。按物品、部件或房间名称搜索，拖动旋转，双击复位。输入「格纹抱枕」或「铆接皮带 4」可直接打开部件。**外观** 直接读取可下载的 GLB，**棚拍** 是把同一个模型重新导入 Blender 后渲染的图片。查看器和头显使用各自的光照。浏览器需要开启 JavaScript 和 WebGL 2。没有可用的 WebGL 环境时仍可查看棚拍图、下载模型和参数。

在 **外观** 里点太阳图标或按 **L**，拖动光向滑块，可以观察侧光扫过抱枕织纹、陶杯釉面和镜头刻度的效果。再次点击恢复默认照明。下载的材质和贴图保持原样。

选择 **陶花瓶 → 取下花枝**，向下拖动视角查看瓶口和内壁，调节侧光看瓶身的凸纹。空瓶高 256 毫米，点 **插回花枝** 后总高 554.2 毫米。切换到棚拍会恢复完整插花，下载的 GLB 始终包含花枝。

**尺寸** 标注当前可见部分的外轮廓，**碰撞体** 显示仿真中参与接触的简化几何。可以选择抽屉、冰箱门或回弹按钮，拖动滑块预览行程。这里仅演示关节运动，不求解受力或回弹。球关节沿一条示例轴预览。

选择 **家具 → 羊毛转角沙发**，直接点沙发上的格纹抱枕、座垫或流苏盖毯，也可通过 **单独查看部件** 下拉框选择。按 Esc 或点 **整件家具** 返回。单独查看部件时，周围靠垫和坐垫投下的阴影会消失。尺寸、棚拍图、下载的 GLB 和摆放参数会跟随当前选择。点 **整件家具** 可切回整组下载。`Cloud-Home-Furniture.zip` 内有 11 组固定家具、95 个独立部件，另附原场景中的摆放位置和角度。餐桌旁的六把椅子、休闲椅背后的六条皮带，以及三张床上的枕头、被子和床尾毯都能分开看。这些部件在住宅中保持固定。

只需要单个抱枕时，可以点 **下载部件 GLB**。批量下载选 `Cloud-Home-Parts.zip`。每个部件都以自身包围盒中心为原点。挂回整件家具时，使用 `parent.translation_y_up_m` 中的相对位置。直接摆进仿真场景时，使用部件自己的 `position` 和 `yaw`，其中已包含整件家具的变换。若要让抱枕接受仿真中的抓取，需另行定义质量与碰撞体。

需要所有可交互模型时，下载 `Cloud-Home-Objects.zip`。解压后可以单独导入任意一个 GLB。相机、茶壶和皮质脚凳分别适合检查金属、釉面和皮革的细节。模型沿用应用中的几何与材质输入，导入后需为新场景设置灯光与反射环境。

`library.json` 保留了资产编号、实例名、质量、尺寸、摩擦和适用的碰撞体与关节参数。同一份物理描述也写在每个 GLB 的节点附加数据中。单位为米、千克和弧度。把仿真坐标转换到 glTF 时，按 `(x, z, -y)` 转换位置、方向与转轴。普通查看器只会显示模型，物理引擎需要根据这些参数创建碰撞体和约束。
