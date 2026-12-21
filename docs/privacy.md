# Local operation and permissions

PICO Robot starts with simulation paused and local dynamics selected. The application has no login, cloud scene service, task history, dataset export, training job or included hardware driver.

| Data | Where it is used | Retention |
| --- | --- | --- |
| Head pose, controller rays, hand joints and pinches | PICO menu, selection, manipulation and tracking-loss checks | Current interaction state in memory |
| Optional body tracking | Runtime pelvis and ankle estimates, transformed into the station frame | Current poses in memory. Body trim keeps a neutral and previous stance offset until deselected. In linked mode, enabled and available poses are sent to the companion. |
| Layout | One starting placement per free object, keyed by scene fingerprint | Saved locally only after **Save and reset**. Reopen the editor and restore defaults to replace it. |
| Commands and physics | Local solver, or the selected companion over USB | Runtime state. The included companion logs connection and pack events. |
| Diagnostics | Development builds emit engine logs, tracking counts, simulation time and test results. The explicit developer gallery writes screenshots of virtual content. | Managed by the local engine and OS. Gallery and smoke commands are compiled out of Shipping. |

The app requests `com.picovr.permission.HAND_TRACKING` on runtimes that expose it. The input adapter skips hand joints while permission is pending or denied and checks again after resume. A compatible controller can still operate the menu. A runtime without this permission may supply standard OpenXR hand tracking. Body tracking starts disabled. Enabling it requires a supported runtime, compatible devices and calibration in the headset system. The app has no access path for raw camera images, microphone audio, spatial reconstruction, IR streams, tracker IMU samples or eye video. Platform tracking uses the headset operating system's own facilities.

The manifest allows sockets for the optional loopback link. The application uses a fixed localhost port. USB debugging and ADB are needed for sideloading and for the optional reverse tunnel. Authorize only computers you trust. `pico-robot serve --usb` removes a rule it installed on normal exit or Ctrl+C. If the process was killed, check `adb -d reverse --list` and remove only its rule with `adb -d reverse --remove tcp:49371` when needed.

The optional `pico-robot doctor` command reads local dependency versions and ADB device, application and forwarding status. It prints its findings to the terminal. It does not read hand samples or save device logs.

During linked simulation, the host sees the selected packs, edited starts, arm targets, object interactions and optional body inputs described in [PR3](protocol.md). Third-party policies and backends run as regular user code on the host. Review them before installation. A plugin can independently read files or use the network. No third-party code is fetched by the headset.

The local layout file is under the Unreal project saved directory in `Layouts/<scene>.prl`. It stores the initial object placements and any local choices about removable decorations. An Android Shipping build checks its internal save first. If absent, it can read a layout from a previous Development build in that package’s app-specific external files directory. The scene fingerprint, object order, poses and placement rules must match. Loading never overwrites the earlier file. Saving from Shipping writes to internal storage. The Android application opts out of automatic backup. The headset OS, Epic tools, Android debugging utilities and operating system diagnostics follow their own data policies.
