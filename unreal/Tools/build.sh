#!/bin/bash
# Set UE_ROOT, ANDROID_HOME, NDKROOT, JAVA_HOME and run from any directory.
set -euo pipefail
root="$(cd "$(dirname "$0")/../.." && pwd)"
project="$root/unreal/PicoRobot.uproject"
engine="${UE_ROOT:-${HOME%/*}/Shared/Epic Games/UE_5.8}/Engine"
actions="${PICO_BUILD_JOBS:-3}"
mac_editor="$engine/Binaries/Mac/UnrealEditor.app/Contents/MacOS/UnrealEditor"
prepare() {
    python3 "$root/tools/native/models.py"
    python3 "$root/unreal/Tools/stage.py" "$@"
}
build_editor() {
    "$engine/Build/BatchFiles/Mac/Build.sh" PicoRobotEditor Mac Development \
        -Project="$project" -architecture=arm64 -MaxParallelActions="$actions" -NoHotReloadFromIDE
}
assets() {
    "$mac_editor" "$project" -run=pythonscript -script="$root/unreal/Tools/generate_assets.py" \
        -unattended -nosplash -nullrhi -nop4 -nosound -stdout -FullStdOutLogOutput
}
android() {
    : "${ANDROID_HOME:?Set Android SDK root}" "${NDKROOT:?Set NDK root}" "${JAVA_HOME:?Set JDK 21 root}"
    "$engine/Build/BatchFiles/RunUAT.sh" -WaitForUATMutex BuildCookRun -project="$project" \
      -nop4 -utf8output -unattended -nocompileeditor -platform=Android -cookflavor=ASTC \
      -clientconfig="${PICO_CONFIG:-Development}" -build -cook -stage -pak -package \
      -archive -archivedirectory="$root/dist/unreal" -map=/Engine/Maps/Entry \
      -AdditionalCookerOptions="-unattended -NoSound" -UbtArgs="-MaxParallelActions=$actions -NoUBA -NoUBALocal"
}
mac_preview() {
    # Local, ad hoc Apple silicon build only. The Android immersive target
    # keeps its own game settings and distribution signature.
    python3 "$root/unreal/Tools/mac_icon.py"
    "$engine/Build/BatchFiles/RunUAT.sh" -WaitForUATMutex BuildCookRun -project="$project" \
      -nop4 -utf8output -unattended -nocompileeditor -platform=Mac -clientconfig=Shipping \
      -build -cook -stage -pak -package -archive -archivedirectory="$root/dist/desktop" \
      -map=/Engine/Maps/Entry -AdditionalCookerOptions="-unattended -NoSound" \
      -UbtArgs="-MaxParallelActions=$actions -NoUBA -NoUBALocal -architecture=arm64"
}
release() {
    PICO_CONFIG=Shipping android
    local dir="$root/unreal/Intermediate/Android/arm64/gradle"
    local apk="$dir/app/build/outputs/apk/release/app-release-unsigned.apk"
    (cd "$dir" && ./gradlew --no-daemon --max-workers="$actions" \
       -I "$root/unreal/Tools/unsigned.init.gradle" :app:assembleRelease)
    cp "$apk" "$root/dist/pico-robot-unsigned.apk"
    echo "Release APK ready for alignment and signing in dist/pico-robot-unsigned.apk"
}
case "${1:-all}" in
    editor) build_editor ;;
    assets) prepare; assets ;;
    mac-preview) prepare; mac_preview ;;
    android) prepare --android; android ;;
    release) prepare --android; release ;;
    all) prepare --android; build_editor; assets; android ;;
    *) echo "Usage: $0 [editor|assets|mac-preview|android|release|all]" >&2; exit 1 ;;
esac
