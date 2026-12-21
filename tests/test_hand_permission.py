"""Run the exact Unreal Java inserts with a simulated Android permission service."""

import shutil
import subprocess
import xml.etree.ElementTree as ET
from pathlib import Path

import pytest

SOURCE = Path(__file__).resolve().parents[1] / "unreal/Source/PicoRobot/PicoRobot_APL.xml"


def test_hand_permission_lifecycle(tmp_path):
    if not shutil.which("javac") or not shutil.which("java"):
        pytest.skip("Requires a JDK")
    if subprocess.run(["javac", "-version"], check=False, capture_output=True).returncode:
        pytest.skip("No local Java compiler")
    source = ET.parse(SOURCE)

    def insert(name):
        code = source.findtext("gameActivity" + name + "Additions/insert")
        assert code
        return code

    (tmp_path / "PermissionInfo.java").write_text("""
package android.content.pm;
public class PermissionInfo {
    public static final int PROTECTION_DANGEROUS = 1;
    public int protection = PROTECTION_DANGEROUS;
    public int getProtection() { return protection; }
}
""")
    (tmp_path / "PackageManager.java").write_text("""
package android.content.pm;
public class PackageManager {
    public static class NameNotFoundException extends Exception {}
    public static final int PERMISSION_GRANTED = 0;
    public PermissionInfo info = new PermissionInfo();
    public PermissionInfo getPermissionInfo(String name, int flags) throws NameNotFoundException {
        if (info == null) throw new NameNotFoundException();
        return info;
    }
}
""")
    (tmp_path / "HandPermission.java").write_text(
        """
import android.content.pm.PackageManager;
public class HandPermission {
    final PackageManager service = new PackageManager();
    int permission = -1, prompts;
    boolean blocked;
    PackageManager getPackageManager() { return service; }
    int checkSelfPermission(String key) { return permission; }
    void requestPermissions(String[] keys, int code) {
        assert keys.length == 1 && keys[0].equals("com.picovr.permission.HAND_TRACKING");
        assert code == ROBOT_HAND_REQUEST;
        ++prompts;
        if (blocked) throw new SecurityException();
    }
"""
        + insert("Class")
        + "void resume() {"
        + insert("OnResume")
        + "} void result(int requestCode, String[] permissions, int[] grantResults) {"
        + insert("OnRequestPermissionsResult")
        + """
    }
    void expect(int state, int count) {
        assert AndroidThunkJava_PicoHandAccess() == state : "Expected state " + state;
        assert prompts == count : "Expected requests " + count;
    }
    public static void main(String[] args) {
        String[] hand = {ROBOT_HAND};
        int[] yes = {0};
        HandPermission app = new HandPermission();
        app.expect(2, 0);
        app.resume(); app.resume(); app.expect(2, 1);
        app.result(17, hand, yes); app.expect(2, 1);
        app.result(ROBOT_HAND_REQUEST, hand, new int[]{-1});
        app.resume(); app.expect(3, 1);
        app.permission = 0; app.resume(); app.expect(1, 1);
        app.permission = -1; app.resume(); app.expect(3, 1);

        app = new HandPermission();
        app.resume();
        app.result(ROBOT_HAND_REQUEST, hand, yes); app.expect(1, 1);
        app.result(ROBOT_HAND_REQUEST, new String[]{"unrelated"}, yes); app.expect(3, 1);
        app.result(ROBOT_HAND_REQUEST, new String[0], new int[0]); app.expect(3, 1);

        app = new HandPermission();
        app.service.info.protection = 2; app.resume(); app.expect(3, 0);
        app.service.info = null; app.resume(); app.expect(0, 0);
        app = new HandPermission();
        app.permission = 0; app.resume(); app.expect(1, 0);
        app = new HandPermission();
        app.blocked = true; app.resume(); app.resume(); app.expect(3, 1);
    }
}
"""
    )
    files = sorted(p.name for p in tmp_path.glob("*.java"))
    subprocess.run(["javac", "-d", ".", *files], cwd=tmp_path, check=True)
    subprocess.run(["java", "-ea", "-cp", ".", "HandPermission"], cwd=tmp_path, check=True)
