# Verification

Run the C++ and Python tests in [Build](build.md). The default C++ suite covers forward/inverse kinematics, contact and open-jaw controls, manual incremental transfer, clutch loss, replay isolation, gaze dwell, button hit regions, finite geometry and malformed frames. Python covers protocol, leases, limits, logging and Newton integration. The Newton tests require the newton extra. A skipped solver suite is not a physics pass.

For live protocol testing start `pico-robot serve --warmup all` and run `build/live_client` in a second terminal. It uses the headset's C++ connection class. Test snapshots against the same criteria as the viewer.

On a developer headset install a debug build and use the following scenarios separately. Each command launches a test. Wait for completion in the application log before starting the next one.

```sh
adb -d shell am start -S -n org.auromix.picorobot/.RobotActivity --es scenario gallery
adb -d shell am start -S -n org.auromix.picorobot/.RobotActivity --es scenario usb
adb -d shell am start -S -n org.auromix.picorobot/.RobotActivity --es scenario eye
adb -d logcat -d -v raw -s PicoRobot:I '*:S'
```

Gallery renders fixed-camera images in the app's own GPU framebuffer and runs the local solver. USB needs the running host with the reverse tunnel. It checks transfer and playback on the device. Eye captures one virtual left-eye image in an active immersive session. None of these captures room imagery. Debug outputs are in the app files folder. Build a release APK for normal operation.

For wearer acceptance, run a full manual transfer using the side grip and trigger, repeat with the alternate hand, test controller loss while moving, pause, lift the headset and resume. Check pinch selection and head dwell separately. Record a short consented trial, inspect validity flags and confirm playback stays isolated. Verify that losing the host freezes motion, then reconnect and require a fresh command. Offscreen checks and automated trajectories do not establish comfort, sustained refresh, or wearer tracking quality.
