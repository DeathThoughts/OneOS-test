#!/usr/bin/env python3
"""guest_prepare.sh's app_storage_loop.sh: the one-time full compile writes its
done mark only after it compiled something.

Upstream 0.5.76 found its UI-dexopt step ran before the guest's package manager
answered (S23 FE ColorOS R3361, F55 12-12): the list was empty, the done mark
was written anyway and ColorOS ran uncompiled for that framework. The fork's
full step (on by default) had the same flaw and takes the same fix: the list is
asked for up to 30 times, 10 s apart; an empty list logs and leaves no mark; the
mark ("<framework.jar md5> full2") is written only when at least one
`cmd package compile` succeeded.

Runs the real step from the APPLOOP heredoc in every shell present, with pm,
cmd and sleep stubbed and the compile subshell run in the foreground."""
from pathlib import Path
import hashlib, os, shutil, subprocess, tempfile, unittest

ROOT = Path(__file__).resolve().parents[1]
SCRIPT = (ROOT / 'switcher/assets/guest_prepare.sh').read_text()
HEAD = "app_storage_loop.sh\" <<'APPLOOP'\n"
START = SCRIPT.index(HEAD) + len(HEAD)
BODY = SCRIPT[START:SCRIPT.index('\nAPPLOOP\n', START) + 1]
STEP_START = BODY.index('    if [ $up -eq 12 ]')
STEP = BODY[STEP_START:BODY.index('    # No net_fix.sh here', STEP_START)]
BG = ') < /dev/null > /dev/null 2>&1 &\n'
assert STEP.count(BG) == 1, 'the compile subshell is no longer the one background job of the step'
STEP = STEP.replace(BG, ') < /dev/null > /dev/null 2>&1\n')
SUBS = [('/data/oneos_dexopt.disable', '"$T/dexopt.disable"'),
        ('/data/oneos_dexopt.done', '"$T/dexopt.done"'),
        ('/data/oneos_dexopt.log', '"$T/dexopt.log"'),
        ('/data/app_storage.log', '"$T/app_storage.log"'),
        ('/data/oneos_bin/busybox', '"$T/nobusybox"'),
        ('/system/framework/framework.jar', '"$T/fw.jar"'),
        ('/system/framework/services.jar', '"$T/svc.jar"')]
for a, b in SUBS:
    assert a in STEP, a
    STEP = STEP.replace(a, b)
assert '/data/' not in STEP.replace('"$T/', '')
SHELLS = [s for s in ('dash', 'busybox', 'mksh', 'bash') if shutil.which(s)]
KEY = hashlib.md5(b'framework').hexdigest()
STUBS = {
    # pm answers with an empty list for the first $EMPTY calls, then with $PKGS.
    'pm': '''n=$(($(cat "$T/pm.n" 2>/dev/null || echo 0) + 1)); echo $n > "$T/pm.n"
[ "$n" -le "$EMPTY" ] && exit 0
for p in $PKGS; do echo "package:$p"; done
''',
    'cmd': '''case "$1 $2" in
    "package compile") echo "compile $*" >> "$T/events"; [ -n "$FAIL" ] && { echo Failure; exit 1; }; echo Success ;;
    "notification post") shift 5; echo "note $1" >> "$T/events" ;;
esac
exit 0
''',
    'sleep': 'echo "sleep $*" >> "$T/events"\n',
}


def run(shell, empty=0, pkgs='com.a com.b com.c', fail='', done=None):
    """Returns (events, log, done mark or None)."""
    with tempfile.TemporaryDirectory() as d:
        t = Path(d)
        b = t / 'bin'
        b.mkdir()
        for name, body in STUBS.items():
            p = b / name
            p.write_text('#!/bin/sh\n' + body)
            p.chmod(0o755)
        (t / 'fw.jar').write_bytes(b'framework')
        (t / 'events').write_text('')
        if done is not None:
            (t / 'dexopt.done').write_text(done + '\n')
        # busybox sh runs sleep as a built-in applet, not from PATH.
        pre = ''.join(f'{n}() {{ "$T/bin/{n}" "$@"; }}\n' for n in STUBS)
        (t / 'step.sh').write_text(pre + 'up=12\n' + STEP)
        argv = [shell, 'sh'] if shell == 'busybox' else [shell]
        env = {**os.environ, 'T': d, 'EMPTY': str(empty), 'PKGS': pkgs, 'FAIL': fail,
               'PATH': f'{b}{os.pathsep}{os.environ["PATH"]}'}
        r = subprocess.run(argv + [str(t / 'step.sh')], env=env, capture_output=True, text=True, timeout=60)
        if r.returncode:
            raise AssertionError(f'{shell}: exit {r.returncode}: {r.stderr}')
        log = (t / 'app_storage.log').read_text() if (t / 'app_storage.log').exists() else ''
        mark = (t / 'dexopt.done').read_text().strip() if (t / 'dexopt.done').exists() else None
        return (t / 'events').read_text().splitlines(), log, mark


class DexoptWaitsForPackageManager(unittest.TestCase):
    def test_sh_n(self):
        for shell in SHELLS:
            argv = [shell, 'sh'] if shell == 'busybox' else [shell]
            with self.subTest(shell=shell):
                for code in (BODY, STEP):
                    r = subprocess.run(argv + ['-n'], input=code, capture_output=True, text=True)
                    self.assertEqual((r.returncode, r.stderr), (0, ''))

    def test_empty_list_writes_no_mark(self):
        for shell in SHELLS:
            with self.subTest(shell=shell):
                ev, log, mark = run(shell, empty=999)
                self.assertIsNone(mark)
                self.assertEqual(ev.count('sleep 10'), 30)
                self.assertFalse([e for e in ev if e.startswith(('compile', 'note'))])
                self.assertIn('dexopt: the package manager gave no apps in 5 minutes, next start tries again', log)
                self.assertNotIn('dexopt: done', log)

    def test_list_writes_mark(self):
        for shell in SHELLS:
            with self.subTest(shell=shell):
                ev, log, mark = run(shell)
                self.assertEqual(mark, f'{KEY} full2')
                self.assertEqual(ev.count('sleep 10'), 0)
                self.assertEqual([e for e in ev if e.startswith('compile')],
                                 [f'compile package compile -m speed com.{p}' for p in 'abc'])
                # The notification behaviour stays: progress first, the done note last.
                notes = [e for e in ev if e.startswith('note')]
                self.assertEqual(notes, ['note Optimizing apps for this system', 'note Apps optimized ✓'])
                self.assertIn('dexopt: compiling all 3 apps fully for this framework', log)
                self.assertIn('dexopt: done (3 of 3 compiled)', log)

    def test_late_package_manager(self):
        # The package manager answers on the fourth try: three waits, then the full run.
        for shell in SHELLS:
            with self.subTest(shell=shell):
                ev, log, mark = run(shell, empty=3)
                self.assertEqual(ev.count('sleep 10'), 3)
                self.assertEqual(mark, f'{KEY} full2')
                self.assertEqual(len([e for e in ev if e.startswith('compile')]), 3)

    def test_nothing_compiled_writes_no_mark(self):
        for shell in SHELLS:
            with self.subTest(shell=shell):
                ev, log, mark = run(shell, fail='1')
                self.assertIsNone(mark)
                self.assertEqual(len([e for e in ev if e.startswith('compile')]), 3)
                self.assertIn('dexopt: none of the 3 apps compiled, next start tries again', log)

    def test_current_mark_skips(self):
        for shell in SHELLS:
            with self.subTest(shell=shell):
                ev, log, mark = run(shell, done=f'{KEY} full2')
                self.assertEqual(ev, [])
                self.assertEqual(log, '')
                self.assertEqual(mark, f'{KEY} full2')

    def test_earlier_mark_compiles_once_more(self):
        # A mark from before the fix (md5 only) may come from a run with an empty list: compiled again.
        for shell in SHELLS:
            with self.subTest(shell=shell):
                ev, log, mark = run(shell, done=KEY)
                self.assertEqual(mark, f'{KEY} full2')
                self.assertEqual(len([e for e in ev if e.startswith('compile')]), 3)


if __name__ == '__main__':
    unittest.main()
