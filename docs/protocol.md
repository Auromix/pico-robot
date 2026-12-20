# PR1 USB protocol

The headset initiates a TCP connection to 127.0.0.1 port 49371. ADB reverse carries it to a loopback-only service. No discovery, inbound headset listener or LAN broadcast. This transport assumes a trusted device and development computer. There is no application authentication or encryption. Do not expose the service to the network.

Each record is an ASCII line of at most 1,024 bytes including LF, with single spaces between fields. No quoted strings. Angles in radians, distances in metres, time in seconds unless specified and quaternions in xyzw order. The bench is right handed. X points right, Y away from the operator, Z up. The local OpenXR vector (x,y,z) maps to (x,−z,y) before applying the bench anchor. The scene is reset on every new epoch.

```text
PR1 B epoch robot_id fingerprint
PR1 A epoch robot_id fingerprint plugin_available newton_backend
PR1 C epoch seq mode active_arm play enabled [x y z close]...
PR1 S epoch seq step grounded cube_x cube_y cube_z qx qy qz qw vx vy vz [joints... left_N right_N]...
PR1 E reason
```

The application generates an epoch, the host checks the robot id and pack fingerprint and resets an isolated world. The first command has sequence 1 and cannot start with a held clutch. Exactly one four-value target per arm is required. Opening is encoded as a closure fraction from 0 to 1. Modes 0, 1, 2 and 3 select demo, manual, assisted and operator-configured policy. The last requires an advertised policy. Switching policy or robot through the viewer opens a fresh epoch. Changing active arm requires releasing the clutch.

For each command the host integrates the interval commanded by the preceding accepted request. Reply sequence acknowledges the new request. The response includes the state at the integration boundary. Each arm returns the joint coordinates defined by its pack followed by two finger positions and two fingertip normal forces in newtons. A host trace ties each physics step to the command that actually drove it. A client may have only one request outstanding.

The host checks command ordering and range, caps catch-up at 24 ms and never integrates across an expired lease. Simulation slows down under load. Interactive control stops after a 200 ms deadline. The automatic demo tolerates a short pause without advancing across the gap and disconnects after one second. Errors, closed sockets and malformed snapshots freeze the last accepted state. Reconnection discards old commands. Replay closes the connection entirely.

This is a simulation protocol. The deadlines are usability safeguards, not real-time or physical safety guarantees.
