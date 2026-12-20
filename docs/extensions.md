# Replace one component at a time

## Add a robot

A pack is a versioned description in metres and radians. Copy a JSON file under [packs](../packs). Assign a unique lower-case id matching its filename. Select an existing mechanism, set dimensions, shoulder locations, homes and physical joint limits, then run the generator.

```sh
python tools/catalog.py
python tools/catalog.py --check
cmake --build build
ctest --test-dir build --output-on-failure
python -m pytest
```

Commit the source pack and both generated catalogues. Rebuild the viewer and reinstall the host package. A canonical JSON digest guards against loading different pack revisions. Its first 24 hexadecimal characters identify a revision. The digest provides compatibility checking, not authentication.

| Mechanism | Joint coordinates in order |
| --- | --- |
| articulated | base yaw about +Z, shoulder, elbow and wrist about local +X, compensated yaw about local +Z, then two inward finger slides |
| cartesian | X, Y, Z at the tool centre, then two inward finger slides |

The current workcell supports one or two vertical parallel grippers. The second arm is independently selectable. Every actuator target passes bench and joint checks. Mechanical classes, joint order, tool reach, limits, finger geometry and visual geometry must agree. Never relabel an educational model as a vendor robot. For a different topology implement kinematics, the host model factory, drawing and the state codec together with cross-endpoint fixtures. A URDF by itself does not specify the application semantics.

## Add an algorithm

The selector offers a time-based pick-and-place, direct user targets, and lateral alignment. A fourth mode appears when the host operator supplies an external algorithm. Try the bundled example from the repository root.

```sh
PYTHONPATH=examples/policy pico-robot serve --usb --warmup all --policy scan:create
```

In the headset select the USB simulator, wait for a connection and cycle the policy to **Host policy**. The first arm follows a low-speed scanning path. The factory receives a pack and returns a policy implementing `sample(state, requested, arm)`. The output is one immutable Target per arm. See [scan.py](../examples/policy/scan.py). The host applies reachability, rate and torque limits. The policy must finish within the control budget. CPU-heavy inference should run outside the control loop and publish bounded, fresh targets.

The Python operator explicitly loads an installed module using `module:factory`. This executes trusted local Python code with the operator's permissions. No network message may select or import modules. Local policies implement the C++ Policy interface in [policy.hpp](../core/include/picorobot/policy.hpp).

## Replace simulation

On the headset pass a Physics implementation to Workcell. For the host, use `--backend package.module:factory`. Its factory accepts a pack and returns an isolated world implementing [Backend](../host/pico_robot/model.py). Preserve the fixed 2 ms interval and the order of each arm's coordinates. Provide a new state after every integration. Simulation reset creates a fresh state. Diagnostics may report native forces and step-level data.

Physical robot drivers are outside this protocol. A future hardware gateway needs an independently authorised command path, hardware-side limits, explicit enable, reference calibration, stop behaviour and validation against that specific robot. Do not connect a simulated reset, playback, or policy output directly to hardware.
