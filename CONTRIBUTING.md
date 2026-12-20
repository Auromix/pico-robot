# Contributing

Build and run the smallest relevant [test suite](docs/testing.md) before proposing a change. Include the robot pack, solver, controller, platform and observed behaviour. Distinguish a rendered frame, a simulated input test, a host loopback run, a headset USB run and a wearer trial. A maintainer can run **Verify Ubuntu companion** manually from Actions.

For a new mechanism or algorithm, include a repeatable success case and a negative control. Keep the original pack and the generated catalogues in sync. Use SI units at module boundaries. Test both standalone and connected operation when changing shared behaviour.

Submit only assets that can be freely redistributed. Include authorship, source and licence. Keep private SDKs, credentials, robot customer files, signing keys, device serials, camera data and tracking recordings out of issues and commits. Report security issues privately to maintainers.
