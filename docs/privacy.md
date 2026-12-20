# Data and replay

The simulation runs without camera or microphone permissions. The app does not request eye-gaze data. It reads the runtime's view, head pose and supported controller or hand observations for interaction. OpenXR tracking may be predicted or fused. It is distinct from physical camera frames, IMU samples and the headset's internal tracking sensors.

An in-memory buffer of recent simulation states permits instant replay without recording personal tracking data. Replay disconnects from the physics service. The buffer is limited to 7,200 observations or 90 simulation seconds, and resets on scene changes. During repeated demonstrations the previous completed loop may be displayed. App restart clears the buffer.

**Record** requires confirmation on the same button. It creates a timestamped JSON Lines stream in the app-specific files directory. **Stop** or loss of focus closes the recording. Files can contain sensitive motion and hand-joint data. Obtain permission from participants and keep the files private. The app does not upload these recordings.

```sh
adb -d shell ls /sdcard/Android/data/org.auromix.picorobot/files
adb -d pull /sdcard/Android/data/org.auromix.picorobot/files ./recordings/
```

| Stream | Contents |
| --- | --- |
| bind | schema, epoch, pack id, revision, backend, eye size and fixed step |
| frame | monotonic sample and submission times, predicted display time in the OpenXR clock domain, reference pose, eyes and FOV, input validity and poses, available velocities, controller actions and hand joints, target and displayed simulation snapshot |
| end | number of samples dropped by the bounded writer |

OpenXR poses retain the local OpenXR basis. Origin is the bench anchor expressed in the converted tracking basis. Robot and cube positions use bench coordinates. Missing tracking must be interpreted using flags and nulls. A successful frame submission is not a measured photon time.

An optional host stream is enabled separately with `pico-robot serve --usb --record ./recordings/host`. It saves commands, joint efforts in SI units, solver states and active shape-pair normal forces. Match streams by epoch, pack, sequence and simulation step. The USB protocol sends task-space commands and simulated state, not hand skeletons, recordings or camera video.

Android may remove the app files on uninstall. Export first. Keep records, keys, device identifiers and proprietary robot data out of pull requests.
