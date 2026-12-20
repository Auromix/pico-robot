# Cloud Home · authoring guide

The [release](https://github.com/Auromix/pico-robot/releases) includes the editable Blender master. Open it in Blender 4.5 LTS and use the `salon`, `seat` and `rangefinder` cameras to inspect the home at three different distances. The master uses metric units and packed image files. The head-mounted app reads the compiled pack in [scenes/cloud_home](../scenes/cloud_home).

For independent objects such as the rangefinder, porcelain pot or laundry basket, see the [GLB object library](objects.md). It can be generated from the checked-in pack without a bake.

## Where to make a change

| Change | Source |
| --- | --- |
| Plan, architecture, solid obstacles | [home.py](../tools/author/home.py), [design.py](../tools/author/design.py) |
| Upholstery, throw, small folds and piping | [salon.py](../tools/author/salon.py), [tailor.py](../tools/author/tailor.py) |
| Plant growth, leaf curl, stems | [botanical.py](../tools/author/botanical.py) |
| Rigid objects, handles and moving panels | [household.py](../tools/author/household.py), [objects.py](../tools/author/objects.py), [collection.py](../tools/author/collection.py) |
| Labels, books and small hardware | [bindery.py](../tools/author/bindery.py), [print.svg](../tools/author/print.svg), [glaze.cpp](../tools/author/glaze.cpp) |
| Surface and lighting decisions | [palette.py](../tools/author/palette.py), [lighting.py](../tools/author/lighting.py), [surface.hlsl](../unreal/Tools/surface.hlsl) |
| Instance initial placement, camera stops, allowed surfaces | [scene.json](../scenes/cloud_home/scene.json) |
| Mass, friction, shapes, joints, stiffness | [household.json](../assets/household.json) |

A designer can change materials and geometry in the Blender file for independent rendering. The reproducible mobile build starts from the scripts and manifests. To retain an edit in the app, change the source recipe or supply matching exported arrays and regenerate the derived files. Compiling the recipe again replaces the generated project under `dist`. Save personal edits elsewhere.

## Rebuild the home

To compile the app from the checked-in pack, skip this section and use [Build](build.md). To reproduce the authoring pipeline, install Python 3.12, Blender 4.5 LTS, a C++20 compiler with zlib and the [Open Image Denoise SDK](https://www.openimagedenoise.org/) with the RTLightmap filter. The built-in renderer can run on CPU. The bake tries Metal, OptiX, CUDA or HIP first. Use enough disk space for intermediate linear-light buffers and an editable copy.

```sh
python -m pip install -e '.[author,newton,test]'
export BLENDER=/Applications/Blender.app/Contents/MacOS/Blender
export OIDN_ROOT="$HOME/opt/oidn"
mkdir -p build
python tools/author/print_atlas.py
python tools/author/bindery.py
c++ -std=c++20 -O3 tools/author/glaze.cpp -lz -o build/glaze
build/glaze
PICO_BAKE_SAMPLES=768 tools/author/compile.sh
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
4. [export.py](../tools/author/export.py) batches static sections by spatial zone and material, preserving separate bodies. [supports.py](../tools/author/supports.py) traces a cosine-weighted hemisphere under each free body, with 256 rays per sample. The optional 8 × 8 atlas stores one 128 × 128 tile per instance in manifest order. A moving footprint turns with the object and fades into a soft projection as the body tips or lifts.
5. [field.py](../tools/author/field.py) traces 384 directions per probe through the furnished shell. The renderer interpolates local lighting for each moving component. The headset uses the baked room, a shared reflection probe and local contact shading. Changes to doors and furnishings do not retrace global illumination.
6. [review.py](../tools/author/review.py) checks that the Blender master has packed textures, consistent units, vertex positions, triangles, motion bindings and UVs. A camera render is optional.

```sh
"$BLENDER" -b --factory-startup -t 5 --python-exit-code 1 \
  -P tools/author/review.py -- --width 1920 --samples 112 \
  --render salon seat coffee rangefinder clock touch playroom
```

Review the surfaces at the default view and within arm’s reach. Check stitching, type orientation, handles, glossy highlights, silhouette and contact against the supporting plane. Repeat on the mobile renderer. A Cycles still cannot establish on-device antialiasing or performance.

## Bring a new visual pack

The menu, layout engine, native simulation and companion consume the same [scene schema](extensions.md). The Cloud Home scripts are one authoring adapter. Another DCC can produce the following interface.

- `model.prscene` is little-endian. The [reader](../core/include/picorobot/environment.hpp) and [writer](../tools/author/export.py) define the exact format. Start with `PRS1`, the 24-byte ASCII scene fingerprint and the batch count. Each batch identifies the static zone or moving instance index, shader kind, base texture and RGB gain. Provide one or more sections for every instance. Static positions are in station coordinates, moving vertices are in body coordinates.
- Vertices carry a position, packed unit normal, roughness, surface UV, lightmap UV or accessibility, RGB tint and metal fraction. Indices are 32-bit triangles. Emit separate sections for differing textures. The renderer converts station positions and winding at the Unreal boundary.
- Place `irradiance` and `interior` in `textures/` with the colour maps. `plain` uses a white texture. A matching `_normal` and `_rough` pair in `pbr/` activates relief. Use the same basename for each member, OpenGL normals, linear roughness and sRGB colour. PNG and JPEG are imported at build time.
- `field.prlight` and `textures/supports.png` are optional. The volume header and samples are defined in [light.hpp](../core/include/picorobot/light.hpp). Regenerate the support atlas whenever local geometry, body sizes or instance order changes.
- Supply the matching collision descriptors independent of the render mesh. Include contact surfaces, handles, raised lips and pivots as needed. Keep collision detail bounded for mobile use. Foliage, bookmarks, label ink and loose fringe are visual details.

## Regenerate the UI

To change titles, install the matching [Noto Sans SC variable font](https://github.com/google/fonts/tree/main/ofl/notosanssc). The source Git blob ID is `fb0637bafbcd804fe32152370a1225990745b4bc`. The [atlas generator](../tools/ui/font.py) verifies that exact input. Obtain it by Git blob ID or check a local copy with `git hash-object`. Keep the [font notice](../assets/notices/NotoSansSC.txt).

```sh
python tools/ui/font.py path/to/NotoSansSC-variable.ttf
python tools/ui/font.py path/to/NotoSansSC-variable.ttf --check
python tools/ui/launcher.py
```

This scans the headers, robot packs, scene titles and asset libraries. Check the resulting labels in both languages and the smallest panel on a headset.
