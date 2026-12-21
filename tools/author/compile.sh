#!/usr/bin/env bash
# Rebuild Cloud Home as a relightable Blender project and a mobile runtime pack.
set -euo pipefail
cd "$(dirname "$0")/../.."
author=tools/author
scratch=dist/cloud_home
mkdir -p "$scratch" build
blender() {
    "${BLENDER:-blender}" -b --factory-startup -t "${PR_BUILD_JOBS:-5}" --python-exit-code 1 -P "$@"
}
filter="${OIDN_FILTER:-build/denoise}"
if [[ ! -x "$filter" ]]; then
    : "${OIDN_ROOT:?Set OIDN_ROOT to the unpacked Open Image Denoise SDK}"
    "${CXX:-c++}" -O3 -std=c++20 -I"$OIDN_ROOT/include" "$author/denoise.cpp" \
        -L"$OIDN_ROOT/lib" -lOpenImageDenoise -Wl,-rpath,"$OIDN_ROOT/lib" -o "$filter"
fi
python "$author/cloud_home.py"
python tools/scenes.py
blender "$author/studio.py" -- --width 1920 --blend
python "$author/unwrap.py" --density 36 --padding 4
blender "$author/probe.py"
blender "$author/bake.py" -- --samples "${PICO_BAKE_SAMPLES:-1152}"
"$filter" "$scratch/irradiance.npy" "$scratch/filtered.npy" 4096
blender "$author/store_light.py" -- cloud_home --filtered
python "$author/export.py"
python "$author/furniture.py" --index
python "$author/supports.py"
python "$author/field.py" --spacing .23 --rays 384
blender "$author/review.py"
blender "$author/editable.py"
echo "Cloud Home ready."
