#!/usr/bin/env python3
"""The guest's own-fingerprint flag written by guest_prepare.sh.

patches/guest_fp_own.py's hooks run only while OneOSGuestFp.on() finds
data/system/oneos_guest_fp_own in the guest's data. The fork carried only the
reader of that flag, so the Galaxy S23 LineageOS 24 set (lineage-dm1q, owner's
test 2026-12-13) kept unlocking with One UI's fingerprints. The writer block,
brought from upstream 0.5.70, is cut out of guest_prepare.sh here and run in sh
with a temporary stage. Every host /data path in it is pointed into the
temporary directory, so the test never touches the real /data.
"""
import os
from pathlib import Path
import re
import subprocess
import tempfile
import unittest

ROOT = Path(__file__).resolve().parents[1]
PREPARE = ROOT / 'switcher/assets/guest_prepare.sh'
BEGIN = '# Fork: brought from upstream 0.5.70'
END = '# Only a set whose services.jar refuses removals copies the lists'

# chown, chcon and getprop are the phone's; a stub keeps them harmless here.
STUBS = '''
chown() { return 0; }
getprop() { return 0; }
'''


def writer_block():
    source = PREPARE.read_text()
    start = source.index(BEGIN)
    end = source.index(END, start)
    return source[start:end]


def host_paths_into(block):
    # Host paths stand after a space or '=' ("$STAGE/data/..." and "$STAGE"/data/... do not).
    block = re.sub(r'(?<=[\s=])/data/', '$HOSTDATA/', block)
    # 0.5.71's HIDL guard (R2988) asks servicemanager for the AIDL fingerprint HAL: a stub answers instead.
    return block.replace('/system/bin/service check', '"$FAKE_SERVICE" check')


class GuestFpOwnFlagTest(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.raw = writer_block()
        cls.block = host_paths_into(cls.raw)

    def setUp(self):
        self.temp = tempfile.TemporaryDirectory(prefix='oneos-fp-own-flag-')
        base = Path(self.temp.name)
        self.stage = base / 'stage'
        self.host = base / 'host'
        (self.stage / 'data/system/users/0').mkdir(parents=True)
        (self.host / 'vendor_de/0').mkdir(parents=True)
        (self.stage / '.oneos_stage').write_text(
            '{\n  "schema": "oneos.stage/2",\n  "versionCode": 1,\n  "profile": "s23",\n'
            '  "image": "lineage24-dm1q",\n  "set": "lineage-dm1q",\n  "created": 1\n}\n')
        bb = base / 'bb'
        bb.write_text('#!/bin/sh\nexit 0\n')
        bb.chmod(0o755)
        self.bb = bb
        # servicemanager: the AIDL fingerprint HAL is listed (as on the owner's S23) unless FP_HAL=hidl.
        service = base / 'service'
        service.write_text('#!/bin/sh\n[ "$FP_HAL" = hidl ] || echo "Service $2: found"\n')
        service.chmod(0o755)
        self.service = service
        self.flag = self.stage / 'data/system/oneos_guest_fp_own'

    def tearDown(self):
        self.temp.cleanup()

    def guards(self, with_patch):
        lines = ['# framework overlays built by scripts/make-overlays.sh']
        if with_patch:
            lines.append('# ONEOS_GUEST_FP_CHAIN: services_patched.jar + patches/guest_fp_own.py (helper OneOSGuestFp)')
        (self.stage / 'guards.txt').write_text('\n'.join(lines) + '\n')

    def run_block(self, **extra):
        env = {k: v for k, v in os.environ.items()
               if not k.startswith('ONEOS_GUEST_')}
        env.update({'STAGE': str(self.stage), 'BB': str(self.bb), 'HOSTDATA': str(self.host),
                    'ONEUI95_IMAGE': '0', 'FAKE_SERVICE': str(self.service), 'guarded_services': str(self.stage / 'services_patched.jar')})
        env.update(extra)
        result = subprocess.run(['sh', '-c', STUBS + self.block], env=env,
                                capture_output=True, text=True)
        self.assertEqual(0, result.returncode, result.stdout + result.stderr)
        return result

    def borrowed_lists(self):
        users0 = self.stage / 'data/system/users/0'
        for name in ('settings_fingerprint.xml', 'settings_fingerprint_0.xml'):
            (users0 / name).write_text('<fingerprints/>')
        return users0

    def test_block_is_found_and_has_no_bare_host_paths_left(self):
        self.assertIn('FPO_FLAG="$STAGE/data/system/oneos_guest_fp_own"', self.raw)
        self.assertIn('elif [ ! -L "$FPO_FLAG" ]; then', self.raw)
        code = '\n'.join(l for l in self.block.splitlines() if not l.lstrip().startswith('#'))
        self.assertIsNone(re.search(r'(?<![\w"])/data/', code), 'a host /data path escaped the redirect')

    def test_writer_comes_before_the_carry_that_reads_it(self):
        source = PREPARE.read_text()
        self.assertLess(source.index(BEGIN), source.index('if [ "$BIO_GUARD" = 1 ]; then\n    # ColorOS'))
        self.assertLess(source.index('FPO_FLAG="$STAGE/data/system/oneos_guest_fp_own"'),
                        source.index('[ -f "$FPO_FLAG" ] && grep -q \'patches/guest_face_own.py\''))

    def test_a_patch_in_guards_writes_the_flag_and_drops_the_borrowed_list(self):
        self.guards(True)
        users0 = self.borrowed_lists()
        result = self.run_block()
        self.assertTrue(self.flag.is_file(), result.stdout)
        self.assertEqual([], sorted(p.name for p in users0.glob('settings_fingerprint*.xml')))
        self.assertIn("One UI's borrowed fingerprint list removed (2 file(s))", result.stdout)
        # The throwaway user's HAL folders are made in the (redirected) host data.
        self.assertTrue((self.host / 'vendor_de/90/facedata').is_dir())
        self.assertTrue((self.host / 'vendor_de/90/fpdata').is_dir())
        self.assertEqual('lineage24-dm1q\n', (self.host / 'local/oneos_bio/current').read_text())

    def test_a_second_start_keeps_the_guests_own_list(self):
        self.guards(True)
        self.run_block()
        own = self.stage / 'data/system/users/0/settings_fingerprint_0.xml'
        own.write_text('<fingerprints guest="own"/>')
        self.run_block()
        self.assertEqual('<fingerprints guest="own"/>', own.read_text())

    def test_fp_own_off_writes_no_flag_and_removes_an_old_one(self):
        self.guards(True)
        self.run_block(ONEOS_GUEST_FP_OWN='0')
        self.assertFalse(self.flag.exists())
        self.flag.write_text('')
        users0 = self.borrowed_lists()
        self.run_block(ONEOS_GUEST_FP_OWN='0')
        self.assertFalse(self.flag.exists())
        self.assertEqual(2, len(list(users0.glob('settings_fingerprint*.xml'))))

    def test_a_hidl_fingerprint_hal_borrows_one_uis_prints(self):
        # 0.5.71 (R2988, S23 FE): no AIDL IFingerprint, so no flag and One UI's lists stay, whatever FP_OWN says.
        self.guards(True)
        users0 = self.borrowed_lists()
        result = self.run_block(FP_HAL='hidl', ONEOS_GUEST_FP_OWN='1')
        self.assertFalse(self.flag.exists())
        self.assertEqual(2, len(list(users0.glob('settings_fingerprint*.xml'))))
        self.assertFalse((self.host / 'vendor_de/90').exists())
        self.assertIn('no AIDL fingerprint HAL (HIDL sensor)', result.stdout)

    def test_guards_without_the_patch_write_no_flag(self):
        self.guards(False)
        users0 = self.borrowed_lists()
        self.run_block()
        self.assertFalse(self.flag.exists())
        self.assertEqual(2, len(list(users0.glob('settings_fingerprint*.xml'))))
        self.assertFalse((self.host / 'vendor_de/90').exists())

    def test_a_symlinked_flag_is_never_written_or_removed(self):
        outside = Path(self.temp.name) / 'outside'
        outside.write_text('keep')
        dangling = Path(self.temp.name) / 'nowhere'
        for target in (outside, dangling):
            for with_patch, fp_own in ((True, '1'), (True, '0'), (False, '1')):
                with self.subTest(target=target.name, patch=with_patch, fp_own=fp_own):
                    if self.flag.is_symlink():
                        self.flag.unlink()
                    self.flag.symlink_to(target)
                    self.guards(with_patch)
                    self.run_block(ONEOS_GUEST_FP_OWN=fp_own)
                    self.assertTrue(self.flag.is_symlink())
                    self.assertEqual(str(target), os.readlink(self.flag))
                    self.assertEqual('keep', outside.read_text())
                    self.assertFalse(dangling.exists())


if __name__ == '__main__':
    unittest.main()
