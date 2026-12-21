#!/usr/bin/env bash
# The native client and Python service must be checked out at the same revision.
set -euo pipefail
cd "$(dirname "$0")/.."
work="${PR_TEST_DIR:-build/tests}"
python tools/catalog.py --check
python tools/author/cloud_home.py --check
python tools/scenes.py --check
python tools/native/setup.py desktop
python tools/native/models.py
cmake -S . -B "$work" -DPR_NATIVE=ON -DCMAKE_BUILD_TYPE=Release
cmake --build "$work" --parallel "${PR_BUILD_JOBS:-2}"
ctest --test-dir "$work" --output-on-failure
python unreal/Tools/compare_views.py --geometry "$work/test_partitions"
python -m pytest -q

log="$work/companion.log"
python -u -m pico_robot.cli serve --warmup all --policy pico_robot.policies.scan:create > "$log" 2>&1 &
host=$!
finish() {
    kill "$host" 2>/dev/null || true
    wait "$host" 2>/dev/null || true
    tail -15 "$log"
}
trap finish EXIT
for ((seconds=0; seconds<600; seconds++)); do
    if ! kill -0 "$host" 2>/dev/null; then
        echo "The local companion exited before accepting clients." >&2
        exit 1
    fi
    if grep -q '127.0.0.1:49371' "$log"; then
        "$work/live_client" --policy
        exit $?
    fi
    sleep 1
done
echo "Timed out waiting for companion warm-up." >&2
exit 1
