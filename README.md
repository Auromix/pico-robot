# PICO Robot

A small, open robotics workcell for PICO. Put on the headset to watch a pick-and-place, take control of the gripper, or replay the last run. Add a Mac or Ubuntu computer over USB for articulated Newton dynamics. Rendering stays on the headset.

[中文使用说明](README.zh-CN.md) · [Build](docs/build.md) · [Robot and policy adapters](docs/extensions.md) · [Protocol](docs/protocol.md) · [Testing](docs/testing.md)

![PICO Robot rendering an articulated arm transferring an orange block on the headset](docs/images/arc.png)

*Rendered by the Android app on a PICO Space Pro Enterprise using a fixed inspection camera. No room video or external workstation rendering.*

## Start on the headset

Build the arm64 APK with [the Android instructions](docs/build.md), or install a signed APK from [Releases](https://github.com/Auromix/pico-robot/releases) when available. Enable developer access on your own headset and approve the USB debugging prompt.

```sh
adb -d install -r pico-robot.apk
adb -d shell am start -n org.auromix.picorobot/.RobotActivity
```

The first screen is a live simulation. Scan the workbench from top to bottom. The header shows the current operation, the left panel selects a robot and a policy, and the right panel reports lift, hold and placement. Look down for the toolbar. Select **English** for English labels.

- Point and pull the trigger to select a control. With hand tracking, point and pinch. Without a pointing input, rest the centre of your view on a button for about 1.5 seconds. Look away to reset dwell.
- Select **Take control**. Hold the side grip and move the controller relative to its position when you squeezed. Pull the trigger to close the jaws. Release the side grip to reposition the controller.
- In manual mode, **Help** exposes incremental controls for all three axes and jaw opening. **Alignment assist** helps with lateral alignment near the block and destination. It leaves height and grip to the operator.
- **Replay** disconnects the simulator. Review the latest run, pause and move in one-second increments. **Record** requires a second press. Capture stays on the headset.
- **Recenter** places the bench in front of your current view. **Reset** starts a new simulation epoch.

## Optional Newton computer

Use Python 3.12 and a USB-connected headset. The host needs Android platform-tools and the Newton dependencies. The default solver runs on the CPU. No CUDA setup is needed for this example.

```sh
python3.12 -m venv .venv
source .venv/bin/activate
python -m pip install -e '.[newton]'
pico-robot list
pico-robot serve --usb --warmup all
```

Wait for the loopback listener, then select **Simulator** on the left panel. The client connects to the host through an ADB reverse tunnel. The host runs one simulation session at a time. On disconnect the last state freezes. **Retry** starts a new session. Select **Simulator** again to return to standalone mode.

| Component | Responsibility |
| --- | --- |
| [packs](packs) | Small, versioned robot descriptions shared by both endpoints |
| [core](core/include/picorobot) | Kinematics, controllers, bench solver, session state, task scoring and render geometry |
| [app](app) | Standalone Android OpenXR, stereo GLES, spatial controls, capture and USB client |
| [host](host/pico_robot) | Optional Python service, Newton world, policy loading and step records |
| [examples](examples) | A replaceable Python policy with no headset rebuild |

## Scope

Arc 5, Rail 3 and Twin 10 are original teaching mechanisms. The offline model uses kinematic arm links, dynamic parallel jaws, a translating block, gravity and contact friction. The Newton model solves a dynamic chain and a free rigid body through Newton's MuJoCo CPU solver. Host and standalone results can differ. The built-in transfer uses the first arm. Switch arms manually on Twin 10.

The Android client uses native OpenXR and GLES. This project is for simulation. There is no physical robot command endpoint. Tracking is opt-in for recording, never uploaded by the app, and distinct from raw camera or IMU data. See [privacy](docs/privacy.md).

Apache-2.0 for original project code. See [third-party notices](NOTICE.md). Independent community project, unaffiliated with headset or engine vendors.
