# PR3 · Local simulation transport

The native client uses a nonblocking TCP connection to `127.0.0.1:49371`. On a headset, `adb -d reverse tcp:49371 tcp:49371` maps that address to the companion on the attached computer. On a desktop both endpoints use the same loopback interface. A server handles one session at a time. It has no LAN listener, identity protocol or encryption. Run it only on a trusted local machine and keep the port private.

The wire carries simulation state, targets and optional tracked poses. Assets and executable code stay on their respective devices. Plugin names come exclusively from local process arguments.

## Coordinate system

* The station is the origin. X points to the operator's right, Y points away from the operator and Z points up. Cloud Home places the origin on the kitchen island. Its floor is at −0.8 m.
* Use metres, seconds, radians, newtons and XYZW unit quaternions. `pose` has seven scalars in `x y z qx qy qz qw` order. A tool pose is the target TCP in station coordinates.
* A robot arm is an ordered serial chain. Joint values follow `chains[arm].joints`. Finger positions in the state are two additional actuator displacements in metres. The command `close` runs from 0 for fully open to 1 for fully closed. Each pad travels up to 0.038 m.
* At the renderer boundary, station positions become `100 × (y,x,z)` in Unreal centimetres and quaternions become `(-qy,-qx,-qz,qw)`. The headset anchor maps the station into the current tracking origin. The MJCF exporter converts XYZW to WXYZ separately.

## Framing

Each row contains printable ASCII fields separated by single spaces, with a final LF. The limit is 16,384 bytes including LF. Integers are unsigned decimal with at most 18 digits. Use finite decimal floats, at most 32 characters per field. A repeated group in brackets below is expanded in order with no literal delimiters.

```text
PR3 B epoch robot robot_hash scene scene_hash N [index pose]×N
PR3 A epoch robot_hash scene_hash plugin newton
PR3 C epoch seq steps active policy mask [body_pose]×popcount(mask) [goal]×arms object value x y z
PR3 S epoch seq step [q… left right left_force right_force]×arms [pose value]×instances
PR3 E mismatch
PR3 E rejected
```

1. **Bind.** A new nonzero epoch starts on each reset, change of robot or scene, or change of solver. Robot and scene fingerprints come from the generated catalogues. An override uses a zero-based instance index and a valid upright pose on a compatible placement surface. Only free objects can have overrides. An omitted object keeps its published initial pose.
2. **Accept.** Both fingerprints must match. The two flags advertise the loaded policy and the built-in Newton backend. The companion resets the physics state and creates a fresh policy for this session. The client starts with a zero-step read.
3. **Command.** Sequence numbers start at 1 and advance by 1. The client has one request in flight. `steps` is 0–25 inclusive, each step lasts 0.002 s. The client starts with a limit of 12 steps per request. Slow replies reduce that limit to as few as four. Five fast replies in a row near the current limit allow one more step, up to 25. When a complete reply is ready on the first poll after sending, a round trip below 50 ms counts as fast and one above 75 ms halves the limit. After a missed poll or partial transfer the thresholds are 32 ms and 55 ms. A paused poll does not raise the limit. The 250 ms deadline applies to both cases. `active` indexes the selected arm from zero. `policy=1` invokes the installed algorithm once before this group of steps. A zero-step command reads state without calling the policy.
4. **Return.** The response includes the absolute step count, measured arm state and finger normal forces, then one entry for each object in manifest order. The scalar after the pose is joint displacement, angle, signed ball-joint projection or zero for a free or fixed body. A stale epoch, wrong step, invalid sequence, unbounded or malformed state ends the session.
5. **Stop.** A connected request older than 250 ms is discarded. The client pauses on loss. During initial connection the socket opening and world preparation have separate time allowances. The server enforces a 250 ms advance deadline and a 2 s read timeout after binding. A timeout can close the connection without an error row. Reconnect explicitly to start from the saved layout.

### Optional inputs and commands

| Field | Encoding |
| --- | --- |
| `mask` | Bits 0, 1 and 2 indicate a tracked pelvis, left ankle and right ankle. Serialize only present poses in that order. Zero is valid. |
| Joint goal | `J close q0 … qN-1` with a value for each controlled joint of this arm. |
| TCP goal | `T close pose`. Inverse kinematics and joint limits must succeed. |
| `object` | Zero means no interaction. Otherwise subtract one to obtain a zero-based instance index. |
| `value` | A mechanism target in metres or radians, within the asset's limits. |
| `x y z` | A drag target for a free body. The solver uses bounded forces. |

The two grip pad displacements in the state share the positive closing direction even when the graphical finger links use different signs. Arm goals are absolute and validated as one group before stepping. The default host checks the entire session against the bound pack. An algorithm can read body poses only if the user enables body input and a valid tracking sample exists.

See [wire.hpp](../core/include/picorobot/wire.hpp), [connection.hpp](../core/include/picorobot/connection.hpp), [server.py](../host/pico_robot/server.py) and the [live client](../tests/client.cpp). The protocol is for simulation only.
