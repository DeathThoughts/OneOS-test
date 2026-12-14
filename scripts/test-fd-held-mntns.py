#!/usr/bin/env python3
"""Mount namespaces held only by a file descriptor, at the in-place return and in the root script.

S23 SM-S911B, One UI with KernelSU and NeoZygisk (2026-12-13, after a ColorOS
session): NeoZygisk's zygiskd64 keeps two mount namespaces open as fds, with no
process inside. They kept the stage's rootfs, proc, sys... and system.raw's loop
after an in-place return whose Gate A had passed, and the app refused every
stage verb until a reboot. These tests run the shipped functions
(return_to_oneui.sh: fd_held_ns, fd_ns_unmount, fd_ns_left and Gate A's check;
oneos_root.sh: mounted_anywhere) against a fake /proc whose fd and ns/mnt links
point at mnt:[ID], and a stand-in busybox whose nsenter --mount=FILE "enters"
the namespace the link names: cat /proc/self/mountinfo prints that namespace's
table, mount and umount are logged (and umount -l takes the line out).
"""
import os
import shutil
import subprocess
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
RETURN = (ROOT / 'switcher/assets/return_to_oneui.sh').read_text()
ROOT_SH = (ROOT / 'app-android/app/src/full/assets/root/oneos_root.sh').read_text()
STAGE = '/data/local/tmp/oneos'

FAKE_BB = r'''#!/bin/sh
a=$1; shift
case "$a" in
  nsenter)
    case "$1" in --mount=*) f=${1#--mount=} ;; *) echo "fake nsenter: $*" >&2; exit 9 ;; esac
    shift; [ "$1" = -- ] && shift
    ns=$(readlink "$f") || exit 1
    case "$ns" in mnt:\[*\]) ;; *) exit 1 ;; esac
    id=${ns#mnt:[}; id=${id%]}
    [ ! -f "$FIX/deny.$id" ] || exit 1
    echo "enter $id" >> "$FIX/log"
    FAKE_NS=$id exec "$@" ;;
  cat)
    if [ -n "${FAKE_NS:-}" ] && [ "$1" = /proc/self/mountinfo ]; then exec cat "$FIX/ns.$FAKE_NS"; fi
    exec cat "$@" ;;
  mount)
    echo "$FAKE_NS mount $*" >> "$FIX/log"
    [ ! -f "$FIX/noprivate.$FAKE_NS" ] ;;
  umount)
    echo "$FAKE_NS umount $*" >> "$FIX/log"
    [ "$1" = -l ] && shift
    [ -f "$FIX/keep.$FAKE_NS" ] && { echo "Device or resource busy" >&2; exit 1; }
    awk -v m="$1" '$5 != m' "$FIX/ns.$FAKE_NS" > "$FIX/ns.tmp" && mv "$FIX/ns.tmp" "$FIX/ns.$FAKE_NS" ;;
  ls)
    if [ "${FAKE_LS:-}" = busybox ]; then exec busybox ls "$@"; fi
    exec ls "$@" ;;
  *) exec "$a" "$@" ;;
esac
'''


def table(points, binds=()):
    """A mountinfo: the root, then a tmpfs on each point, then (source, point) binds from /data."""
    lines = ['22 1 253:0 / / rw,relatime - ext4 /dev/root rw']
    for i, p in enumerate(points):
        lines.append(f'{30 + i} 22 0:{40 + i} / {p} rw,relatime - tmpfs tmpfs rw')
    for i, (src, p) in enumerate(binds):
        lines.append(f'{60 + i} 22 254:5 {src} {p} ro,relatime - f2fs /dev/block/dm-50 rw')
    return '\n'.join(lines) + '\n'


SESSION = [STAGE + '/rootfs', STAGE + '/rootfs/proc', STAGE + '/rootfs/sys', STAGE + '/rootfs/sys/fs/selinux']
# Never the stage: a sibling with the same prefix, its parent, and One UI's own.
OTHERS = ['/data/local/tmp/oneos_logs', '/data/local/tmp', '/data', '/apex/com.android.art']


def shells():
    out = [('dash', 'dash'), ('busybox ash', 'busybox')]
    if shutil.which('mksh'):
        out.append(('mksh', 'mksh'))
    return [(n, c) for n, c in out if shutil.which(c)]


def shell_cmd(shell):
    return ['busybox', 'ash', '-c'] if shell == 'busybox' else [shell, '-c']


def return_functions():
    start = RETURN.index('FDNS_PROC=/proc\n')
    end = RETURN.index('\nseen=" "\n', start)
    return RETURN[start:end] + '\n'


def root_functions():
    start = ROOT_SH.index('mounted_anywhere() {')
    end = ROOT_SH.index('\nbacked_by_files_in() {', start)
    return ROOT_SH[start:end] + '\n'


class FdHeldNamespaces(unittest.TestCase):
    def setUp(self):
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.t = Path(temp.name)
        self.proc = self.t / 'proc'
        self.fix = self.t / 'fix'
        self.fix.mkdir()
        (self.fix / 'log').write_text('')
        self.bb = self.t / 'busybox'
        self.bb.write_text(FAKE_BB)
        self.bb.chmod(0o755)
        # init (and an fd of its own on its namespace and on the bootstrap one), the bootstrap
        # namespace (pid 2), zygiskd64 holding two templates, an app in a third namespace that
        # also holds a template's fd (the same ID twice: entered once), a socket fd.
        self.process(1, 'init', 100, {14: 'mnt:[100]', 16: 'mnt:[515]', 3: 'socket:[77]'})
        self.process(2, 'kthreadd', 515, {})
        self.process(700, 'zygiskd64', 600, {12: 'mnt:[5233]', 14: 'mnt:[5232]', 5: 'anon_inode:[eventfd]'})
        self.process(800, 'com.oneos', 600, {9: 'mnt:[5233]'})
        # Tables: init's and the processes' namespaces have the stage too; only the fd-held ones may be entered.
        for ns in (100, 515, 600):
            self.ns(ns, table(SESSION + OTHERS))
        self.ns(5233, table(SESSION + OTHERS))
        self.ns(5232, table(OTHERS))

    def process(self, pid, comm, ns, fds):
        d = self.proc / str(pid)
        (d / 'ns').mkdir(parents=True)
        (d / 'fd').mkdir()
        (d / 'comm').write_text(comm + '\n')
        os.symlink(f'mnt:[{ns}]', d / 'ns/mnt')
        for n, target in fds.items():
            os.symlink(target, d / 'fd' / str(n))

    def ns(self, ns, text):
        (self.fix / f'ns.{ns}').write_text(text)

    def log(self):
        return (self.fix / 'log').read_text().splitlines()

    def run_sh(self, shell, script, fake_ls=''):
        env = dict(os.environ, FIX=str(self.fix), BB=str(self.bb), FAKE_LS=fake_ls, LC_ALL='C', QUOTING_STYLE='literal')
        return subprocess.run(shell_cmd(shell) + [script], env=env, capture_output=True, text=True, timeout=60)

    def run_return(self, shell, body, fake_ls=''):
        script = ('say() { echo "SAY $*"; }\nfailsafe() { echo "FAILSAFE $*"; exit 7; }\n' + return_functions() +
                  f'FDNS_PROC={self.proc}\nS={STAGE}\n' + body)
        return self.run_sh(shell, script, fake_ls)

    def variants(self):
        for name, shell in shells():
            # busybox's ls too where there is one (CI's runner may have none).
            for ls in ('', 'busybox') if shutil.which('busybox') else ('',):
                yield name, shell, ls

    def reset(self):
        (self.fix / 'log').write_text('')
        self.ns(5233, table(SESSION + OTHERS))
        self.ns(5232, table(OTHERS))
        for f in self.fix.glob('deny.*'):
            f.unlink()
        for f in self.fix.glob('keep.*'):
            f.unlink()
        for f in self.fix.glob('noprivate.*'):
            f.unlink()

    def test_lists_only_namespaces_no_process_is_in(self):
        for name, shell, ls in self.variants():
            with self.subTest(shell=name, ls=ls or 'host'):
                r = self.run_return(shell, 'fd_held_ns', ls)
                self.assertEqual('', r.stderr)
                got = {l.split()[0]: sorted(l.split()[1:]) for l in r.stdout.splitlines()}
                self.assertEqual({
                    'mnt:[5233]': sorted([f'{self.proc}/700/fd/12', f'{self.proc}/800/fd/9']),
                    'mnt:[5232]': [f'{self.proc}/700/fd/14'],
                }, got, 'init\'s namespace, the bootstrap one and the processes\' are not fd-held')

    def test_unmounts_the_stage_deepest_first_and_nothing_else(self):
        for name, shell, ls in self.variants():
            with self.subTest(shell=name, ls=ls or 'host'):
                self.reset()
                r = self.run_return(shell, 'fd_ns_unmount "$S"', ls)
                self.assertEqual(0, r.returncode, r.stderr)
                log = self.log()
                entered = {l.split()[1] for l in log if l.startswith('enter ')}
                self.assertEqual({'5233', '5232'}, entered, 'only the fd-held namespaces are entered')
                ops = [l for l in log if not l.startswith('enter ')]
                self.assertTrue(all(l.startswith('5233 ') for l in ops), ops)
                private = [l.split()[-1] for l in ops if ' mount --make-private ' in l]
                unmounted = [l.split()[-1] for l in ops if ' umount -l ' in l]
                self.assertEqual(sorted(SESSION), sorted(private))
                self.assertEqual(sorted(SESSION), sorted(unmounted))
                for i, child in enumerate(unmounted):
                    for parent in unmounted[i + 1:]:
                        self.assertFalse(parent.startswith(child + '/'), f'{parent} before {child}: {unmounted}')
                self.assertLess(max(i for i, l in enumerate(ops) if 'make-private' in l),
                                min(i for i, l in enumerate(ops) if 'umount' in l), 'all private before any unmount')
                for o in OTHERS:
                    self.assertFalse(any(l.endswith(' ' + o) for l in ops), o)
                self.assertIn('SAY fd-held namespace mnt:[5233] (pid 700 zygiskd64): 4 stage mounts unmounted', r.stdout)
                self.assertNotIn('5232', r.stdout)
                # What Gate A then reads: nothing left.
                r = self.run_return(shell, 'fd_ns_left "$S"', ls)
                self.assertEqual('', r.stdout + r.stderr)

    def test_a_bind_from_the_stage_is_unmounted_too(self):
        # A template holding only a samcam-style bind: its mount point is One UI's path, its source the stage.
        bind = ('/local/tmp/oneos/samcam_build/x.so', '/system/lib64/x.so')
        for name, shell, ls in self.variants():
            with self.subTest(shell=name, ls=ls or 'host'):
                self.reset()
                self.ns(5233, table(OTHERS))
                self.ns(5232, table(OTHERS, [bind]))
                r = self.run_return(shell, 'fd_ns_unmount "$S"\n' + self.gate_a() + 'echo PASSED\n', ls)
                ops = [l for l in self.log() if not l.startswith('enter ')]
                self.assertEqual(['5232 mount --make-private /system/lib64/x.so', '5232 umount -l /system/lib64/x.so'], ops)
                self.assertIn('SAY fd-held namespace mnt:[5232] (pid 700 zygiskd64): 1 stage mounts unmounted', r.stdout)
                self.assertEqual(0, r.returncode, r.stdout + r.stderr)
                self.assertIn('PASSED', r.stdout)

    def test_nothing_unmounted_where_a_mount_cannot_be_made_private(self):
        for name, shell, ls in self.variants():
            with self.subTest(shell=name, ls=ls or 'host'):
                self.reset()
                (self.fix / 'noprivate.5233').write_text('')
                r = self.run_return(shell, 'fd_ns_unmount "$S"', ls)
                self.assertFalse([l for l in self.log() if ' umount ' in l])
                self.assertIn('only 0 of 4 stage mounts could be made private, none unmounted there', r.stdout)

    def gate_a(self):
        start = RETURN.index('# Nor in a namespace only a file descriptor holds')
        return RETURN[start:RETURN.index('\n', RETURN.index('failsafe', start)) + 1]

    def test_gate_a_fails_on_a_stage_mount_left_in_an_fd_held_namespace(self):
        for name, shell, ls in self.variants():
            with self.subTest(shell=name, ls=ls or 'host'):
                self.reset()
                (self.fix / 'keep.5233').write_text('')
                r = self.run_return(shell, 'fd_ns_unmount "$S"\n' + self.gate_a() + 'echo PASSED\n', ls)
                self.assertEqual(7, r.returncode, r.stdout + r.stderr)
                self.assertIn('0 of 4 stage mounts unmounted; first error: ' + SESSION[-1], r.stdout)
                fs = [l for l in r.stdout.splitlines() if 'FAILSAFE' in l or l.startswith('/')]
                self.assertIn('FAILSAFE stage still mounted in a namespace held only by a file descriptor', fs[0])
                self.assertIn('mnt:[5233] ' + STAGE + '/rootfs', r.stdout)
                self.assertTrue(any(f'{self.proc}/700/fd/12 mnt:[5233]' in l or f'{self.proc}/800/fd/9 mnt:[5233]' in l
                                    for l in fs), fs)
                self.assertNotIn('PASSED', r.stdout)

    def test_gate_a_passes_when_clean_and_counts_binds_by_source(self):
        for name, shell, ls in self.variants():
            with self.subTest(shell=name, ls=ls or 'host'):
                self.reset()
                r = self.run_return(shell, self.gate_a() + 'echo PASSED\n', ls)
                self.assertEqual(7, r.returncode, 'the session mounts are still there')
                self.ns(5233, table(OTHERS))
                r = self.run_return(shell, self.gate_a() + 'echo PASSED\n', ls)
                self.assertIn('PASSED', r.stdout, r.stdout + r.stderr)
                # A bind from the stage onto One UI's path (a samcam lib), as the processes' check counts it.
                self.ns(5232, table(OTHERS, [('/local/tmp/oneos/samcam_build/libx.so', '/system/lib64/libx.so')]))
                r = self.run_return(shell, self.gate_a() + 'echo PASSED\n', ls)
                self.assertEqual(7, r.returncode, r.stdout)
                self.assertIn('mnt:[5232] /system/lib64/libx.so', r.stdout)

    def test_gate_a_fails_on_a_namespace_that_cannot_be_entered_but_not_on_a_closed_fd(self):
        for name, shell, ls in self.variants():
            with self.subTest(shell=name, ls=ls or 'host'):
                self.reset()
                self.ns(5233, table(OTHERS))
                (self.fix / 'deny.5232').write_text('')
                r = self.run_return(shell, 'fd_ns_unmount "$S"\n' + self.gate_a() + 'echo PASSED\n', ls)
                self.assertIn(f'fd-held namespace mnt:[5232] (pid 700 zygiskd64, fd {self.proc}/700/fd/14): could not be entered',
                              r.stdout)
                self.assertIn(f'{self.proc}/700/fd/14 mnt:[5232] (could not be entered)', r.stdout)
                self.assertEqual(7, r.returncode)
        # Its fd closed between the listing and the read (simulated: the link now names another namespace).
        self.reset()
        self.ns(5233, table(OTHERS))
        (self.fix / 'deny.5232').write_text('')
        script = ('say() { echo "SAY $*"; }\n' + return_functions() + f'FDNS_PROC={self.proc}\n' +
                  f'fd_held_ns() {{ echo "mnt:[5232] {self.proc}/700/fd/14"; rm {self.proc}/700/fd/14; '
                  f'ln -s "mnt:[9]" {self.proc}/700/fd/14; }}\n'
                  f'fd_ns_left {STAGE}; fd_ns_unmount {STAGE}; echo DONE\n')
        r = self.run_sh('dash', script)
        self.assertEqual('DONE', r.stdout.strip(), r.stdout + r.stderr)

    def test_in_place_return_order(self):
        i_loop = RETURN.index('seen=" "\nfor p in /proc/[0-9]*; do')
        i_pass = RETURN.index('\nfd_ns_unmount "$S"\n')
        i_gate = RETURN.index('left=$(fd_ns_left "$S"')
        i_proc_gate = RETURN.index('[ -z "$left" ] || failsafe "stage still mounted: $left"')
        i_detach = RETURN.index('say "stage loop devices detached: $freed"')
        self.assertLess(i_loop, i_pass)
        self.assertLess(i_pass, i_proc_gate)
        self.assertLess(i_proc_gate, i_gate)
        self.assertLess(i_gate, i_detach, 'the loops are detached after the fd-held namespaces are clean')
        self.assertNotIn('nsenter -t "$fh', return_functions())
        for line in return_functions().splitlines():
            if 'umount' in line and 'nsenter' in line:
                self.assertIn('"$BB" nsenter --mount="$fh_fd" -- "$BB" umount -l "$mp"', line)

    def run_root(self, shell, body, fake_ls=''):
        script = ('find_tools() { BB=$FAKEBB; }\n' + root_functions() +
                  f'PROC={self.proc}\nBB=""\n' + body)
        env = dict(os.environ, FIX=str(self.fix), FAKEBB=str(self.bb), FAKE_LS=fake_ls, LC_ALL='C', QUOTING_STYLE='literal',
                   PATH=f'{self.t / "bin"}:' + os.environ['PATH'])
        return subprocess.run(shell_cmd(shell) + [script], env=env, capture_output=True, text=True, timeout=60)

    def test_root_script_names_the_holder(self):
        # The root script's own ls and cat come from PATH (toybox on the phone); here the host's or busybox's.
        (self.t / 'bin').mkdir()
        for name, shell, ls in self.variants():
            with self.subTest(shell=name, ls=ls or 'host'):
                self.reset()
                lsbin = self.t / 'bin/ls'
                lsbin.unlink(missing_ok=True)
                if ls == 'busybox':
                    lsbin.write_text('#!/bin/sh\nexec busybox ls "$@"\n')
                    lsbin.chmod(0o755)
                for pid in (1, 2, 700, 800):
                    (self.proc / str(pid) / 'mountinfo').write_text(table(OTHERS))
                (self.proc / 'self').mkdir(exist_ok=True)
                (self.proc / 'self/mountinfo').write_text(table(OTHERS))
                r = self.run_root(shell, f'mounted_anywhere {STAGE}')
                self.assertEqual(0, r.returncode, r.stderr)
                got = r.stdout.splitlines()
                # The first holder in /proc order names it: zygiskd64 (pid 700) before the app (800).
                self.assertEqual(sorted(f'{p} (held by zygiskd64 700)' for p in SESSION), got)
                self.assertFalse([l for l in self.log() if ' umount' in l or ' mount' in l], 'read only')
                self.assertEqual({'5233', '5232'}, {l.split()[1] for l in self.log() if l.startswith('enter ')})
                # A process's own table still counts as before; one that cannot be entered is left out.
                (self.fix / 'deny.5233').write_text('')
                r = self.run_root(shell, f'mounted_anywhere {STAGE}')
                self.assertEqual('', r.stdout, r.stderr)
                (self.proc / '800/mountinfo').write_text(table([STAGE + '/rootfs'] + OTHERS))
                r = self.run_root(shell, f'mounted_anywhere {STAGE}')
                self.assertEqual([STAGE + '/rootfs'], r.stdout.splitlines())
                # Asked about a folder: only what is at or under it.
                (self.fix / 'deny.5233').unlink()
                r = self.run_root(shell, f'mounted_anywhere {STAGE}/rootfs/sys')
                self.assertEqual(sorted(f'{p} (held by zygiskd64 700)' for p in SESSION[2:]), r.stdout.splitlines())


if __name__ == '__main__':
    unittest.main()
