# Roadmap

## 0.3 candidate · local teaching and layout

The current workbench runs the Unreal renderer, input handling, menu and layout editor on the headset. It offers local MuJoCo dynamics and a Newton companion for Mac and Ubuntu. The three fixed-base robot packs, shared library, Cloud Home scene and lift, body trim and host policy examples exercise the extension points. See [verification](testing.md) for the evidence at each layer.

## Hardware qualification · before a stable release

1. Verify the signed package, cold start and immersive rendering on a connected PICO. Resolve any hand permission, extension or resume issues on the device.
2. Complete the bare-hand flow first, then qualify controllers and optional body trim. Check calibration, loss of each pose, pausing and recentering. Device absence should never become a synthetic command.
3. Repeat local and connected control in the apartment. Measure motion, frame times, image quality, memory and power under sustained use. Keep the same physics, object identity and editing rules if a lighter rendering preset is needed.
4. Confirm upgrades preserve saved layouts for matching revisions. Verify macOS and Ubuntu companion setup against the release tag. Publish device results with the build and OS versions.

## Compatibility work · driven by a second implementation

- Add a separately licensed scene with its own library, lighting, collision shapes and layout. Ensure installing it leaves the home and its saved placements unchanged.
- Validate a robot with a different arm topology through the pack loader. Treat new gripper types, base navigation, walking and balance as explicit model changes with their own fixtures.
- Exercise a second solver and a third-party policy on the existing conformance tests. Version the transport when slot semantics or timing change. Preserve the ability to use the local app offline.

## Physical equipment · separate project gate

A later hardware adapter can share the robot identifier, coordinate transforms and high-level goals. Before enabling any actuation, validate joint names, signs, limits, tool frames and a device-specific stop and authorization path. Simulation state is never a hardware reset or enabling signal. The current app and companion issue no hardware commands.

Training, dataset collection, real-world reconstruction and task scoring are outside this roadmap.
