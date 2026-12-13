#!/usr/bin/env python3
"""The guest's PersistentDataBlockService reports FRP as inactive: the services.jar patcher.

patches/guest_pdb_frp_inactive.py replaces isFrpActive()'s body with "return false" and
makes setOldSettingForBackworkCompatibility() write 0 to Settings.Global "secure_frp_mode".

Here, on small decoded trees:
- the MIUI shape (isFrpActive() .locals 2, the p1 ? 1 : 0 ternary) comes out exactly as
  before the R8 shape was added;
- the Galaxy S23 LineageOS 24 20261210 shape (R8: isFrpActive() .locals 1, p1 passed
  straight to putInt), taken from that image's decoded services.jar, gets p1 = 0 right
  before the put;
- an already patched tree, a mirror of another shape and a p1 past the 4-bit registers
  are refused and left untouched.
"""
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest

ROOT = Path(__file__).resolve().parents[1]
PATCHER = ROOT / "switcher/patches/guest_pdb_frp_inactive.py"
REL = Path("smali_classes2/com/android/server/pdb/PersistentDataBlockService.smali")

# MIUI shape, modelled on the contract the patcher was written for.
MIUI = """\
.class public Lcom/android/server/pdb/PersistentDataBlockService;
.super Lcom/android/server/SystemService;

.method private isFrpActive()Z
    .locals 2

    .line 401
    iget-object v0, p0, Lcom/android/server/pdb/PersistentDataBlockService;->mLock:Ljava/lang/Object;

    monitor-enter v0

    :try_start_0
    iget-boolean v1, p0, Lcom/android/server/pdb/PersistentDataBlockService;->mFrpActive:Z

    monitor-exit v0

    return v1

    :catchall_0
    move-exception v1

    monitor-exit v0
    :try_end_0
    .catchall {:try_start_0 .. :try_end_0} :catchall_0

    throw v1
.end method

.method private setOldSettingForBackworkCompatibility(Z)V
    .locals 5

    .line 283
    invoke-static {}, Landroid/os/Binder;->clearCallingIdentity()J

    move-result-wide v0

    .line 285
    :try_start_0
    iget-object v2, p0, Lcom/android/server/pdb/PersistentDataBlockService;->mContext:Landroid/content/Context;

    invoke-virtual {v2}, Landroid/content/Context;->getContentResolver()Landroid/content/ContentResolver;

    move-result-object v2

    const-string/jumbo v3, "secure_frp_mode"

    if-eqz p1, :cond_0

    const/4 v4, 0x1

    goto :goto_0

    :cond_0
    const/4 v4, 0x0

    :goto_0
    invoke-static {v2, v3, v4}, Landroid/provider/Settings$Global;->putInt(Landroid/content/ContentResolver;Ljava/lang/String;I)Z
    :try_end_0
    .catchall {:try_start_0 .. :try_end_0} :catchall_0

    invoke-static {v0, v1}, Landroid/os/Binder;->restoreCallingIdentity(J)V

    return-void

    :catchall_0
    move-exception v2

    invoke-static {v0, v1}, Landroid/os/Binder;->restoreCallingIdentity(J)V

    throw v2
.end method
"""

# What the patcher made of MIUI before the R8 shape was added, byte for byte.
MIUI_PATCHED = """\
.class public Lcom/android/server/pdb/PersistentDataBlockService;
.super Lcom/android/server/SystemService;

.method private isFrpActive()Z
    .locals 2

    # OneOS (patches/guest_pdb_frp_inactive.py): the guest never uses One UI's FRP partition, so its
    # FRP state is meaningless. Report inactive; callers unchanged.
    const/4 v0, 0x0

    return v0
.end method

.method private setOldSettingForBackworkCompatibility(Z)V
    .locals 5

    .line 283
    invoke-static {}, Landroid/os/Binder;->clearCallingIdentity()J

    move-result-wide v0

    .line 285
    :try_start_0
    iget-object v2, p0, Lcom/android/server/pdb/PersistentDataBlockService;->mContext:Landroid/content/Context;

    invoke-virtual {v2}, Landroid/content/Context;->getContentResolver()Landroid/content/ContentResolver;

    move-result-object v2

    const-string/jumbo v3, "secure_frp_mode"

    # OneOS (patches/guest_pdb_frp_inactive.py): keep Settings.Global "secure_frp_mode" at 0 so MIUI

    # Settings never takes the FRP-active path when setting a screen lock.

    const/4 v4, 0x0

    :goto_0
    invoke-static {v2, v3, v4}, Landroid/provider/Settings$Global;->putInt(Landroid/content/ContentResolver;Ljava/lang/String;I)Z
    :try_end_0
    .catchall {:try_start_0 .. :try_end_0} :catchall_0

    invoke-static {v0, v1}, Landroid/os/Binder;->restoreCallingIdentity(J)V

    return-void

    :catchall_0
    move-exception v2

    invoke-static {v0, v1}, Landroid/os/Binder;->restoreCallingIdentity(J)V

    throw v2
.end method
"""

# Galaxy S23 LineageOS 24 20261210 (R8), the two methods as the image's decoded
# services.jar has them.
R8 = """\
.class public final Lcom/android/server/pdb/PersistentDataBlockService;
.super Lcom/android/server/SystemService;

.method public isFrpActive()Z
    .locals 1

    .line 646
    iget-object v0, p0, Lcom/android/server/pdb/PersistentDataBlockService;->mLock:Ljava/lang/Object;

    monitor-enter v0

    .line 650
    :try_start_0
    iget-boolean p0, p0, Lcom/android/server/pdb/PersistentDataBlockService;->mFrpActive:Z

    monitor-exit v0

    return p0

    :catchall_0
    move-exception p0

    .line 651
    monitor-exit v0
    :try_end_0
    .catchall {:try_start_0 .. :try_end_0} :catchall_0

    throw p0
.end method

.method public final setOldSettingForBackworkCompatibility(Z)V
    .locals 3

    .line 283
    invoke-static {}, Landroid/os/Binder;->clearCallingIdentity()J

    move-result-wide v0

    .line 285
    :try_start_0
    iget-object p0, p0, Lcom/android/server/pdb/PersistentDataBlockService;->mContext:Landroid/content/Context;

    invoke-virtual {p0}, Landroid/content/Context;->getContentResolver()Landroid/content/ContentResolver;

    move-result-object p0

    const-string/jumbo v2, "secure_frp_mode"

    invoke-static {p0, v2, p1}, Landroid/provider/Settings$Global;->putInt(Landroid/content/ContentResolver;Ljava/lang/String;I)Z
    :try_end_0
    .catchall {:try_start_0 .. :try_end_0} :catchall_0

    .line 288
    invoke-static {v0, v1}, Landroid/os/Binder;->restoreCallingIdentity(J)V

    return-void

    :catchall_0
    move-exception p0

    invoke-static {v0, v1}, Landroid/os/Binder;->restoreCallingIdentity(J)V

    .line 289
    throw p0
.end method
"""


class GuestPdbFrpInactiveTest(unittest.TestCase):
    def run_on(self, text):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        path = Path(tmp.name) / REL
        path.parent.mkdir(parents=True)
        path.write_text(text)
        result = subprocess.run([sys.executable, "-I", str(PATCHER), tmp.name],
                                capture_output=True, text=True)
        return result, path.read_text()

    def assertRefused(self, text, message):
        result, after = self.run_on(text)
        self.assertNotEqual(0, result.returncode)
        self.assertIn(message, result.stderr)
        self.assertEqual(text, after)

    def test_miui_shape_is_patched_as_before(self):
        result, after = self.run_on(MIUI)
        self.assertEqual(0, result.returncode, result.stderr)
        self.assertEqual("smali_classes2\n", result.stdout)
        self.assertEqual(MIUI_PATCHED, after)

    def test_r8_shape_puts_zero(self):
        result, after = self.run_on(R8)
        self.assertEqual(0, result.returncode, result.stderr)
        self.assertEqual("smali_classes2\n", result.stdout)
        active = after[after.index(".method public isFrpActive()Z"):]
        active = active[:active.index(".end method")]
        self.assertIn("    .locals 2\n", active)
        self.assertIn("    const/4 v0, 0x0\n\n    return v0\n", active)
        self.assertNotIn("mFrpActive", active)
        self.assertNotIn("monitor-enter", active)
        self.assertIn(
            '    const-string/jumbo v2, "secure_frp_mode"\n\n'
            '    # OneOS (patches/guest_pdb_frp_inactive.py): keep Settings.Global "secure_frp_mode" at 0 so MIUI\n'
            '    # Settings never takes the FRP-active path when setting a screen lock.\n'
            '    const/4 p1, 0x0\n\n'
            '    invoke-static {p0, v2, p1}, Landroid/provider/Settings$Global;->putInt('
            'Landroid/content/ContentResolver;Ljava/lang/String;I)Z\n', after)
        self.assertEqual(1, after.count("const/4 p1, 0x0"))

    def test_already_patched_is_refused(self):
        _, once = self.run_on(R8)
        self.assertRefused(once, "already patched")

    def test_missing_mirror_is_refused(self):
        self.assertRefused(R8.replace("p1}, Landroid/provider/Settings$Global;->putInt",
                                      "v0}, Landroid/provider/Settings$Global;->putInt"),
                           "neither the p1 ? 1 : 0 mirror nor one putInt of p1 (found 0)")

    def test_put_of_another_setting_is_refused(self):
        self.assertRefused(R8.replace('"secure_frp_mode"', '"other_setting"'),
                           'does not put p1 into "secure_frp_mode"')

    def test_p1_past_four_bits_is_refused(self):
        self.assertRefused(R8.replace("(Z)V\n    .locals 3\n", "(Z)V\n    .locals 15\n"),
                           "p1 is not a 4-bit register")

    def test_isfrpactive_without_the_field_read_is_refused(self):
        self.assertRefused(R8.replace("->mFrpActive:Z", "->mOther:Z"),
                           "isFrpActive() does not read mFrpActive")


if __name__ == "__main__":
    unittest.main()
