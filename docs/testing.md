# Verification and acceptance

Test the exact source tag and signed APK together. A run on a different computer or a previous APK does not qualify a headset build.

## Evidence for the 0.3 candidate

| Layer | Coverage | Remaining checks |
| --- | --- | --- |
| Authoring | Blender 4.5.14 LTS verified a portable master with 546 mesh sections, 541,314 triangles and 53 packed images. The largest absolute height offset between the bottom of a free model and its nominal support was 0.09 mm. | Inspect near-field details in both eyes at native resolution. The number measures geometry alignment only. |
| Objects | 31 GLBs representing all 38 interactive instances, 98,160 unique triangles. The Khronos validator reported zero errors and warnings. Blender checked the files on import. The offline viewer passed full WebGL and image fallback checks. | Verify in the receiving engine's own lighting, scale and collision conventions. |
| Shared C++ | Kinematics, local MuJoCo, layout, gesture logic, panel navigation, contact projection, invalid packets and disconnects are exercised by native tests. | Verify the runtime tracking inputs on hardware. |
| Python and Newton | Three teaching rigs, arm and tool commands, contacts, saved layouts, all 11 mechanisms and per-session policy selection. | Timings depend on the CPU, Warp cache and load. |
| Mac | Unreal Engine 5.8.4, Apple silicon. Desktop and mobile-preview rendering are separate checks. README images come from the desktop gallery. | Headset graphics, comfort and tracking require a wearer. |
| Android | Signed package installed on an API 36 ARM64 emulator. Local dynamics and the Newton reverse tunnel use separate native tests. | A virtual phone lacks the PICO compositor and tracking runtime. |
| PICO Space Pro | An earlier development APK opened an OpenXR session and returned head poses on B3110, Android 16, OS 6.3.3. The runtime advertised hand and body tracking. Hand data were empty with a permission diagnostic. | The candidate adds a permission request. Installation of this build, real hand joints, controllers, optional trackers, USB and sustained headset rendering still need a connected headset. |

The local reference run passed five C++ tests and 67 Python tests with Newton installed. Both Unreal runs integrated actual contact dynamics. The Android rows use the native harness on the emulator, independently of its display. Peak heights below are relative to the initial position and rounded to 0.1 mm.

| Run | Franka Panda | Galbot G1 | Unitree G1 |
| --- | ---: | ---: | ---: |
| Mac Unreal · local | 142.6 mm | 142.3 mm | 142.5 mm |
| Mac Unreal · Newton | 142.6 mm | 142.3 mm | 142.5 mm |
| Android ARM64 · local | 142.2 mm | 141.6 mm | 142.3 mm |
| Android ARM64 · Newton on Mac | 142.4 mm | 141.7 mm | 142.3 mm |

Frame timing affects command batching, so peak heights can vary slightly between runs. These measurements describe the demo trajectory and do not quantify calibration or real robot accuracy.

During a separate run with Unreal compiling shaders and Blender rendering on the same Mac the native connection reached its 250 ms deadline and stopped. The full suite passed on a quieter host with the same deadline. Stop heavy build workloads before evaluating responsiveness. A lost session requires an explicit restart.

## Repeatable automated checks

Install the dependencies in [Build](build.md). Run `tools/verify.sh` with port 49371 available. This checks generated catalogues, regenerates MJCF, compiles native tests, runs pytest and starts a companion just long enough to exercise the real C++ client. Use a Python environment with the `newton` extra and check for skipped suites. The [Ubuntu workflow](../.github/workflows/verify.yml) runs this path on Ubuntu 24.04.

- Compare arm positions and orientations, check reachable and invalid goals and move each gripper. A lift requires opposing contact forces. Opening the gripper must release the object again.
- Move all sliding, hinge, spring and ball mechanisms. Sweep 61 positions per mechanism per robot and inspect contact depths. Check free-body settling separately.
- Validate library references, duplicate IDs, shape dimensions, unsupported placements, static intersections, cancel, undo, redo and saved layout compatibility.
- Test missing input, lost capture, menu access, malformed frames, wrong revisions, slow responses and expired sessions. Run the example host policy through the same wire client.

## Unreal offscreen on Mac

After building `editor` and `assets`, run the following from a terminal with `UE_ROOT` set. The desktop app accepts these developer flags. They are compiled out of the signed Shipping app.

```sh
editor="$UE_ROOT/Engine/Binaries/Mac/UnrealEditor.app/Contents/MacOS/UnrealEditor"
project="$PWD/unreal/PicoRobot.uproject"
"$editor" "$project" -game -NoHMD -NoSound -unattended -stdout \
    -nullrhi -PicoSmoke -ExecCmds="t.MaxFPS 90"
"$editor" "$project" -game -NoHMD -NoSound -unattended -stdout \
    -RenderOffscreen -windowed -ForceRes -ResX=1440 -ResY=882 \
    -PicoGallery -ExecCmds="t.MaxFPS 60"
```

For host verification, start `pico-robot serve --warmup all` in a second terminal. Add `-PicoUSB` to the first command. Each robot must print `PICO_ROBOT_SMOKE` with `pass=1`. The linked run must report `newton=1`. The development smoke test checks a peak lift above 107 mm and a completed trajectory. This is a developer regression check. The app has no task-scoring feature.

`-PicoGallery` renders lifts and inspection cameras in `unreal/Saved/Screenshots/MacEditor`. Use `-PicoViews -PicoFrames=welcome+salon+coffee+rangefinder` to render just these four views. Check the menu, skyline, seams, labels, colour, object contacts and orientation. Avoid publishing a first frame with unfinished shaders.

For a single-view Metal preview of mobile shaders add the following launch options. They apply only to this process. The headset uses multiview, hardware sRGB encoding and 4× MSAA.

```sh
-FeatureLevelES31 "-ini:Engine:[/Script/Engine.RendererSettings]:r.Mobile.UseHWsRGBEncoding=False,[/Script/Engine.RendererSettings]:r.Mobile.AntiAliasing=0,[/Script/Engine.RendererSettings]:r.MSAACount=1,[/Script/Engine.RendererSettings]:vr.MobileMultiView=False,[/Script/Engine.RendererSettings]:vr.InstancedStereo=False"
```

## Android ARM64 checks

After preparing the Android native dependencies and motion models, select a specific authorized device. These tests execute standalone binaries from a temporary directory and remove it afterwards. They do not start the installed app.

```sh
adb devices -l
python tools/native/test_android.py --serial "$SERIAL"
```

To include Newton, run the service in a separate terminal and add a reverse tunnel on the chosen device. Remove the rule created for this test when done.

```sh
adb -s "$SERIAL" reverse tcp:49371 tcp:49371
python tools/native/test_android.py --serial "$SERIAL" --skip-build --linked
adb -s "$SERIAL" reverse --remove tcp:49371
```

Verify signed artifacts with `python unreal/Tools/verify_apk.py dist/pico-robot.apk`. Rebuild after modifying assets, source, bindings or keys.

## Mobile rendering on an ARM64 emulator

For an additional mobile graphics check on Apple silicon, start a disposable ARM64 Android emulator with Vulkan support. We used an API 36 AVD at 1280 × 720 with a host GPU. Install Pillow and put the Android SDK's `aapt` and `adb` on PATH. Set up both Mac and Android dependencies as in [Build](build.md).

```sh
python unreal/Tools/android_views.py --serial "$SERIAL" \
    --frames welcome operation salon coffee rangefinder
```

The tool copies the project into `build/mobile-qa`, builds a separate Development APK, installs it only on the specified emulator and pulls the requested screenshots to that build's `dist` directory. The first Android cook compiles a separate set of mobile shaders. Omit `--frames` for every inspection camera. Use `--skip-build` only for repeat captures of the same revision.

The test package is `org.auromix.picorobot.preview`. It retains the mobile Vulkan renderer and disables headset startup, stereo, multiview, hardware sRGB encoding and MSAA. It runs with a single viewport so the emulator can display the output. The check rejects missing frames, flat-colour outputs and missing Vulkan or scene startup logs. Inspect the images visually for material and geometry issues. This test does not validate the OpenXR build or headset performance.

## Headset release gate

1. Install the candidate on an authorized headset and start from the launcher. Confirm correct stereo in both eyes, room scale, floor height, text legibility and a paused start. Resume after removing and replacing the headset. Stale movements must be cancelled.
2. Begin with controllers asleep. Allow hand tracking and verify the input status in **Control**. Use one hand for selection, dragging and menu recall. Switch sides. Lose tracking while dragging and make sure reacquisition needs a new pinch. Deny the permission separately and confirm the controller path remains usable.
3. Switch between the available robots and arms. Move a joint, command a Cartesian offset, change orientation and operate the gripper. Run the lift and release for each robot. Observe whether the tea tin stays upright after release.
4. Visit every named area. Move and rotate a book, try an invalid placement, undo, redo, save and relaunch. Cancel a second edit and confirm the saved layout survives. Check a hinged door, drawer, spring button and ball lamp.
5. Test grip and trigger with each controller. When supported, calibrate the optional body trackers, enable body input and verify each pose independently. Disconnect a tracker and confirm the policy receives absence for that sample.
6. With both Mac and Ubuntu companions, check direct control, a host algorithm, 2 ms single stepping, pause and cable removal during motion. Reconnect explicitly. No stale commands should resume.
7. Measure sustained frame timing, missed presents, thermals and memory in the furnished room, while operating each robot and with the menu visible. Save aggregate results with the headset OS, rendering settings and exact release version. A preview or a short head-pose counter is insufficient.
