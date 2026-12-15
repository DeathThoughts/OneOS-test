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

    def test_fuse_without_optional_mountinfo_fields(self):
        out, mounts, link, d = self.run_view(FUSE.replace(' shared:1', ''))
        self.assertEqual(mounts, [f'--bind {d}/mnt/user/0/emulated {d}/storage/emulated'])
        self.assertEqual(link, f'{d}/storage/emulated/0')

    def test_waiter_is_common(self):
        call = '\noneos_storage_root_start\n'
        self.assertEqual(SOURCE.count(call), 1)
        at = SOURCE.index(call)
        self.assertLess(SOURCE.index('pivot_root . postinstall'), at)
        self.assertLess(SOURCE.index('# The guest vold names, last before the guest framework starts'), at)
        self.assertLess(SOURCE.index('( oneos_media_late; oneos_media_hold_done'), at)
        self.assertLess(at, SOURCE.index('exec /data/zygote_exec'))
        late = SOURCE[SOURCE.index('oneos_media_late() {\n'):SOURCE.index('# OneOS: pivot_root left')]
        self.assertNotIn('oneos_storage_root_view', late)
        self.assertEqual(SOURCE.count('\n                oneos_storage_root_view\n'), 1)

    def run_waiter(self, snapshots):
        with tempfile.TemporaryDirectory() as d:
            root = Path(d)
            (root / 'mnt/user/0/emulated/0').mkdir(parents=True)
            for i, snapshot in enumerate(snapshots):
                (root / str(i)).write_text(snapshot.replace('{R}', d))
            (root / 'mountinfo').write_text((root / '0').read_text())
            (root / 'index').write_text('0')
            bb = root / 'bb'
            bb.write_text('#!/bin/sh\n'
                          'if [ "$1" = sleep ]; then\n'
                          '  i=$(cat "$R/index"); i=$((i+1)); echo "$i" > "$R/index"\n'
                          '  [ ! -f "$R/$i" ] || cp "$R/$i" "$R/mountinfo"\n'
                          '  exit 0\n'
                          'fi\nexec "$@"\n')
            bb.chmod(0o755)
            start = SOURCE.index('oneos_storage_root_wait() {\n')
            end = SOURCE.index('\n}\n', start) + 3
            body = SOURCE[start:end].replace('/proc/self/mountinfo', d + '/mountinfo')
            body = body.replace('"/mnt/user', '"' + d + '/mnt/user').replace(' -d /mnt/user', ' -d ' + d + '/mnt/user')
            body += '\noneos_storage_root_view() { echo VIEW; }\noneos_storage_root_wait\n'
            env = dict(os.environ, BB=str(bb), R=d, oneos_sv_wait_polls=str(len(snapshots)), oneos_sv_wait_interval='0')
            r = subprocess.run(['sh', '-ec', body], env=env, capture_output=True, text=True, timeout=10)
            self.assertEqual(r.returncode, 0, r.stderr)
            return r.stdout, int((root / 'index').read_text())

    def test_waiter_needs_three_stable_polls(self):
        changed = FUSE.replace('1 2 ', '3 2 ', 1)
        out, polls = self.run_waiter(['', FUSE, FUSE, FUSE + FUSE, changed, changed, changed])
        self.assertEqual(out, 'VIEW\n')
        self.assertEqual(polls, 6)

    def test_waiter_times_out_once(self):
        out, polls = self.run_waiter(['', '', ''])
        self.assertEqual(polls, 3)
        self.assertEqual(out.count('[Pivoted Root] Root storage view skipped:'), 1)
        self.assertNotIn('VIEW', out)

    def run_start(self, enabled, private):
        start = SOURCE.index('oneos_storage_root_start() {\n')
        end = SOURCE.index('\n}\n', start) + 3
        body = SOURCE[start:end] + '\noneos_storage_root_wait() { echo VIEW; }\noneos_storage_root_start\nwait\n'
        r = subprocess.run(['sh', '-ec', body],
                           env=dict(os.environ, ONEOS_GUEST_ROOT_STORAGE=enabled, oneos_sv_private=private),
                           capture_output=True, text=True, timeout=10)
        self.assertEqual(r.returncode, 0, r.stderr)
        return r.stdout

    def test_disabled_starts_no_waiter(self):
        out = self.run_start('0', '1')
        self.assertIn('off (ONEOS_GUEST_ROOT_STORAGE=0)', out)
        self.assertNotIn('VIEW', out)

    def test_nonprivate_mount_tree_starts_no_waiter(self):
        out = self.run_start('1', '0')
        self.assertIn('mount tree is not private', out)
        self.assertNotIn('VIEW', out)

    def test_enabled_starts_one_waiter(self):
        self.assertEqual(self.run_start('1', '1'), 'VIEW\n')


if __name__ == '__main__':
    unittest.main()
