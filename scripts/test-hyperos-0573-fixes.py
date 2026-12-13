#!/usr/bin/env python3
"""guest_prepare.sh: the four HyperOS fixes of upstream 0.5.73.

- Display config: a kernel without overlayfs (Galaxy S22s on One UI 8) left HyperOS
  with no nits mapping (R3139, S22 Ultra: very low brightness, slider dead). The
  image's displayconfig folder is copied next to ours and the copy bound over it;
  the tmpfs grows to 8m for the copy, and a second prepare finds the bind.
- Torch tile: HyperOS takes Android's torch only where device_features/<device>.xml
  says support_android_flashlight (S22 Ultra tester, test3: a tap did nothing).
  The fork's face-unlock overlay hides that file with its own of the same name,
  so its file carries the key too (ONEOS_GUEST_MI_TORCH=0 leaves it out).
- epoll_pwait2 shim: HyperOS 4 Global's libutils.so waits with a Linux 5.11 call;
  on the S22s' 5.10 kernel the loopers never woke (R3104). A 72-byte shim to
  epoll_wait, hash-pinned before and after, on kernels older than 5.11 only.
- NFC: com.android.nfc died ~3,000 times a session for want of
  INTERACT_ACROSS_USERS in its privapp list (R3131 R3100 R3102 R3104).

The shim's byte patch is run for real on a stand-in file: the offsets, count and
the 72 bytes the printf writes must be upstream's (the hash check after the patch
is what guards the phone; this guards the text from a stray edit).
"""
import hashlib
import os
import re
import subprocess
import tempfile
import unittest
import xml.etree.ElementTree as ET
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
PREP = (ROOT / 'switcher/assets/guest_prepare.sh').read_text()

# sha256 of the 72 bytes upstream 0.5.73 (e901425) writes at 138320.
SHIM_SHA256 = 'a8ff2c216f85fbf69c6be5e56f9bfe17abe42d38fa7d3882ab26f73ac458961e'


def once(test, text):
    test.assertEqual(1, PREP.count(text), text)


class DisplayConfigTest(unittest.TestCase):
    def test_earlier_bind_is_left(self):
        once(self, """elif $BB awk -v m="$PETC/displayconfig" '$5 == m { f = 1 } END { exit !f }' /proc/self/mountinfo 2>/dev/null; then""")
        self.assertLess(PREP.index('lowerdir=$STAGE/product_etc_ov/up:" /proc/mounts; then'),
                        PREP.index('m="$PETC/displayconfig"'))

    def test_tmpfs_8m(self):
        once(self, '$BB mount -t tmpfs -o size=8m,mode=755 tmpfs "$DOV"')
        self.assertNotIn('size=256k,mode=755 tmpfs "$DOV"', PREP)

    def test_no_overlayfs_bind_fallback(self):
        start = PREP.index('    # 0.5.73: a kernel without overlayfs')
        end = PREP.index('        echo "Display config: read-only overlay on product/etc refused, left out"')
        block = PREP[start:end]
        self.assertLess(PREP.index('if $BB mount -t overlay overlay -o "ro,lowerdir=$DOV/up:$PETC" "$PETC"; then'), start)
        self.assertIn('elif [ -d "$PETC/displayconfig" ] && [ ! -L "$PETC/displayconfig" ] &&', block)
        self.assertIn('cp -a -n "$PETC/displayconfig/." "$DOV/up/displayconfig/" &&', block)
        self.assertIn('$BB mount --bind "$DOV/up/displayconfig" "$PETC/displayconfig"; then', block)
        self.assertTrue(block.endswith('    else\n'))


class TorchTest(unittest.TestCase):
    def test_gate(self):
        once(self, '''if [ "${ONEOS_GUEST_MI_TORCH:-1}" = 1 ] && [ -n "$MDEV" ] && [ -e "$GUEST_SYSTEM_EXT/framework/miui-framework.jar" ] &&''')
        self.assertNotIn('$ROOTFS/system_ext/framework/miui-framework.jar', PREP)
        once(self, '''   [ -d "$PETC/device_features" ] && [ ! -L "$PETC/device_features" ] && [ ! -e "$PETC/device_features/$MDEV.xml" ]; then''')
        once(self, """MDEV=$(getprop ro.product.device 2>/dev/null | tr -cd 'A-Za-z0-9_-')""")

    def test_file_and_bind(self):
        once(self, "            '    <bool name=\"support_android_flashlight\">true</bool>' '</features>' > \"$MDF/$MDEV.xml\" &&")
        once(self, '$BB mount --bind "$MDF" "$PETC/device_features" &&')
        once(self, 'MDF="$STAGE/mi_device_features"')


class FaceFileTorchKeyTest(unittest.TestCase):
    """The fork's face-unlock overlay puts a file of the same name over the torch fix's
    device_features/<device>.xml and hides it, so the face file carries the torch key too."""

    def script(self):
        start = PREP.index('DFDIR="$GUEST_PRODUCT/etc/device_features"')
        end = PREP.index('\nfi\n', start)
        self.assertLess(end, PREP.index('# Replace one media-chip model return with the existing null result.'))
        block = PREP[start:end]
        torch = block.index("        DF_TORCH=''\n")
        eof = block.index('\nEOF\n', torch) + len('\nEOF\n')
        return block[torch:eof]

    def write(self, mi_torch):
        env = {k: v for k, v in os.environ.items() if k != 'ONEOS_GUEST_MI_TORCH'}
        if mi_torch is not None:
            env['ONEOS_GUEST_MI_TORCH'] = mi_torch
        with tempfile.TemporaryDirectory() as t:
            os.mkdir(os.path.join(t, 'up'))
            done = subprocess.run(['dash', '-c', 'DFOV="$1"; DFDEV=testdev\n' + self.script(), 'sh', t],
                                  capture_output=True, text=True, env=env)
            self.assertEqual(0, done.returncode, done.stderr)
            text = (Path(t) / 'up/testdev.xml').read_text()
        root = ET.fromstring(text.encode())
        return text, {e.get('name'): e.text for e in root.iter('bool')}

    def test_torch_key_by_default(self):
        _, bools = self.write(None)
        self.assertEqual({'support_tee_face_unlock': 'true', 'support_android_flashlight': 'true'}, bools)

    def test_torch_key_off(self):
        text, bools = self.write('0')
        self.assertEqual({'support_tee_face_unlock': 'true'}, bools)
        self.assertNotIn('support_android_flashlight', text)


class Pwait2ShimTest(unittest.TestCase):
    def block(self):
        start = PREP.index("# 0.5.73: HyperOS 4 Global's libutils.so")
        return PREP[start:PREP.index('# A preview image (the Android 18 Developer Preview', start)]

    def test_gate_and_hashes(self):
        b = self.block()
        once(self, 'LUJ_OLD=6bc35b75712c4fd262dd4fa2c297de532ad5f0ef0d7ecd3f5f3fa479abdbba57')
        once(self, 'LUJ_NEW=235ba1d67fc61d13968db77ae17f88025732b49c6091adfddee2dfcca82079d8')
        self.assertIn('if [ "${ONEOS_GUEST_PWAIT2_SHIM:-1}" = 1 ] && [ "${kv:-999}" -lt 511 ] && [ -f "$LUJ" ] && [ ! -L "$LUJ" ] &&', b)
        self.assertIn('[ "$($BB sha256sum "$LUJ" 2>/dev/null | $BB cut -c1-64)" = "$LUJ_OLD" ]; then', b)
        self.assertIn('[ "$($BB sha256sum "$LUP.tmp" 2>/dev/null | $BB cut -c1-64)" = "$LUJ_NEW" ] && mv -f "$LUP.tmp" "$LUP" ||', b)
        self.assertIn('if [ "$($BB sha256sum "$LUP" 2>/dev/null | $BB cut -c1-64)" = "$LUJ_NEW" ]; then', b)
        self.assertIn('$BB mount --bind "$LUP" "$LUJ"', b)

    def test_byte_patch(self):
        b = self.block()
        start = b.index("            $BB printf '\\230'")
        end = b.index('            [ "$($BB sha256sum "$LUP.tmp"', start)
        patch = b[start:end].rstrip()
        self.assertTrue(patch.endswith('&&'))
        patch = patch[:-2]
        seeks = re.findall(r'seek=(\d+) count=(\d+)', patch)
        self.assertEqual([('208', '1'), ('216', '1'), ('119012', '1'), ('138320', '72')], seeks)
        size = 140000
        with tempfile.TemporaryDirectory() as t:
            f = Path(t) / 'libutils.so.tmp'
            f.write_bytes(b'\0' * size)
            done = subprocess.run(['sh', '-c', patch], capture_output=True, text=True,
                                  env={**os.environ, 'BB': '', 'LUP': str(f)[:-4]})
            self.assertEqual(0, done.returncode, done.stderr)
            out = f.read_bytes()
        self.assertEqual(size, len(out))
        self.assertEqual(0o230, out[208])
        self.assertEqual(0o230, out[216])
        self.assertEqual(0o333, out[119012])
        self.assertEqual(SHIM_SHA256, hashlib.sha256(out[138320:138320 + 72]).hexdigest())
        changed = [i for i, c in enumerate(out) if c and not 138320 <= i < 138392]
        self.assertEqual([208, 216, 119012], changed)


class NfcTest(unittest.TestCase):
    def test_interact_across_users(self):
        anchor = PREP.index('        cp "$NP" "$STAGE/nfc_app/com.android.nfc.xml" || nok=0\n')
        start = PREP.index('        # 0.5.73: NfcApplication asks ActivityManager.getCurrentUser()')
        self.assertEqual(anchor + len('        cp "$NP" "$STAGE/nfc_app/com.android.nfc.xml" || nok=0\n'), start)
        once(self, '''        if [ $nok = 1 ] && ! grep -q '"android.permission.INTERACT_ACROSS_USERS"' "$STAGE/nfc_app/com.android.nfc.xml"; then''')
        once(self, '''            sed -i 's#</privapp-permissions>#<permission name="android.permission.INTERACT_ACROSS_USERS"/></privapp-permissions>#' \\''')


if __name__ == '__main__':
    unittest.main()
