# Contributing

Pick one observable change. Describe what a person can do with it and the setup you tested. Report desktop, Android emulator and headset results separately. Label reference renders and screenshots of the actual app.

* Start with [build instructions](docs/build.md), [extension points](docs/extensions.md) and [tests](docs/testing.md).
* Keep the C++ core independent of Unreal and each robot manufacturer. Use SI units and explicit coordinate conversions. A control policy outputs goals for the selected pack and never writes a device.
* Follow [PR3](docs/protocol.md) when changing either endpoint. Add tests for malformed inputs and mixed versions, and retain explicit pause and reconnect.
* For packs, include reproducible build steps, source links at fixed revisions, redistribution terms and the generated output. Check contact shapes and labels along with appearance. Keep new scenes independent of Cloud Home.
* Run `tools/verify.sh` in a virtual environment with `.[newton,test,author]` installed. For graphics or input changes, include close and wide views, a mobile-path check and any headset observations. State when hardware was unavailable.
* Do not commit local SDKs, engine binaries, downloaded model repositories, build directories, device identifiers, recordings, tokens, signing material or private links.

By contributing original work you agree to license it under [Apache-2.0](LICENSE). Keep upstream notices with third-party assets. A source licence must cover modification and redistribution of what you submit.
