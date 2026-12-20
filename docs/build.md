# Build and install

## Headset

Use a JDK 17 installation, Android SDK Platform 35, Build Tools 35.0.0, Android NDK 27.2.12479018 and CMake 3.22.1. The Gradle wrapper uses 8.10.2. Verify Android SDK licences in your SDK manager. Set JAVA_HOME and ANDROID_HOME for this shell.

```sh
sdkmanager "platform-tools" "platforms;android-35" "build-tools;35.0.0" "ndk;27.2.12479018" "cmake;3.22.1"
./gradlew :app:assembleDebug
adb -d install -r -t app/build/outputs/apk/debug/app-debug.apk
adb -d shell am start -n org.auromix.picorobot/.RobotActivity
```

The APK targets Android arm64 with an OpenXR runtime supporting OpenGL ES 3. The headset may request guardian confirmation. Complete the device's normal safety prompts. If it sleeps, put it on before testing. USB debugging is only needed for installation, development and the optional USB connection.

The wrapper checks the distribution hash. The Android project downloads a pinned Khronos OpenXR loader AAR from Maven Central, verifies its SHA-256 and uses the headers and binary from the same archive. For a pre-downloaded, matching AAR use `-PopenxrAar=/absolute/path/loader.aar`. Gradle's other dependencies also need to be cached for an offline build.

Debug and production keys are distinct. Android rejects upgrades signed by a different key. Preserve recordings before changing signing keys. Never commit keystores or passwords.

## Host

The Android application has no Python dependency. For host development use a separate Python 3.12 environment.

```sh
python3.12 -m venv .venv
. .venv/bin/activate
python -m pip install -e '.[newton,test]'
python tools/catalog.py --check
python -m pytest
```

The normal host command is `pico-robot serve --usb --warmup all`. When ADB is already managed elsewhere, set up `adb -d reverse tcp:49371 tcp:49371` yourself and omit `--usb`. A local service binds only 127.0.0.1. ADB access grants broad debugging privileges. Use only a trusted host and revoke authorisation when done.

## C++ without Android

```sh
cmake -S . -B build
cmake --build build
ctest --test-dir build --output-on-failure
```

The native client and protocol tests support macOS and Linux with a C++17 compiler. The command-line integration test uses POSIX sockets.
