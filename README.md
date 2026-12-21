# PICO Robot

[简体中文](README.zh-CN.md) · [Download the app and the editable home](https://github.com/Auromix/pico-robot/releases) · [Build](docs/build.md) · [Extend](docs/extensions.md) · [Test status](docs/testing.md)

Explore a 248 m² apartment with a robot, rearrange the objects, and try a control policy. The Unreal Engine 5.8 app renders locally on PICO. It can solve physics on the headset or send commands to a Newton companion on a Mac or Ubuntu machine.

![Cloud Home, the living room in the Unreal app on Mac](docs/images/salon.png)

**Developer preview.** Stereo, bare-hand input and sustained performance of this candidate still need checking on PICO Space Pro. The room, robot and control views come from the Unreal app on a Mac. The standalone GLB viewer is labelled separately. See the [Android stereo pair and simulated-hand test](docs/testing.md#stereo-on-a-virtual-android-device) for a separate check of the signed APK. Download **Cloud-Home.mp4** from [Releases](https://github.com/Auromix/pico-robot/releases) for the room tour and three lifts, or [build a local preview](docs/build.md#package-an-apple-silicon-preview-locally) for Apple silicon.

## Pick up the tea tin

1. Download the APK and checksums from the [same release](https://github.com/Auromix/pico-robot/releases). Read the [binary terms](unreal/BINARY-LICENSE.md). Install on a developer-enabled headset with USB debugging.
2. Launch **PICO Robot**. Allow hand tracking if prompted. Point and pinch, or use a controller trigger. Choose **帮助 → English** for English controls.
3. At the island, press **Try a lift** on the compact menu. The fingers should close around the tin, lift it and set it back down. Contact forces and friction determine whether it slips. Press **End demo** to stop early. You can also select **Physics → Vertical lift**, then **Run**.
4. Reset, choose another robot and try **Control**. Turn a palm up for about 0.6 seconds or hold both controller grips to recall a hidden menu.

```sh
adb devices -l
adb -d install -r pico-robot.apk
adb -d shell am start -n org.auromix.picorobot.unreal/com.epicgames.unreal.GameActivity
```

| Franka Panda | Galbot G1 One Golf | Unitree G1 with DEX1-1 |
| --- | --- | --- |
| ![Franka lifting the tin](docs/images/franka.png) | ![Galbot lifting the tin](docs/images/galbot_g1.png) | ![Unitree lifting the tin](docs/images/unitree_g1.png) |
| One 7-axis arm | Two 7-axis arms | Two 7-axis arms |

The packs derive from [public robot descriptions](NOTICE.md). The teaching rigs have fixed bases. Arms and grippers are simulated. Walking, balance, base navigation and commands to physical robots are outside this build.

## Explore the apartment

The compact menu starts on the left. Choose **Help → Dock right** to move the controls across. **Close** collapses a page. **Hide** clears the view. To bring it back where you are looking, hold either palm up or squeeze both controller grips. Recalling the menu keeps your chosen side for the rest of the session.

**Scene** opens 11 viewpoints, floor navigation and the layout editor. In the living room, select the camera on the coffee table. Pinch to drag it, move in 3 cm steps or turn in 15° increments. Occupied or unsupported placements are highlighted. Undo, redo or cancel a change. Saving sets the new starting layout and resets the simulation.

To practise a neck grasp, select the clay vase on the coffee table and use **Remove stems** before moving it to the island. **Add stems** puts the arrangement back. The stems travel with the vase by default and have no separate physics.

| Coffee table | Near-field detail | Manual controls |
| --- | --- | --- |
| ![Books and a remote](docs/images/coffee.png) | ![Modeled camera and lens](docs/images/rangefinder.png) | ![Control panel](docs/images/operation.png) |

Cloud Home has 27 movable objects, 11 mechanisms and 211 fixed colliders. Open doors, move drawers, press the spring-loaded switch or reorient the desk lamp. Try moving a stool to another suitable floor area. Walls, built-ins and the sectional are fixed. The editor reads support and placement rules from each scene pack.

**Robot** selects the teaching rig and active arm. **Control** accepts 6D tool poses, individual joints and gripper closure. **Physics** selects a solver, manual control, a lift, body trim or an external policy. Run, pause, reset or advance one 2 ms simulation step. The app starts paused.

## Inspect and reuse models

| Check pillow | Side-table vase | Pepper mill |
| --- | --- | --- |
| ![Woven check and piping](docs/images/pillow.jpg) | ![Wheel-thrown terracotta lip and interior](docs/images/stoneware.jpg) | ![Wood body and fluted adjuster](docs/images/grinder.jpg) |

These studio views were rendered in Blender Cycles after importing each GLB on its own. The first two pieces are removable parts of furniture assemblies. The pepper mill is a movable rigid body in the app.

Download **Cloud-Home.html** from [Releases](https://github.com/Auromix/pico-robot/releases) to inspect 31 interactive models, 11 fixed furniture assemblies and their 95 named parts offline.

- **Materials** · Choose **Furniture → Wool sectional** and tap the check pillow or the throw. Drag to orbit. Open **Studio** for a Cycles close-up of that GLB. Press Esc to return to the whole sectional.
- **Collision** · Choose the ceramic mug and check the gap inside the handle. Move the drawer through its travel. You can download the object and its matching physics JSON.
- **Individual parts** · Search for `pillow_check` and choose **Part GLB** and **Part placement JSON**. For the full sets, download `Cloud-Home-Parts.zip`, `Cloud-Home-Furniture.zip` or `Cloud-Home-Objects.zip`. See the [object guide](docs/objects.md).

Open **Cloud-Home.blend** in Blender 4.5 LTS to [edit the assemblies and mechanisms](docs/authoring.md#edit-the-blender-file). Each of the 95 furniture parts has its own pivot. The in-app editor moves the 27 free objects. Changing fixed furniture in the app requires rebuilding the scene.

![Offline GLB viewer and physical properties](docs/images/inspector.png)

## Choose where physics runs

| Configuration | Rendering, interaction and editing | Dynamics and algorithms |
| --- | --- | --- |
| PICO alone | Headset | Native MuJoCo 4.1.0, manual and built-in controls |
| PICO + Mac | Headset | Newton 1.9.0 on the Mac, optional Python policy |
| PICO + Ubuntu | Headset | Same Newton protocol and policy interface on Linux |

The companion uses Newton’s CPU `SolverMuJoCo`. USB carries commands, layouts and state. The app keeps rendering on the headset. Switching robot, scene or physics endpoint resets the state.

During a connected session, replies older than 250 ms are discarded. If the connection drops, the simulation pauses and a hidden menu reopens. Check USB, the companion and computer load. **Reset & retry** reconnects at the saved layout and waits for an explicit **Run**. You can also switch to local mode under **Physics**.

To run the companion, use the source tag matching the APK. The tested toolchain uses Python 3.12 and a C++ compiler.

```sh
python3.12 -m venv .venv
. .venv/bin/activate
python -m pip install '.[newton]'
pico-robot list
pico-robot doctor
pico-robot serve --usb --warmup all --policy pico_robot.policies.scan:create
```

`doctor` checks the selected device, app version, hand permission and USB route. A missing route is expected before starting the server. With multiple devices, add `--serial SERIAL` to both `doctor` and `serve`, using the headset serial from `adb devices -l`.

Wait for `127.0.0.1:49371`. In **Physics**, choose **Host · Newton**. Select **Host policy** and press **Run**. The sample moves the selected tool or the first joint depending on control mode. Select the local solver to work disconnected.

Bare hands require valid runtime joint poses. Controllers are optional. When available, a calibrated body tracking extension supplies estimated pelvis and ankle poses to the policy. The app does not collect training data, score tasks or reconstruct the room. See [privacy and permissions](docs/privacy.md).

### Adjust the active tool with your stance

Body trim is optional and off by default. Pair and calibrate compatible trackers in the headset system. In **Control → Input**, enable body input and check the waist and both ankles. With those three poses tracked, select **Physics → Body trim** and press **Run** while standing still, feet apart.

Shift your hips slightly to move the simulated tool horizontally. At 9 cm of sway, the requested displacement is 18 mm. The policy holds height, orientation and gripper opening. Every new run sets a neutral pose. Losing a required pose or a sudden jump pauses simulation and returns to manual control. The [same native policy](docs/extensions.md#body-trim) works with either solver.

## Develop

- [Build, install and preview](docs/build.md) and [reproduce the checks](docs/testing.md)
- [Add a robot, policy, physics backend, input or scene pack](docs/extensions.md)
- [Edit the home in Blender and bake the mobile assets](docs/authoring.md)
- [Reuse household models, furniture and their placement or physics parameters](docs/objects.md)
- [Read the local protocol](docs/protocol.md) and [roadmap](docs/roadmap.md)
- [Contribute](CONTRIBUTING.md) · [Third-party notices](NOTICE.md) · [Apache-2.0](LICENSE)

The repository ships the project code and reusable asset inputs under their respective licences. Building the headset app requires a separately licensed Unreal installation. The APK includes Epic object code and is subject to [additional terms](unreal/BINARY-LICENSE.md).
