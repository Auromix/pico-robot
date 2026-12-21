# Verification and acceptance

Test the exact source tag and signed APK together. A run on a different computer or a previous APK does not qualify a headset build.

## Evidence for the 0.3 candidate

| Layer | Coverage | Remaining checks |
| --- | --- | --- |
| Authoring | Blender 4.5.14 LTS verified 701,252 triangles and 53 packed images in 561 source sections. The artist file reorganizes them into 404 meshes. The 1,407,804 regrouped corners kept their material bindings and UVs with a maximum rest position change below 0.8 μm. Both local stops on each of ten constrained mechanisms were exercised. The largest absolute height offset between the bottom of a free model and its nominal support was 0.09 mm. | Inspect near-field details in both eyes at native resolution. The number measures geometry alignment only. |
| Objects | 31 GLBs representing all 38 interactive instances, 131,124 unique triangles. The furniture archive contains another 11 GLBs with 95 named parts and 313,406 triangles from the fixed mesh. The parts archive exports those same 95 pieces individually, with a parent transform and digest. The Khronos validator reported zero errors and warnings across all 137 models. The isolated parts also matched the assembled nodes in vertex attributes, material parameters and embedded image bytes. Reimporting the furniture into station coordinates recovered corner positions to within 0.10 µm, normals to within 0.31° and the exact texture coordinates. Blender checked the files on import. The offline viewer passed full WebGL and image fallback checks. | Verify in the receiving engine's own lighting, scale and collision conventions. |
| Material import | A clean 5.8.4 commandlet project generated the five environment materials, two interface materials and five input assets with just two small lighting maps. In another pass two test scenes bound different maps named `cork`. Reading the imported packages back confirmed independent wrap and clamp modes, resize, colour space, normal orientation and mask compression. Both commands ended with zero warnings and errors. | This checks resource generation. A complete additional scene also needs geometry, physics, UI and device tests. |
| Shared C++ | Kinematics, local MuJoCo, layout, gesture logic, panel navigation, contact projection, invalid packets and disconnects are exercised by native tests. | Verify the runtime tracking inputs on hardware. |
| Python and Newton | Three teaching rigs, arm and tool commands, contacts, saved layouts, all 11 mechanisms and per-session policy selection. | Timings depend on the CPU, Warp cache and load. |
| Mac | Unreal Engine 5.8.4, Apple silicon. The locally signed Mac app was tested in a 764 × 458 window on a Retina display. A mouse click started the Franka demo, which lifted and replaced the tea tin. After moving the menu to the right via Help, clicking Scene and then Living room changed the view. Desktop and mobile-preview rendering are separate checks. README images come from the desktop gallery. | Headset graphics, comfort and tracking require a wearer. |
| Android | Signed package installed on an API 36 ARM64 emulator. Local dynamics and the Newton reverse tunnel use separate native tests. | A virtual phone lacks the PICO compositor and tracking runtime. |
| Virtual OpenXR | The signed app ran on an ARM64 Android emulator with two Vulkan views. Simulated hands selected rooms, changed robots, moved the menu and initiated contact lifts. See [the images and test conditions](#stereo-on-a-virtual-android-device). | Poses, hands and the test compositor differ from PICO hardware. |
| PICO Space Pro | An earlier development APK opened an OpenXR session and returned head poses on B3110, Android 16, OS 6.3.3. The runtime advertised hand and body tracking. Hand data were empty with a permission diagnostic. | The candidate adds a permission request. Installation of this build, real hand joints, controllers, optional trackers, USB and sustained headset rendering still need a connected headset. |

Local runs passed six C++ tests and 141 pytest cases with Newton and a JDK installed. Both Unreal runs integrated actual contact dynamics. The Android rows use the native harness on the emulator, independently of its display. Peak heights below are relative to the initial position and rounded to 0.1 mm.

| Run | Franka Panda | Galbot G1 | Unitree G1 |
| --- | ---: | ---: | ---: |
| Mac Unreal · local | 142.7 mm | 142.3 mm | 142.6 mm |
| Mac Unreal · Newton | 142.7 mm | 142.2 mm | 142.4 mm |
| Android ARM64 · local | 142.2 mm | 141.6 mm | 142.3 mm |
| Android ARM64 · Newton on Mac | 142.6 mm | 141.7 mm | 142.3 mm |

Frame timing affects command batching, so peak heights can vary slightly between runs. These measurements describe the demo trajectory and do not quantify calibration or real robot accuracy.

### Deadlines and host load

The interactive client pauses after 250 ms without a usable reply. Avoid running resource-intensive builds or rendering during timing checks. The same machine scheduled both compute and graphics for the following tests.

| Workload | Observed result |
| --- | --- |
| Native Android client, with Unreal packaging | A Unitree request timed out. The host discarded a 301.8 ms advance. |
| First repeat after packaging | A Galbot request also timed out. The host discarded a 279.9 ms advance. |
| Second repeat, same binaries and timeout | All three native Android clients completed. Peak round trips in robot order were 18, 49 and 85 ms. |
| Native Mac client during rendering and compilation | A Franka run paused after step 384. The host discarded a 336.9 ms advance. |
| Repeat with rendering and compilation stopped | The Mac clients passed with peak round trips of 190, 20 and 113 ms. |
| Candidate native Mac client during Unreal movie export | Franka paused twice, after a 319.8 ms wait at joint step 558 and a 290.7 ms wait at hinge step 77 in the repeat. |
| Same candidate, Unreal export paused | All six C++ tests, 141 Python tests and the three Newton clients passed. The clients lifted the tin 142.7, 141.7 and 142.4 mm with peak round trips of 72, 142 and 32 ms. The 250 ms timeout was unchanged. |

The wall time of a request includes time spent waiting for the operating system. In one earlier four-step advance, 321 ms elapsed while the host thread used 11 ms of CPU time. These tests cannot isolate the cause of each stall. The optional body inputs produced an approximately 18 mm tool offset for 90 mm of simulated waist sway. Results from the packaged OpenXR client appear [below](#testing-the-packaged-client-with-a-newton-companion).

### Pinching a narrow vase neck

In [the Newton contact test](../tests/test_newton.py), move the clay vase to the island and the tea tin to a clear spot. Each arm starts with an 80 mm pad opening. The pads have clearance on both sides of the neck. The same opening at the belly would intersect the vase. Close, lift 75 mm, lower, release and withdraw. The following measurements use the shared simplified finger geometry and the Mac CPU solver. The neck collider measures 68.2 mm in diameter. The leaves and stems are visual detail. A top-down approach with the arrangement in place can put the wrist through the branches. Choose **Scene → Edit layout → Assets → Clay vase → Remove stems** before a neck grasp. The solver always models the empty vessel. In the editor, moving the vase across areas, undo, redo and saving preserve that choice.

| Measurement | Franka Panda | Galbot G1 | Unitree G1 |
| --- | ---: | ---: | ---: |
| First bilateral contact, pad separation | 68.0 mm | 67.9 mm | 67.9 mm |
| Lift at step 1,021 above nominal start | 71.4 mm | 68.1 mm | 70.5 mm |

The [standalone test](../tests/standalone.cpp) moves the same two items using the layout constraints, resets local MuJoCo and runs the matching command sequence for 2,220 steps. On Apple silicon it measured the following.

| Measurement | Franka Panda | Galbot G1 | Unitree G1 |
| --- | ---: | ---: | ---: |
| First bilateral contact, pad separation | 68.0 mm | 68.0 mm | 68.0 mm |
| Lift at step 1,021 above nominal start | 72.2 mm | 69.1 mm | 71.5 mm |
| Final distance from start | 2.5 mm | 4.4 mm | 1.7 mm |

The same C++ test on API 36 ARM64 produced the same rounded openings and heights. Compared with the Mac run, the largest absolute difference in lift was under 0.001 mm, and the largest difference in final offset was under 0.01 mm. These are comparisons of two local MuJoCo builds. The Newton measurements above are independent.

The compliant pads can move further after initial contact. In an earlier pass 6 mm lower, one pad retained force when the fingers opened. At the revised height both pad forces dropped to zero before retraction. Each vase stayed upright after release. The test requires a lift over 55 mm, no contact before closing, a bilateral grip and a return within 8 mm of the initial position.

### Menu placement

The shared interaction tests project the compact and expanded panels from both eyes at a 72 mm eye separation. They check both docking choices at every apartment stop. Switch sides via **Help → Dock right**, hide the menu, turn and recall it with an open palm. The dock should reappear on the right for this session. Keep **Pause** and **End demo** accessible while a lift is running. Verify letter size, comfort and hit accuracy on a headset separately.

### Connection recovery

The live test also advances the client clock beyond the deadline with an outstanding request, checks that no further step is applied and rebinds to a paused session at step zero. Interaction tests check that loss of a host wakes a hidden dock only once and leaves an active layout draft intact. The user must explicitly reconnect and restart.

### UV precision in the scene pack

The 571,976 tiled triangles include 565,980 with a uniform metal fraction per section. An offline half-precision conversion collapsed 400 material triangles and reversed 22. The renderer restores the residual before interpolation on uniform sections. The 5,996 triangles in mixed-finish sections keep per-vertex values and ordinary half-precision UVs. None of the tiled triangles collapsed or flipped in the deployed representation. Across the fixed lightmap the maximum error fell from one texel to 0.000245 texel or less. The conversion introduced zero additional zero-area lightmap triangles. There were no additional orientation flips. Narrow features that already sample a single edge include sewn piping. These are numerical checks of the mesh and upload format. They do not measure rasterization on a headset.

## Repeatable automated checks

Install the dependencies in [Build](build.md). Run `tools/verify.sh` with port 49371 available. This checks generated catalogues, regenerates MJCF, compiles native tests, runs pytest and starts a companion just long enough to exercise the real C++ client. Use a Python environment with the `newton` extra and check for skipped suites. The [Ubuntu workflow](../.github/workflows/verify.yml) runs this path on Ubuntu 24.04.

- Compare arm positions and orientations, check reachable and invalid goals and move each gripper. A lift requires opposing contact forces. Opening the gripper must release the object again.
- Move all sliding, hinge, spring and ball mechanisms. Sweep 61 positions per mechanism per robot and inspect contact depths. Check free-body settling separately.
- Validate library references, duplicate IDs, shape dimensions, unsupported placements, static intersections, cancel, undo, redo and saved layout compatibility.
- Test missing input, lost capture, menu access, malformed frames, wrong revisions, slow responses and expired sessions. Run the example host policy through the same wire client.

### Slow client, fast reply

The [cadence client](../tests/cadence.cpp) uses the production transport, controller and lift policy without Unreal. It requests a 40 ms pause between calls, with two deliberate 90 ms intervals early in each lift. These are wall times of a native process on a Mac. The host ran the Newton CPU backend throughout. The timing change only affects the batch size. It does not change the integration step, queue depth or 250 ms lease.

| Robot | Previous elapsed | Revised elapsed | Previous peak | Revised peak |
| --- | ---: | ---: | ---: | ---: |
| Franka Panda | 48.46 s | 11.37 s | 142.69 mm | 142.43 mm |
| Galbot G1 | 48.25 s | 10.81 s | 142.39 mm | 141.76 mm |
| Unitree G1 | 48.27 s | 11.41 s | 142.34 mm | 142.38 mm |

With the original limit each run ended at four steps per call. With the first-poll allowance all three recovered to 25. The revised runs advanced 8.902–8.934 seconds of simulation. The differences in the peak reflect changes in command sampling and observation times. All six final heights were within 0.11 mm of the original position. Wall time includes host scheduling, and these single-run values are not a headset frame-rate measurement.

To reproduce the current behaviour, start `pico-robot serve --warmup all` and wait until it is listening. In a separate terminal, run the following.

```sh
cmake -S . -B build/cadence -DCMAKE_BUILD_TYPE=Release
cmake --build build/cadence --target cadence_client
build/cadence/cadence_client 40
```

## Verify the model downloads

With the authoring dependencies installed, put `Cloud-Home-Objects.zip`, `Cloud-Home-Furniture.zip` and `Cloud-Home-Parts.zip` from the matching tag in one directory. Run `python -m tools.author.check_models --parts --folder /path/to/downloads`. This reopens each GLB, checks the model manifest and matches each triangle against the compiled scene. Together the object and furniture files contain 444,530 triangles. The part files reuse the furniture's 313,406 triangles. Each of the 95 local pivots and parent offsets is checked against the complete assembly. A successful comparison confirms the export preserves the authored placement and surface detail. It does not measure physical accuracy against manufactured objects.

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

Run `python unreal/Tools/compare_views.py frames/` to check the whole daylight gallery after a fresh start. The check detects an unlit room even when the menu or a bright window adds contrast. It ignores alpha. The Android inspection tool applies the same check.

For a check of removable surfaces use `-PicoViews -PicoFrames=layout+coffee+salon -PicoWithoutDecorations`. The edit menu should offer **Add stems** and the selected vessel should show an empty lip. This command prepares a temporary editor draft and never writes it to disk. Check that the stems return in a normal gallery run.

For a visibility comparison, run `-PicoViews` twice at the same resolution. Save the first set of images before repeating the run with `-PicoAllGeometry`. The second run keeps the engine's frustum culling and disables the app's wall test. For this comparison only use `-ExecCmds="r.BackbufferQuantizationDitheringOverride 32,t.MaxFPS 60"` on both editor runs to reduce changes in the last colour bit between frames. Use `python unreal/Tools/compare_views.py first/ second/` to check every RGB pixel at each inspection camera, including thin doorway edges. This expects a fixed renderer, image size and exposure. If there are differences, inspect the reported rectangles and compare another pair with identical flags to rule out temporal noise.

At 1,440 × 882, two of 39,372,480 pixels differed between the two 31-view runs. A second capture with the wall test enabled differed from the first by seven pixels. One was the same point in the Galbot view at (979, 617). In both captures with the test on, the clock view at (712, 426) differed from the full-geometry version by up to 9 levels out of 255. Sample rays through that pixel met the retained clock geometry about 50.3 cm from the camera. No continuous missing surface was visible. The strict pixel comparison still reports a difference. Its error threshold was left at zero.

`test_partitions` checks gaps, eye offsets, orientation, dynamic shapes and invalid rectangles. For every excluded static batch it traces rays from the eye centre and eight corners of the padded eye box to a 3 × 3 × 3 grid on the batch bounds. Each ray must hit a front-facing triangle. The compiled apartment had 128 opaque rectangles. All 163,053 sampled lines of sight from the 11 room stops to excluded batches met this test. A further 362,799 samples passed from the 27 explicit camera positions. The other four views use the default spawn. Run `python unreal/Tools/compare_views.py --geometry build/tests/test_partitions` after the native build to check the actual inspection camera coordinates. This runs in `tools/verify.sh` as well. The application excluded 201,586 triangles from the living-room stop and 94,034 from the island before the engine performed its own frustum test. These counts describe geometry. Use headset frame timings to evaluate performance.

For a single-view Metal preview of mobile shaders add the following launch options. They apply only to this process. The headset uses multiview, hardware sRGB encoding and 4× MSAA.

```sh
-FeatureLevelES31 "-ini:Engine:[/Script/Engine.RendererSettings]:r.Mobile.UseHWsRGBEncoding=False,[/Script/Engine.RendererSettings]:r.Mobile.AntiAliasing=0,[/Script/Engine.RendererSettings]:r.MSAACount=1,[/Script/Engine.RendererSettings]:vr.MobileMultiView=False,[/Script/Engine.RendererSettings]:vr.InstancedStereo=False"
```

### Checking the first frame

A cold Mac ES3.1 preview originally exported a welcome view with 75.9% of its pixels black. A second run with warm shaders looked correct. Waiting for the whole material library added about 64 seconds. The Mac editor now checks materials in the active scene and waits for 12 quiet frames after a pending compile. The same five-camera cold run then waited 6.93 seconds for shaders and passed the image checks. This is time in the editor's capture path only. Cooked headset builds do not invoke this editor-only code.

### Exporting the 20-shot walkthrough

Use the Mac editor above with the default Cloud Home scene, the three included rigs and local MuJoCo. Allocate several GB for the PNGs. The camera, lens and timing for each shot live in [CloudTour.cpp](../unreal/Source/PicoRobot/CloudTour.cpp). The cameras are synthetic. This tool ignores saved layouts and requires an offscreen editor run with the headset disabled.

```sh
"$editor" "$project" -game -NoHMD -NoSound -unattended -nosplash -nop4 \
    -stdout -FullStdOutLogOutput -PicoGallery -PicoTour -TourStride=1 \
    -RenderOffscreen -windowed -ForceRes -ResX=2560 -ResY=1440 \
    -NoVSync -ExecCmds="t.MaxFPS 90" > tour.log 2>&1
grep -E 'PR_LIFT|PR_CLIP_END' tour.log
frames=$(sed -n 's/^.*PR_TOUR_DIR //p' tour.log | tail -1)
test -n "$frames" && grep -q 'PR_CLIP_END frame=1779 ok=1' tour.log &&
    ffmpeg -framerate 30 -i "$frames/pico-shot-%05d.png" \
        -vf scale=1920:1080:flags=lanczos -c:v libx264 -crf 16 \
        -pix_fmt yuv420p -movflags +faststart cloud-home.mp4
```

For a fast framing check, set `-TourStride=30` and stop after inspecting the 60 nonconsecutive frames. A full run produces 1,779 frames at 30 fps in a fresh `CloudHome-*` folder inside `unreal/Saved/Screenshots/MacEditor`. At stride one the export stops with an error if any robot fails to complete the lift, lifts the object less than 120 mm, or lacks bilateral contact above 100 mm. Each arm advances at 500 physics steps per simulated second. Export speed does not indicate real-time frame rate. The command above creates the raw silent sequence. The release adds shot labels, chapter markers and English subtitles during encoding.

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

### Upgrading a saved layout

Use a disposable ARM64 installation and keep the same application ID and signing key across the two builds. The older Development app uses external app storage. The Shipping app looks for its internal layout first. When that file is missing, it also checks the previous app-specific directory. Loading does not change the old file. A different scene fingerprint or an invalid placement must never be accepted.

For a migration test in the separate preview package we placed a 1,140-byte `PRL1` layout in the old directory. It rotated the camera by 15° relative to the supplied placement. A test-only startup check in the Shipping build used the app's normal loader, editor and save routine. It read the 15° change, turned the camera another 15°, removed the stems and saved. After a cold restart the internal `PRL2` file took precedence, with the full 30° change and the stems still removed. Both reads matched the serialized state and the old external file was byte-identical. The probe and its status files are absent from the distributed APK.

## Mobile rendering on an ARM64 emulator

For an additional mobile graphics check on Apple silicon, start a disposable ARM64 Android emulator with Vulkan support. We used an API 36 AVD at 1280 × 720 with a host GPU. Install Pillow and put the Android SDK's `aapt` and `adb` on PATH. Set up both Mac and Android dependencies as in [Build](build.md).

```sh
python unreal/Tools/android_views.py --serial "$SERIAL" \
    --frames welcome operation salon coffee rangefinder
```

The tool copies the project into `build/mobile-qa`, builds a separate Development APK, installs it only on the specified emulator and pulls the requested screenshots to that build's `dist` directory. The first Android cook compiles a separate set of mobile shaders. Omit `--frames` for every inspection camera. Use `--skip-build` only for repeat captures of the same revision.

The test package is `org.auromix.picorobot.preview`. It retains the mobile Vulkan renderer and disables headset startup, stereo, multiview, hardware sRGB encoding and MSAA. It runs with a single viewport so the emulator can display the output. The check rejects missing frames, flat-colour outputs and missing Vulkan or scene startup logs. Inspect the images visually for material and geometry issues. This test does not validate the OpenXR build or headset performance.

## Stereo on a virtual Android device

![Per-eye Unreal rendering of the living room in the Android test runtime](images/stereo.png)

For this run the API 36 ARM64 emulator loaded the signed APK through a local test build of [Monado](https://gitlab.freedesktop.org/monado/monado/-/tree/3bb5acd1ab61127e738bf0f83d491548ed562fc5) and an [OpenXR broker](https://github.com/KhronosGroup/OpenXR-Android-Broker). Neither test component ships with the project. The simulator supplied head positions, orientations and two sets of 26 hand joints. A pinch on the right started the Franka demo. The same hand then selected the living room, hid the menu and switched sides through Help after a left palm recalled it. A second pinch sequence returned to the island and changed the active robot to Galbot G1.

The emulated graphics stack rejected layered hardware buffers. On the test device the runtime exposed a two-layer Vulkan image to Unreal. It copied the two submitted layers into separate regions of a shared buffer. The display path also used blocking synchronization and disabled depth submission. These changes affect performance and composition. The test does not measure headset refresh, lens correction, motion latency, hand permission or tracking quality. No additional code was added to the shipping APK to inject poses or save images.

The **OpenXR-Android-Simulated** folder in `Cloud-Home-Views.zip` contains undistorted left/right pairs before compositor scaling. Each eye has 896 × 1,008 pixels, with a 65 mm baseline. At the island 920 of 934 mutual matches passed the alignment check. Median absolute vertical disparity over all matches was 0.10 px. A separate check of the scaled virtual display with the hand visible (800 × 800 per eye) gave 884 of 896 and 0.12 px. The cushion close-up gave 1,859 of 1,874 and 0.03 px before scaling. An individual feature match can be wrong. These figures only establish evidence of stereo separation and alignment in this fixture.

To recheck the archived PNGs with Python, run the following from the repository root. Use a separate environment for the optional image analysis packages.

```sh
python3 -m venv .venv-stereo
.venv-stereo/bin/python -m pip install numpy opencv-python-headless
.venv-stereo/bin/python unreal/Tools/check_stereo.py docs/images/stereo.png
.venv-stereo/bin/python unreal/Tools/check_stereo.py path/to/OpenXR-Android-Simulated/*.png
```

The [checker](../unreal/Tools/check_stereo.py) assumes parallel, symmetric, rectified projections. It uses bidirectional SIFT matches with a 0.73 nearest-neighbour ratio test. At least 26 features must match. More than 70% must be within 2.5 px vertically and one fifth of the eye width horizontally. Subpixel displacements of at most 0.8 px include the distant skyline. To check direction, at least 24 aligned matches and a quarter of the aligned set must have larger displacements. At least 95% of those must have positive disparity. The median vertical error must stay below 1.5 px and the middle 60% of horizontal disparities must span more than 0.55% of the eye width. Numerical tests cover swapped eyes, repeated images, constant shifts, two-way disparity, sparse features and vertical error. These thresholds apply to this set of views.

### Saving and editing a layout in the APK

On the virtual headset, open **Living → Edit layout**. Select the clay vase, remove the stems and rotate the camera left by 15°. Undo and redo that rotation, then save. Force-stop the app, start it again and return to the living room. The saved view and two close-ups matched the three corresponding captures after restart pixel for pixel across both eyes. In the stereo folder compare `coffee` with `edited` for the vase, and `rangefinder` with `camera-turned` for the camera.

Pinch the camera directly, drag it towards the bowl and release it on the clear tabletop. Try the same action over the bowl. The orange outline in `occupied` shows the rejected pose. After release the camera stayed on the table at the last valid placement. Dropping the tracked hand mid-drag also cancelled the preview. Cancelling the draft preserved the saved angle. Choosing **Defaults** and saving restored the original angle and the stems.

The test used a virtual Android device with a synthetic hand. Repeating this sequence on a headset is necessary to judge pointing precision and tracking loss in use.

### Testing the packaged client with a Newton companion

A virtual Android device and the Newton CPU companion shared an Apple silicon Mac. ADB reverse forwarding carried the standard loopback protocol. The operator selected each robot and **Host · Newton** in the app using synthetic hands. The companion timing probe measured request processing, peak lift, return height and whether both fingers contacted the tin. The app's **Try a lift** command drives the arm through the normal grip and release sequence.

We first tested a build with a fixed threshold for deciding when to request more steps. During one timeout, the app reported 347 ms while the longest measured host advance in that session took 27.2 ms. Lowering the simulated eye resolution alone did not eliminate the problem. With 640 × 720 per eye and no continuous image readback, the virtual runtime measured a 761 ms gap between two submissions near a disconnect. The Mac was also scheduling the entire emulated device. Host compute duration, time until the client reads the reply and the compositor frame interval are different quantities.

In that configuration 3 of 14 instrumented sessions reached the end of the demonstration, one per robot. Other sessions were interrupted, including an operator stop and restart during a robot change. Even in the successful sessions an 8.9 second simulation could take over 40 seconds of wall time. This exposed a problem with the batch policy on slow views. A 40 ms display interval made the old 32 ms growth threshold unreachable even when every reply was ready at the next poll. See the [transport rules](protocol.md) for the revised limits.

We repeated the same exercise with the signed candidate and the revised batching policy. Three of eight sessions completed, one per robot. Each completed run showed two-finger contact, a lift and release, and retraction. A negative final offset indicates an object slightly below its starting height.

| Robot | Completed / started | Last step of completed run | Peak lift | Final height offset |
| --- | ---: | ---: | ---: | ---: |
| Galbot G1 | 1 / 1 | 4,460 | 142.2 mm | −0.1 mm |
| Unitree G1 | 1 / 5 | 4,463 | 142.4 mm | −0.1 mm |
| Franka Panda | 1 / 2 | 4,466 | 142.7 mm | −0.1 mm |

During the second Unitree interruption the virtual runtime logged consecutive submission intervals of 640 and 479 ms. The 250 ms timeout remained enabled. An independent check stopped the host while Galbot was running. The client paused and offered explicit reconnection, shown in `disconnect.png`. The device and host shared one computer. These small runs show that a complete interaction works in this environment. They provide insufficient evidence of sustained reliability or end-to-end performance on a physical headset.

## PICO runtime and hand permission

The earlier headset session selected `/interaction_profiles/bytedance/pico_ultra_controller_bd` and warned about three duplicate localized action descriptions. The Unreal 5.8 asset generator now assigns distinct labels. Reopening the saved input context and four actions in a separate editor process verified four unique axis mappings, one each for trigger and grip on each hand. Verify the actual input values and startup log again on the headset.

The PICO OS 6.2.1 and 6.3.1 emulators on an Apple M4 accepted earlier signed builds during development. In these sessions the system repeatedly terminated its launcher. Activity Manager kept the app launch pending and no PICO Robot process appeared. The host also reported a Metal compiler abort in the emulator. These sessions only establish package installation. They supply no evidence of working OpenXR tracking or rendering.

With a JDK on the path, [the permission test](../tests/test_hand_permission.py) extracts and compiles the Java code that Unreal inserts into the activity. A simulated Android service checks a single prompt across repeated resumes, grant, denial, cancelled and unrelated responses, revocation, return from settings, an absent permission and a security exception. The C++ test checks which states permit hand samples. APK verification also looks for the permission bridge in the optimized code. The on-device prompt, OpenXR joint data and gestures still need the following checks.

## Headset release gate

1. Install the candidate on an authorized headset and start from the launcher. Confirm correct stereo in both eyes, room scale, floor height, text legibility and a paused start. Resume after removing and replacing the headset. Stale movements must be cancelled.
2. Begin with controllers asleep. Allow hand tracking and verify the input status in **Control**. Use one hand for selection, dragging and menu recall. Switch sides. Lose tracking while dragging and make sure reacquisition needs a new pinch. Deny the permission separately and confirm the controller path remains usable.
3. Switch between the available robots and arms. Move a joint, command a Cartesian offset, change orientation and operate the gripper. Run the lift and release for each robot. Observe whether the tea tin stays upright after release.
4. Visit every named area. Move and rotate a book, try an invalid placement, undo, redo, save and relaunch. Cancel a second edit and confirm the saved layout survives. Check a hinged door, drawer, spring button and ball lamp.
5. Test grip and trigger with each controller. When supported, calibrate the optional body trackers, enable body input and verify each pose independently. Start **Body trim** from rest. Check the active tool moves horizontally and confirm that resuming sets a new neutral position. Disconnect each tracker in turn. When a required pose is lost the policy must pause, return to manual and require a new selection. Confirm the external policy receives absence for missing poses.
6. With both Mac and Ubuntu companions, check direct control, a host algorithm, 2 ms single stepping, pause and cable removal during motion. Reconnect explicitly. No stale commands should resume.
7. Measure sustained frame timing, missed presents, thermals and memory in the furnished room, while operating each robot and with the menu visible. Save aggregate results with the headset OS, rendering settings and exact release version. A preview or a short head-pose counter is insufficient.
