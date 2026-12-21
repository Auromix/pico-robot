# Cloud Home · authoring guide

The [release](https://github.com/Auromix/pico-robot/releases) includes the editable Blender master. Open it in Blender 4.5 LTS and use the `salon`, `seat` and `rangefinder` cameras to inspect the home at three different distances. The master uses metric units and packed image files. The head-mounted app reads the compiled pack in [scenes/cloud_home](../scenes/cloud_home).

For independent objects such as the rangefinder, porcelain pot or laundry basket, see the [GLB object library](objects.md). It can be generated from the checked-in pack without a bake.

## Edit the Blender file

The release file `Cloud-Home.blend` has three collections for selecting individual objects. All measurements are in metres. Use the Outliner to select a parent, or click a visible mesh directly.

- **01 · Furniture** has 11 assembly roots. Move the sectional root to shift all 24 pieces together. Select `sectional/pillow_check` to rotate just the check cushion around its own centre. Other examples include the chair frame, the throw and the side-table flowers.
- **02 · Movable** has 27 meshes. A camera lens, housing and dials move together. Materials remain individually editable in each mesh's slots.
- **03 · Mechanisms** has 11 mounted objects. A cabinet door rotates around its hinge, a drawer moves along its guide, and the button travels 9 mm. The local transforms of the four slides and six hinges have travel limits. The lamp can rotate about its ball pivot. Spring forces, contacts and gravity are simulated in the app.

These collections are for editing and rendering. The app still treats the 11 large furniture assemblies as fixed and permits rearrangement of the 27 free bodies. Saving the Blender file does not change the app's scene, baked lighting or collisions.

The bake intermediate `dist/cloud_home/Cloud Home.blend` is grouped by draw material. [editable.py](../tools/author/editable.py) builds `dist/Cloud-Home.blend` from it and the furniture index. It reopens the result, checks repositioned triangle corners, materials and UVs, and exercises both stops of each slide and hinge. Recreate just the artist file with `"$BLENDER" -b --factory-startup --python-exit-code 1 -P tools/author/editable.py` after the regular authoring build.

## Where to make a change

| Change | Source |
| --- | --- |
| Plan, architecture, solid obstacles | [home.py](../tools/author/home.py), [design.py](../tools/author/design.py) |
| Upholstery, throw, small folds and piping | [salon.py](../tools/author/salon.py), [tailor.py](../tools/author/tailor.py), [upholstery.py](../tools/author/upholstery.py), [welts.py](../tools/author/welts.py) |
| Plant growth, leaf curl, stems | [botanical.py](../tools/author/botanical.py) |
| Rigid objects, handles and moving panels | [household.py](../tools/author/household.py), [objects.py](../tools/author/objects.py), [collection.py](../tools/author/collection.py) |
| Labels, books and small hardware | [bindery.py](../tools/author/bindery.py), [print.svg](../tools/author/print.svg), [glaze.cpp](../tools/author/glaze.cpp) |
| Surface and lighting decisions | [palette.py](../tools/author/palette.py), [lighting.py](../tools/author/lighting.py), [surface.hlsl](../unreal/Tools/surface.hlsl) |
| Instance initial placement, camera stops, allowed surfaces | [scene.json](../scenes/cloud_home/scene.json) |
| Mass, friction, shapes, joints, stiffness | [household.json](../assets/household.json) |

A designer can change materials and geometry in the Blender file for independent rendering. The reproducible mobile build starts from the scripts and manifests. To retain an edit in the app, change the source recipe or supply matching exported arrays and regenerate the derived files. Compiling the recipe again replaces the generated project under `dist`. Save personal edits elsewhere.

## Rebuild the home

To compile the app from the checked-in pack, skip this section and use [Build](build.md). To reproduce the authoring pipeline, install Python 3.12, Blender 4.5 LTS, a C++20 compiler with zlib and the [Open Image Denoise SDK](https://www.openimagedenoise.org/) with the RTLightmap filter. The reference bake used the standalone Open Image Denoise 2.5.1 SDK on Apple silicon. Blender's bundled 2.3.3 library rejected the RTLightmap filter in our setup. The built-in renderer can run on CPU. The bake tries Metal, OptiX, CUDA or HIP first. Use enough disk space for intermediate linear-light buffers and an editable copy.

```sh
python -m pip install -e '.[author,newton,test]'
export BLENDER=/Applications/Blender.app/Contents/MacOS/Blender
export OIDN_ROOT="$HOME/opt/oidn"
mkdir -p build
python tools/author/print_atlas.py
python tools/author/bindery.py
c++ -std=c++20 -O3 tools/author/glaze.cpp -lz -o build/glaze
build/glaze
PICO_BAKE_SAMPLES=1152 tools/author/compile.sh
python tools/native/models.py
unreal/Tools/build.sh editor
unreal/Tools/build.sh assets
```

Set `BLENDER` and `OIDN_ROOT` for your machine. The filter can also be supplied as a prebuilt executable in `OIDN_FILTER`. Use `PICO_BAKE_SAMPLES=32` for a quicker local draft. Lower sample counts can leave mottled walls. Different GPUs, triangulation order or sampling noise can change output bytes. Commit all related assets together.

The source maps in [maps.lock.json](../tools/author/maps.lock.json) have individual URLs, authorship pages, sizes and SHA-256 digests. `member` selects a file inside a source archive. Restore the optional sky from the pinned HDR using `"$BLENDER" -b --factory-startup -P tools/author/sky.py -- path/to/shanghai_riverside_4k.hdr` after creating `dist/cloud_home`. The converted sky ships with the repository. See [Notices](../NOTICE.md) before adding assets.

## What gets baked

1. [cloud_home.py](../tools/author/cloud_home.py) builds the component list and static colliders. [scenes.py](../tools/scenes.py) compiles a shared scene fingerprint. A mesh section is either static or bound to one physics instance in local coordinates.
2. [studio.py](../tools/author/studio.py) tessellates curves, bevels, soft furnishings and printed matter, writes the packed master and saves surface coordinates and indexed triangles. [unwrap.py](../tools/author/unwrap.py) builds a separate xatlas UV set on static geometry. [charts.py](../tools/author/charts.py) checks that each lightmap corner still belongs to the original triangle.
3. A single room panorama supplies broad reflections. Cycles traces direct and indirect diffuse light for the fixed surfaces at 4096 × 4096 with movable bodies hidden. Denoising runs before tone encoding. No moved prop leaves a permanent contact shadow behind.
4. [export.py](../tools/author/export.py) batches static sections by spatial zone and material, preserving separate bodies. [supports.py](../tools/author/supports.py) traces a cosine-weighted hemisphere under each free body, with 256 rays per sample. The optional 8 × 8 atlas stores one 128 × 128 tile per instance in manifest order. Green stores mean occlusion. Red and blue store the mean plus its horizontal X and Y moments. The material projects the incident light gradient into the same frame. A grayscale map still provides the mean. A moving footprint turns with the object and fades into a soft projection as the body tips or lifts. The object material also receives a plane in local coordinates. Downward-facing surfaces near a tabletop lose indirect light. This shading changes neither collision nor contact forces.
5. [field.py](../tools/author/field.py) traces 384 directions per probe through the furnished shell. The renderer interpolates local lighting for each moving component. The headset uses the baked room, a shared reflection probe and local contact shading. Changes to doors and furnishings do not retrace global illumination.
6. [review.py](../tools/author/review.py) checks that the Blender master has packed textures, consistent units, vertex positions, triangles, motion bindings and UVs. A camera render is optional.

```sh
"$BLENDER" -b --factory-startup -t 5 --python-exit-code 1 \
  -P tools/author/review.py -- --width 1920 --samples 112 \
  --render salon seat weft binding petals reading coffee rangefinder clock touch playroom fold
```

For the sectional, change the cushion width, depth and rise in the recipe. [upholstery.py](../tools/author/upholstery.py) generates the rolled edge and piping from the same loop. Each segment of the 4.9 mm cord must match an actual mesh edge. The cord is too narrow for its own stable lightmap islands. [welts.py](../tools/author/welts.py) takes both endpoints from one adjacent cloth triangle, favouring the upward-facing side. Preserve `light_from` and the radius when editing. Recheck `tests/test_welts.py` and inspect `weft` at close range after baking. This treatment changes only diffuse lighting. Geometry, normal and material still belong to the cord.

The throw is cut against the actual deformed chaise cushion. Its two layers follow a shared tangent around the rail and hang freely after the turn. [assembly.py](../tools/author/assembly.py) checks for intersections with the seat and base, checks the books against the vase and verifies the support heights of the furniture and reading stack. A change in floor or rug height requires matching changes to the recipe and the expected support planes. The 6.4 mm hem follows the outer row of the drape. Use the `binding` and `petals` cameras for inspection. The side table, hardback books and lamp are defined in [reading.py](../tools/author/reading.py). The flowers are procedural meshes built from individually curved petals, florets and stems. The [white cosmos photograph](https://www.gardensonline.com.au/GardenShed/PlantFinder/Show_3937.aspx) served as a shape reference only.

In the bedrooms, [bedlinen.py](../tools/author/bedlinen.py) samples the duvet and runner at matching knots including the rolled edges and four woven bands. The two layers share folds along the shoulder, with their own offsets through the bend. Change the size and facing in [home.py](../tools/author/home.py), check the foot pads against the rug and floor, then review the `fold`, `primary`, `guest` and `playroom` cameras. Test all three widths with `tests/test_bedlinen.py`. These are static meshes.

Review the surfaces at the default view and within arm’s reach. Check stitching, type orientation, handles, glossy highlights, silhouette and contact against the supporting plane. Repeat on the mobile renderer. A Cycles still cannot establish on-device antialiasing or performance.

### Extract a fixed furniture assembly

[The living room recipe](../tools/author/salon.py) calls `d.mark("assembly/node")` before a named set of forms. End a run with `d.mark()`. Markers are independent of shaders, baked lighting and collision. Blender saves the face count per form in `dist/cloud_home/faces.json`. [The index builder](../tools/author/furniture.py) follows each form through batching and checks its unquantized positions against the compiled mesh. The checked-in [index](../scenes/cloud_home/furniture.json) binds those ranges to a SHA-256 digest, so swapping the source mesh requires rebuilding the index. The in-app renderer uses the same draw batches whether or not the furniture is exported.

### How the renderer hides distant rooms

[Partitions](../core/include/picorobot/partitions.hpp) looks for pairs of opaque, fixed triangles covering a full upright rectangle. They must have matching extents and facing, and must leave no hole. The two faces can be separated in the index buffer. Opaque sections use `kind=0`. Keep transparent surfaces, doors and movable artwork out of this class.

Visibility uses the actual bounds of each draw section. The viewer includes a 16 cm margin around the last head position. A 3.5 cm movement forces a new calculation. A moving item or robot link is checked when its transform changes. A section stays visible whenever a line of sight might pass through a doorway or around a frame. This affects rendering only. Culling has no effect on collision, light transport or the simulation clock.

Use separate zone IDs for rooms divided by walls. Group objects that share the same view and material in the same zone. Large components spanning several rooms may defeat the conservative bounds test. Geometry without eligible opaque surfaces remains visible to the engine.

### Close inspection

Two faces with opposite windings can still occupy exactly the same triangle. On a sewn pillow, both skins share the perimeter. The two off-diagonal corners must split towards the interior. [The mesh test](../tests/test_surfaces.py) checks the resulting shipped geometry in each rigid frame. [The light chart tool](../tools/author/cloth_charts.py) lays the top and underside of a duvet and runner flat for UV packing, then checks for internal splits. Lighting is evaluated on the actual folded geometry.

The sleeping pillows use [a separate percale pattern](../tools/author/percale.py). Cut two panels around a shared seam, keep the paired embroidered lines 56 and 64 mm from the end and orient that end away from the other pillow. The lower panel has a flat contact patch at mattress height. Keep both the sleeve and embroidery under the same `sleep_pillow` part label. These folds are modelled at rest. See [the pattern tests](../tests/test_percale.py).

The three books on the reading table carry [individual covers](../tools/author/jackets.py). The front, spine, back, page block and endpapers share the 2048-pixel binding atlas. Subdivide the back board around its imprint so the central 32 mm use most of the small tile. Orient the lines on the exposed fore edge parallel to the spine. The sun and rules on the uppermost volume are raised metal. Check both boards by turning a loose GLB over.

Both terracotta vases use turned profiles with a separate inner wall. [The ceramic relief](../tools/author/ceramics.py) forms ridges on the outside surface. The flower stems extend down through the neck. The vase and stems move together on the coffee table. The editor also supports the empty vessel. The 14 collision cylinders follow the body and neck in both configurations. Stems and leaves use three removable surface batches with 5,728 triangles in total. The ceramic shell retains 14,080 triangles including the inside wall. The arrangement on the round side table is fixed.

[The turned-surface helpers](../tools/author/turned.py) measure profile arc length through the lip of each vessel. On the side-table vase the light chart has a single vertical seam facing the rear. The stone top carries its grain across the bevel and wall. The bowl meets at the widest ring. Follow the chart rules in [test_turned.py](../tests/test_turned.py) when changing a radius. The drape, strap, narrow selvedge and piping also have separate width coordinates so the weave wraps around their edges.

### Shape the contact surfaces

[The wheel helper](../tools/author/ceramics.py) interpolates the radius and height of a turned profile with monotone cubics. Every point in the profile is preserved. Flat feet stay flat and the shoulder cannot grow beyond a specified maximum. Adaptive subdivision uses a 0.21 mm chord tolerance on the section. Circumferential subdivision is separate. The clay side-table vase uses 64 segments and the stone bowl uses 72.

The mobile solver and the companion read the same compound shapes from [the household library](../assets/household.json). Cylinders of different diameters approximate the coffee mug, tea cup, clay vase and pepper mill. Keep their bases flush with the supporting surface. The clay vase has 14 layers so that a gripper can close around the neck. The coffee mug retains three separate handle shapes. The pepper mill has a recessed cutter and a fluted adjuster. Both are fixed visual features of the same rigid body.

After a change, run `pytest tests/test_pottery.py tests/test_newton.py`. The geometry test cuts the exported mesh at the centre and two additional heights in each band, checking the radius along Y to avoid the mug handle. The Newton test grasps the vase and releases it on the island. Passing these checks does not establish the accuracy of a physical product.

### Keep UV detail in Unreal

The procedural mesh vertex buffer rounds each UV component to a 16-bit float. On a 4096-pixel lightmap a rounded coordinate can miss the intended position by a full texel. [RobotView.cpp](../unreal/Source/PicoRobot/RobotView.cpp) splits a coordinate into its rounded value and a residual scaled by 1024. [The material generator](../unreal/Tools/surfaces.py) rejoins them in a vertex interpolator. Build tangents from the original UVs.

| Channels | Use |
| --- | --- |
| UV0 and UV2 | Material coordinates and residual for textured sections with uniform metallic value. Material parameters carry the common surface properties. Sections with per-vertex properties keep those in UV2. |
| UV1 and UV3 on opaque fixed surfaces | Indirect light coordinates and residual. |
| UV1 and UV3 on movable bodies | Preserve the local position for contact shading. |

Run `pytest tests/test_surfaces.py tests/test_turned.py` against the new pack. The tests simulate the buffer conversion and check both the tiled coordinates and the lightmap. A thin welt can intentionally inherit the line at the edge of its parent fabric. Verify that rounding introduces no new collapsed triangles. In the editor, use `-PicoViews -PicoHalfUV` for comparison with the single half-float pair. The release build always uses the compensated representation.

## Bring a new visual pack

The menu, layout engine, native simulation and companion consume the same [scene schema](extensions.md). The Cloud Home scripts are one authoring adapter. Another DCC can produce the following interface.

- `model.prscene` is little-endian. The [reader](../core/include/picorobot/environment.hpp) and [writer](../tools/author/export.py) define the exact format. Start with `PRS1`, the 24-byte ASCII scene fingerprint and the batch count. Each batch identifies the static zone or moving instance index, shader kind, base texture and RGB gain. Provide one or more sections for every instance. Static positions are in station coordinates, moving vertices are in body coordinates.
- Vertices carry a position, packed unit normal, roughness, surface UV, lightmap UV or accessibility, RGB tint and metal fraction. Indices are 32-bit triangles. Emit separate sections for differing textures. The renderer converts station positions and winding at the Unreal boundary.
- Place `irradiance` and `interior` in `textures/` with the colour maps. `plain` uses a white texture. A matching `_normal` and `_rough` pair in `pbr/` activates relief. Use the same basename for each member, OpenGL normals, linear roughness and sRGB colour. PNG and JPEG are imported at build time.
- `field.prlight` and `textures/supports.png` are optional. The volume header and samples are defined in [light.hpp](../core/include/picorobot/light.hpp). Staging checks any supplied volume against the current scene fingerprint, grid limits and sample count. Rebuild it after changing the scene description, baking the room or adjusting its geometry. Regenerate the support atlas whenever local geometry, body sizes or instance order changes.
- Supply the matching collision descriptors independent of the render mesh. Include contact surfaces, handles, raised lips and pivots as needed. Keep collision detail bounded for mobile use. Foliage, bookmarks, label ink and loose fringe are visual details.

### Use another scene's textures

[material_inputs.py](../unreal/Tools/material_inputs.py) reads the active scene IDs from `worlds.json`. The shader generator chooses defaults by sampler type, so removing the residential scene does not require a replacement wood floor, cloth or sky. In a scene made entirely of plain colours, supply just `textures/irradiance.jpg` and `textures/interior.jpg` for lighting. For a textured surface called `cork`, supply `textures/cork.jpg`. Add `pbr/cork_normal.jpg` and `pbr/cork_rough.jpg` together to define the surface relief. Each map may instead use a `.png` extension. A pack missing one half of a PBR pair fails before import.

To stop a printed label wrapping at its edge or to generate a mip chain for a fabric, add an optional `materials.json` next to `scene.json`. Keys refer to base map names. Matching normal and roughness maps inherit the same size and edge settings. Use power-of-two dimensions. Each scene keeps its own rules even if two rooms use the same map names.

```json
{
  "clamp": ["label"],
  "resize": {"cork": [1024, 512]}
}
```

Regenerate the Unreal assets after changing a sampler rule. If retiring a scene or removing maps, use a clean generated content directory for packaging. Unreal cooks every imported map in `Content/EnvironmentTextures`. The [pack tests](../tests/test_material_inputs.py) cover a lighting-only scene, duplicate map names across scenes and incomplete PBR sets.

## Regenerate the UI

To change titles, install the matching [Noto Sans SC variable font](https://github.com/google/fonts/tree/main/ofl/notosanssc). The source Git blob ID is `fb0637bafbcd804fe32152370a1225990745b4bc`. The [atlas generator](../tools/ui/font.py) verifies that exact input. Obtain it by Git blob ID or check a local copy with `git hash-object`. Keep the [font notice](../assets/notices/NotoSansSC.txt).

```sh
python tools/ui/font.py path/to/NotoSansSC-variable.ttf
python tools/ui/font.py path/to/NotoSansSC-variable.ttf --check
python tools/ui/launcher.py
```

This scans the headers, robot packs, scene titles and asset libraries. Check the resulting labels in both languages and the smallest panel on a headset.
