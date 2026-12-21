# Extending PICO Robot

A scene controls where things live. A robot pack controls the arm topology and link geometry. An input adapter produces poses or gestures. A policy produces absolute goals. A physics backend advances state. The Unreal view draws that state. A host policy can change independently of the APK, robot geometry and solver.

| Change | Start here | How it takes effect |
| --- | --- | --- |
| Host control algorithm | [scan.py](../host/pico_robot/policies/scan.py) | Restart the companion with `--policy` |
| Host simulation | [model.py](../host/pico_robot/model.py), [newton_backend.py](../host/pico_robot/newton_backend.py) | Restart with `--backend` |
| Local algorithm or solver | [policy.hpp](../core/include/picorobot/policy.hpp), [model.hpp](../core/include/picorobot/model.hpp) | Rebuild the app |
| Robot model | [packs](../packs), [model import](../tools/robots) | Rebuild both endpoints |
| Scene or household object | [scenes](../scenes), [assets](../assets), [authoring](authoring.md) | Rebuild both endpoints |
| Input device | [RobotPawn.cpp](../unreal/Source/PicoRobot/RobotPawn.cpp), [hand.hpp](../core/include/picorobot/hand.hpp), [interactor.hpp](../core/include/picorobot/interactor.hpp) | Rebuild the app |
| Movable object layout | **Scene → Edit** on the headset | Save locally, then reset |

The [coordinate convention and protocol](protocol.md) are shared. All numeric examples use metres, seconds, radians and XYZW unit quaternions. Treat plugin code as trusted local code. A headset cannot request an import or supply a module path.

## Write a control algorithm

Use the matching release of the companion. Start with the bundled example.

```sh
pico-robot serve --usb --warmup all --policy pico_robot.policies.scan:create
```

Choose the host in **Physics**, select **Host policy** and press **Run**. The sample rotates a tool while tracing an arc. For direct joint control, pause, switch back to manual, select joint control and then try the policy again.

To add your own policy, save this file as `hold.py` next to your launch terminal. Run `PYTHONPATH=. pico-robot serve --usb --warmup all --policy hold:create`.

```python
from pico_robot.model import JointTarget, Target

def create(pack, scene):
    class Hold:
        def sample(self, state, request):
            goals = list(request.requested)
            i = request.arm
            wanted = goals[i]
            if isinstance(wanted, JointTarget):
                goals[i] = JointTarget(tuple(wanted.positions), close=wanted.close)
            else:
                goals[i] = Target(wanted.x, wanted.y, wanted.z,
                                  close=wanted.close, rotation=wanted.rotation)
            return tuple(goals)
    return Hold()
```

- Return exactly one goal per controlled arm. Preserve other arms unless you intend to command them. Joint commands omit the two simulated pad displacements. `close` ranges from 0 to 1.
- `state.step` counts completed 2 ms steps. `state.joints` includes the finger strokes. `state.normals` contains two pad forces per arm. Use `state.body(id)` for a scene object.
- `request.body.waist`, `left_leg` and `right_leg` each hold a tracked pose or `None`. Never infer a stationary limb from a missing sample.
- A policy is created at session bind and called once per nonempty batch. The number of physics steps per call can change. Use simulation time for trajectories. Keep slow inference off the socket thread and reject stale results. The host validates targets and can end the session on a bad command.

A standalone native policy implements `pr::Policy::sample` and is installed with `cell.algorithm(pr::Mode::Direct, &policy)`. The owner keeps the instance alive while selected. The [lift example](../core/include/picorobot/policy.hpp) selects by size, proximity and reachable poses. It never attaches an object to a gripper.

### Body trim

[BodyTrim](../core/include/picorobot/posture.hpp) is a local, stateful example. The OpenXR adapter checks position and orientation validity and tracking flags [for each joint independently](https://github.com/KhronosGroup/OpenXR-Docs/blob/main/specification/sources/chapters/extensions/bd/bd_body_tracking.adoc). It drops poses after 200 ms without an update. Enabling the input makes the newest estimates available to an installed policy. A user selects the trim algorithm separately.

The ankle midpoint is the origin. The horizontal left-to-right ankle line defines the lateral direction. Its perpendicular defines forward. Each time the user starts, cache the waist offset in this frame and the measured end effector pose. Planar displacement is zero within 18 mm of the reference. Beyond the deadband apply a gain of 0.25. Limit requested displacement to 30 mm and filter its rate to 80 mm per simulated second. Solve inverse kinematics using the preceding joints as the seed. The app sends the checked joint goal for the active arm to either solver. These limits apply to the target. Contact and inertia can affect actual motion.

Missing poses, implausible geometry, a discontinuous stance, or an unreachable tool pose stop the policy and return control to the user. [The solver tests](../tests/trim.hpp) use synthetic body samples and check measured tool positions after settling. Tracker quality requires a separate headset check.

## Add a robot

Each version 3 pack describes one or two fixed-base serial chains, each with 1–7 hinge or slide axes. Its node graph can also carry passive geometry. The two jaw strokes are mapped to the display linkage. Other end effectors, flexible links, locomotion or balance will require explicit new state definitions and fixtures.

1. Confirm rights to distribute the source and derived geometry. Pin upstream revisions, paths, digests and notices. See [sources.lock.json](../tools/robots/sources.lock.json).
2. Add a profile in [profiles.py](../tools/robots/profiles.py). Use the importer for the specific URDF or MJCF conventions, verify meshes in metres and set the mounting transform at the station. Select the controlled chains, TCP frame, order, limits, neutral seeds, inertial properties and actuator limits. Preserve all link names and their parent ordering in the import step.
3. Produce `packs/<id>.json` and `assets/robots/<id>.prmesh`. The validator checks the mesh digest, chain dimensions, motion slots and finite transforms. A model with the same letter case or punctuation-normalized C++ symbol as another pack must have a distinct ID.
4. Rebuild the catalogues, native extension and physics descriptions. Check forward/inverse consistency, the grip pad frames, home reach, collisions and an actual lift on both backends before enabling a new pack.

```sh
python -m pip install -e '.[newton,test,importer]'
python -m tools.robots.fetch build/descriptions
python -m tools.robots.fetch build/descriptions --check
python -m tools.robots.build build/descriptions
python tools/catalog.py
python tools/scenes.py
python -m pip install -e .
python tools/native/models.py
tools/verify.sh
```

To build the headset package follow [Build](build.md). Any change to the pack fingerprint must reach both endpoints. Keep the original robot-specific licence with the derived geometry.

## Add a scene or shared asset

The [independent workshop fixture](../tests/test_extensions.py) defines a separate library, free case, hinged cover and station. It exercises two compilers, both layout checks and local model generation without importing the home generator. For a rendered pack also supply the meshes and maps described in [Authoring](authoring.md).

1. Create `assets/<library>.json` with an ID, version, licence and named assets. Each asset has labels, mass, friction, dimensions and optional compound colliders. A collision `size` is the full width, depth and height. Compound parts use local centres. Set `compound` to replace the envelope collider with the parts, or leave it unset to add parts to the main shape.
2. Create `scenes/<id>/scene.json` and `collision.json`. A scene has 1–24 named views, 1–48 instances and 1–768 static collision shapes. Use a local Z-up station origin. Each view defines an eye pose, rectangular worktop and optionally a floor zone. Keep area and object IDs stable.
3. Reference each `library/asset` by ID. Use `xy` in station coordinates for `free`, and a 3D `position` for `fixed`, `hinge`, `slide` or `ball`. Instance yaw and view yaw are authored in degrees. Collider angles and joint limits use radians or metres. For sprung motion set stiffness and damping. The ball joint accepts an axis for its scalar UI control.
4. Compile with `python tools/scenes.py`. Re-export the visual bindings in the same instance order, regenerate motion models, reinstall the companion and rebuild the app. Adding an unrelated scene leaves the fingerprints of existing scenes unchanged.

The [Unreal texture importer](authoring.md#use-another-scenes-textures) accepts a scene with just lighting maps. It uses the installed scene list, so projects that replace the apartment can drop its colour and relief maps. Supply each new scene's own packed geometry and lighting.

Layouts only move free bodies. A book stays on a worktop, a stool on an eligible floor patch. Editing checks bounding extents, nearby objects and fixed obstacles. Running dynamics use the detailed solver colliders. A conservative edit rejection can occur near a curved or hollow shape.

### Optional visual details

For removable trim on a free object, add an entry under the library's top-level `decorations` dictionary. The key is the local asset name. See [the ceramic vase](../assets/household.json). Give it `remove` and `attach` labels, English equivalents with the `_en` suffix and a `surfaces` array of one to eight distinct texture IDs. Reserve those surface batches on this particular model for trim. Scene loading requires every declared surface and at least one permanent surface. Run `python tools/scenes.py` and regenerate the font for new characters.

The layout editor changes visibility for the selected instance. Saving an empty vase uses layout format `PRL2`, with a trailing detached flag per movable item. An original `PRL1` layout loads with decorations attached. Restoring all accessories writes the original format again. These flags stay local. The companion still receives the same pose-only reset packet because decorative details have no mass or contact model. Use a separate body for objects that need their own physics.

## Replace an input or physics backend

An input adapter fills a `pr::Observation` using the session origin, tracking validity, poses and activation state. The interactor handles menu hits, active-side capture, loss and release. Drop a missing sample immediately. Keep the original source distinguishable from controller emulation. A body extension must be optional and gated by runtime support, calibration and the user's selection.

A bare-hand adapter builds a fresh [`pr::HandJoints`](../core/include/picorobot/hand.hpp) per side per frame. Use the 26 OpenXR EXT joint indices, converted to the app's right-handed tracking frame in metres. Call `set` for each available joint and supply the palm quaternion. Use a zero quaternion if the orientation is unavailable. `sampleHand` requires the palm, wrist, thumb tip, index tip and both the index and little finger proximal joints. Pass 0 for the left hand and 1 for the right. The thumb and index tips must come within 23 mm to latch and separate by at least 36 mm to release. Keep that latch separately for each side. Clear it on a missing sample or lost focus. Empty or implausible joints leave the controller channel available. [The interaction tests](../tests/interaction.cpp) take synthetic joint positions through panel selection, manipulation and tracking loss.

Use `--backend package.module:create` with a factory taking `(pack, scene)`. Return a [Backend](../host/pico_robot/model.py) supporting `reset(layout)`, `step(goals, action)` and `read()`. The service caches one backend per robot and scene. Always reset internal velocities, contact state and time on rebind. Each call to `step` advances exactly 0.002 seconds. Preserve all object poses, joint order, reported pad forces and step counters. On the headset supply a `pr::Physics` instance to `Workcell::begin`. Rendering and controls depend only on the returned state.

## Real robots

No physical actuator commands exist in this release. Keep a future hardware gateway separate from the simulation server. It can reuse model IDs, frames and goal types after validating calibration and joint mapping on that hardware. It needs a hardware enable, independent limits, stop and fault handling. A simulation reset, saved layout or example policy must never translate to a physical move.
