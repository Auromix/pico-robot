# Notices for PICO Robot

© 2026 Auromix contributors. [Apache-2.0](LICENSE) covers the original code, apartment geometry, vector artwork and procedural surfaces contributed here. Third-party material retains the terms below. Product names identify compatibility and source models. No manufacturer endorsement or certification is implied.

## Robot models

The source inventory in [sources.lock.json](tools/robots/sources.lock.json) pins each input by repository revision, path and Git blob. Robot packs, generated catalogues and per-link visual files contain adaptations of these models.

| Teaching configuration | Model at pinned revision | Local licence |
| --- | --- | --- |
| Galbot G1 One Golf | [GalaxyGeneralRobotics, One Golf](https://github.com/GalaxyGeneralRobotics/galbot_one_golf_description/tree/b311f5ca1acf506e9b7026397e2c74fb2db11df6) | [Apache-2.0](assets/notices/Galbot-One-Golf-Apache-2.0.txt) |
| Unitree G1 with DEX1-1 | [Unitree Robotics, 29 DoF mode 15](https://github.com/unitreerobotics/unitree_ros/tree/37e8cf528f1e2bded0cd615b63b7b66b6881b3cc/robots/g1_description) | [BSD-3-Clause](assets/notices/Unitree-G1-BSD-3-Clause.txt) |
| Franka Emika Panda | [Google DeepMind MuJoCo Menagerie](https://github.com/google-deepmind/mujoco_menagerie/tree/c78175e250ba36b0c131b8886bdce64eb77bb22a/franka_emika_panda) | [Apache-2.0](assets/notices/Franka-Panda-Apache-2.0.txt) |

Changes by Auromix contributors in 2026 include scene-specific mounts and postures, selection of arm chains, tool frames, finger linkage, simplified collision models, colours, surface parameters, occlusion, decimation, quantisation and conversion to PRM3. Gains and examples belong to this simulator. [Display-only additions](tools/robots/detail.py) on Unitree G1 approximate the front panel, light guide, depth camera and lidar housings at the source link frames. Dimensions and appearance were cross-checked against the [G1](https://www.unitree.com/mobile/g1/), [Mid-360](https://www.livoxtech.com/mid-360/specs) and [D400 series](https://www.realsenseai.com/wp-content/uploads/2020/05/Intel-RealSense-D400-Series-Datasheet-May-2020.pdf) references. The additions do not generate sensor data.

## Cloud Home

Room geometry, household models, bindings, painted prints, ceramic, brushed metal and fruit-skin maps were created for this project. [Design notes and photographic references](docs/authoring.md) describe the setting. Reference photographs are excluded.

* [Poly Haven, CC0](https://polyhaven.com/license) supplied the [Shanghai Riverside panorama](https://polyhaven.com/a/shanghai_riverside), leaf maps from [Potted Plant 02](https://polyhaven.com/a/potted_plant_02) and the following surface maps. [American Walnut Veneer](https://polyhaven.com/a/american_walnut_veneer), [Wood Floor](https://polyhaven.com/a/wood_floor), [Plastered Wall](https://polyhaven.com/a/plastered_wall), [Brown Leather](https://polyhaven.com/a/brown_leather), [Hessian 380](https://polyhaven.com/a/hessian_380), [Poly Wool Herringbone](https://polyhaven.com/a/poly_wool_herringbone), [Wool Boucle](https://polyhaven.com/a/wool_boucle) and [Rough Linen](https://polyhaven.com/a/rough_linen).
* [ambientCG, CC0](https://docs.ambientcg.com/license/) supplied [Travertine 006](https://ambientcg.com/view?id=Travertine006) and [Marble 001](https://ambientcg.com/view?id=Marble001).
* The bitmap interface atlas derives from [Noto Sans SC](https://github.com/google/fonts/tree/main/ofl/notosanssc) under the [SIL Open Font License 1.1](assets/notices/NotoSansSC.txt). Packaging and home illustrations are rendered artwork.

## Runtime

* The standalone solver is [MuJoCo](https://github.com/google-deepmind/mujoco) 4.1.0. The [pinned build inputs](tools/native/mujoco.lock.json) and [build script](tools/native/setup.py) reproduce its Android library and stage the original notices for MuJoCo, Android NDK, CCD, lodepng, marchingcubecpp, miniz, Qhull, tinyobjloader and tinyxml2.
* Host packages such as Newton, Warp and MuJoCo, Blender, the asset tools and the Epic installation are installed separately. Each distribution has its own licence.
* The downloadable APK includes engine object code under the [binary terms](unreal/BINARY-LICENSE.md). Development requires the developer's own [Epic licence](https://www.unrealengine.com/eula/unreal). No Unreal Engine installation, editor or vendor SDK is distributed in this repository.

PICO Robot uses Unreal® Engine. Unreal® is a trademark or registered trademark of Epic Games, Inc. in the United States of America and elsewhere.

Unreal® Engine, Copyright 1998 – 2026, Epic Games, Inc. All rights reserved.
