#!/usr/bin/env python3
"""Root shells' /storage view (guest_start.sh oneos_storage_root_view).

Galaxy S23 LineageOS 24 (owner, 12-13): from Termux su, `ls /sdcard/` said "No such file or
directory" (/sdcard -> /storage/self/primary, no /storage/self) and /storage/emulated/0 was an
empty folder of guest_start.sh's tmpfs: the guest's vold drops guest_start.sh's /data/media/0 bind
at its start. This slices the function out of guest_start.sh and runs it on a temporary root with
a fake mountinfo and a busybox stand-in that logs mounts instead of making them.
"""
import os
from pathlib import Path
import subprocess
import tempfile
import unittest

ROOT = Path(__file__).resolve().parents[1]
SOURCE = (ROOT / 'switcher/assets/guest_start.sh').read_text()
START = SOURCE.index('oneos_storage_root_view() {\n')
END = SOURCE.index('\n}\n', START) + 3
FUNC = SOURCE[START:END]
# {R} is the temporary root: the function's paths are moved under it, its mountinfo too.
FUSE = '1 2 0:50 / {R}/mnt/user/0/emulated rw,nosuid shared:1 - fuse /dev/fuse rw\n'


class RootStorageView(unittest.TestCase):
    def run_view(self, mountinfo, make=('storage/emulated', 'mnt/user/0/emulated/0'), env_extra=None, mount_fails=False):
        with tempfile.TemporaryDirectory() as d:
            d = Path(d)
            for rel in make:
                (d / rel).mkdir(parents=True, exist_ok=True)
            (d / 'mountinfo').write_text(mountinfo.replace('{R}', str(d)))
            log = d / 'mounts.log'
            bb = d / 'bb'
            bb.write_text('#!/bin/sh\n'
                          'if [ "$1" = mount ]; then shift; echo "$*" >> "$MOUNT_LOG"; [ -e "$MOUNT_FAIL" ] && exit 1; exit 0; fi\n'
                          'exec "$@"\n')
            bb.chmod(0o755)
            if mount_fails:
                (d / 'fail').write_text('')
            body = FUNC.replace('/proc/self/mountinfo', str(d / 'mountinfo'))
            for p in ('/storage', '/mnt/user'):
                body = body.replace(f' {p}', f' {d}{p}').replace(f'"{p}', f'"{d}{p}')
            env = dict(os.environ, BB=str(bb), MOUNT_LOG=str(log), MOUNT_FAIL=str(d / 'fail'))
            env.pop('ONEOS_GUEST_ROOT_STORAGE', None)
            env.update(env_extra or {})
            r = subprocess.run(['sh', '-ec', body + '\noneos_storage_root_view'], env=env,
                               capture_output=True, text=True, timeout=30)
            self.assertEqual(r.returncode, 0, r.stderr)
            primary = d / 'storage/self/primary'
            link = os.readlink(primary) if primary.is_symlink() else None
            mounts = log.read_text().split('\n')[:-1] if log.exists() else []
            return r.stdout, mounts, link, d

    def test_binds_fuse_and_makes_primary(self):
        out, mounts, link, d = self.run_view(FUSE)
        self.assertEqual(mounts, [f'--bind {d}/mnt/user/0/emulated {d}/storage/emulated'])
        self.assertEqual(link, f'{d}/storage/emulated/0')
        self.assertIn('bound onto /storage/emulated', out.replace(str(d), ''))

    def test_no_fuse_view_does_nothing(self):
        out, mounts, link, _ = self.run_view('')
        self.assertEqual((mounts, link), ([], None))
        self.assertIn('skipped: no single FUSE view', out)

    def test_two_fuse_views_do_nothing(self):
        out, mounts, link, _ = self.run_view(FUSE + FUSE)
        self.assertEqual((mounts, link), ([], None))

    def test_already_mounted_is_left_alone(self):
        out, mounts, link, d = self.run_view(FUSE + '3 2 0:51 / {R}/storage/emulated/0 rw - f2fs /dev/block/dm-1 rw\n')
        self.assertEqual(mounts, [])
        self.assertEqual(link, f'{d}/storage/emulated/0')
        self.assertIn('already mounted', out)

    def test_missing_storage_is_not_touched(self):
        out, mounts, link, d = self.run_view(FUSE, make=('mnt/user/0/emulated/0',))
        self.assertEqual((mounts, link), ([], None))
        self.assertIn('missing or a symlink', out)

    def test_failed_bind_makes_no_link(self):
        out, mounts, link, _ = self.run_view(FUSE, mount_fails=True)
        self.assertEqual(link, None)
        self.assertIn('failed', out)

    def test_existing_primary_is_kept(self):
        out, mounts, link, d = self.run_view(FUSE, make=('storage/emulated', 'storage/self/primary', 'mnt/user/0/emulated/0'))
        self.assertEqual(link, None)
        self.assertIn('already there', out)

    def test_switch_off(self):
        out, mounts, link, _ = self.run_view(FUSE, env_extra={'ONEOS_GUEST_ROOT_STORAGE': '0'})
        self.assertEqual((mounts, link), ([], None))
        self.assertIn('off (ONEOS_GUEST_ROOT_STORAGE=0)', out)

    def test_called_once_after_vold_settles(self):
        self.assertEqual(SOURCE.count('\n    oneos_storage_root_view\n'), 1)
        at = SOURCE.index('\n    oneos_storage_root_view\n')
        self.assertLess(SOURCE.index('( cd / 2>/dev/null; oneos_media_watch ) </dev/null &'), at)
        self.assertLess(SOURCE.rindex('if [ "$oneos_media_ready" != 1 ]; then', 0, at), at)


if __name__ == '__main__':
    unittest.main()
