# PICO Robot

[简体中文](README.zh-CN.md) · [Download the app and the editable home](https://github.com/Auromix/pico-robot/releases) · [Build](docs/build.md) · [Extend](docs/extensions.md) · [Test status](docs/testing.md)

Explore a 248 m² apartment with a robot, rearrange the objects, and try a control policy. The Unreal Engine 5.8 app renders locally on PICO. It can solve physics on the headset or send commands to a Newton companion on a Mac or Ubuntu machine.

![Cloud Home, the living room in the Unreal app on Mac](docs/images/salon.png)

The room, robot and control views come from the Unreal app on a Mac. The standalone GLB viewer is labelled separately. [Test status](docs/testing.md) separates desktop rendering, Android tests and physical device checks.

## Pick up the tea tin

1. Download the APK and checksums from the [same release](https://github.com/Auromix/pico-robot/releases). Read the [binary terms](unreal/BINARY-LICENSE.md). Install on a developer-enabled headset with USB debugging.
2. Launch **PICO Robot**. Allow hand tracking if prompted. Point and pinch, or use a controller trigger. Choose **帮助 → English** for English controls.
3. Leave the robot at the island. Select **Physics → Vertical lift**, then **Run**. The fingers should close around the tin, lift it and set it back down. Contact forces and friction determine whether it slips.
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

**Scene** opens 11 viewpoints, floor navigation and the layout editor. In the living room, select the camera on the coffee table. Pinch to drag it, move in 3 cm steps or turn in 15° increments. Occupied or unsupported placements are highlighted. Undo, redo or cancel a change. Saving sets the new starting layout and resets the simulation.

| Coffee table | Near-field detail | Manual controls |
| --- | --- | --- |
| ![Books and a remote](docs/images/coffee.png) | ![Modeled camera and lens](docs/images/rangefinder.png) | ![Control panel](docs/images/operation.png) |

Cloud Home has 27 movable objects, 11 mechanisms and 201 fixed colliders. Open doors, move drawers, press the spring-loaded switch or reorient the desk lamp. Try moving a stool to another suitable floor area. Walls, built-ins and the sectional are fixed. The editor reads support and placement rules from each scene pack.

**Robot** selects the teaching rig and active arm. **Control** accepts 6D tool poses, individual joints and gripper closure. **Physics** selects a solver, manual control, a lift example or an external policy. Run, pause, reset or advance one 2 ms simulation step. The app starts paused.

Download **Cloud-Home.html** from [Releases](https://github.com/Auromix/pico-robot/releases) for a bilingual offline viewer. Orbit any of the 31 objects, check dimensions and collision proxies or compare the mesh with a Cycles studio render. Move the drawer through its travel, then download the individual GLB and its physics JSON. See the [object guide](docs/objects.md) for the complete model pack.

![Offline GLB viewer and physical properties](docs/images/inspector.png)

## Choose where physics runs

| Configuration | Rendering, interaction and editing | Dynamics and algorithms |
| --- | --- | --- |
| PICO alone | Headset | Native MuJoCo 4.1.0, manual and built-in controls |
| PICO + Mac | Headset | Newton 1.9.0 on the Mac, optional Python policy |
| PICO + Ubuntu | Headset | Same Newton protocol and policy interface on Linux |

The companion uses Newton’s CPU `SolverMuJoCo`. USB carries commands, layouts and state. The app keeps rendering on the headset. A disconnect pauses simulation. Switching robot, scene or physics endpoint resets it.

To run the companion, use the source tag matching the APK. The tested toolchain uses Python 3.12 and a C++ compiler.

```sh
python3.12 -m venv .venv
. .venv/bin/activate
python -m pip install '.[newton]'
pico-robot list
pico-robot serve --usb --warmup all --policy pico_robot.policies.scan:create
```

Wait for `127.0.0.1:49371`. In **Physics**, choose **Host · Newton**. Select **Host policy** and press **Run**. The sample moves the selected tool or the first joint depending on control mode. Select the local solver to work disconnected.

Bare hands require valid runtime joint poses. Controllers are optional. When available, a calibrated body tracking extension supplies estimated pelvis and ankle poses to the policy. The app does not collect training data, score tasks or reconstruct the room. See [privacy and permissions](docs/privacy.md).

## Develop

- [Build, install and preview](docs/build.md) and [reproduce the checks](docs/testing.md)
- [Add a robot, policy, physics backend, input or scene pack](docs/extensions.md)
- [Edit the home in Blender and bake the mobile assets](docs/authoring.md)
- [Use the 31 portable GLB models and their physics parameters](docs/objects.md)
- [Read the local protocol](docs/protocol.md) and [roadmap](docs/roadmap.md)
- [Contribute](CONTRIBUTING.md) · [Third-party notices](NOTICE.md) · [Apache-2.0](LICENSE)

The repository ships the project code and reusable asset inputs under their respective licences. Building the headset app requires a separately licensed Unreal installation. The APK includes Epic object code and is subject to [additional terms](unreal/BINARY-LICENSE.md).
