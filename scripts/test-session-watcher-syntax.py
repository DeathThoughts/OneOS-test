#!/usr/bin/env python3
"""Every background `$BB sh -c "..."` script in oneos_switch.sh parses once the host shell expands it.

Galaxy S23 (owner, 12-13): auto_return.log held only `sh: syntax error: unexpected "&&"` after each
session header. A stray `; &&` in the session watcher (0.5.71 merge reconciliation) made the whole
watcher die at once: no Restart guest or Back to One UI from the guest's app, no volume-keys return,
no black-screen return. `bash -n` on oneos_switch.sh cannot see it: the watcher is one quoted string.
Each block is expanded here as the host does (bash, placeholder values) and checked with `dash -n`.
"""
import os
from pathlib import Path
import re
import shutil
import subprocess
import tempfile
import unittest

ROOT = Path(__file__).resolve().parents[1]
SWITCH = ROOT / 'switcher/assets/oneos_switch.sh'
START = re.compile(r'^ *\$BB sh -c "$')
END = re.compile(r'^ *" </dev/null')
VAR = re.compile(r'(?<!\\)\$\{?([A-Za-z_][A-Za-z0-9_]*)')
# Realistic values for the names the blocks compare or count with ($((RETURN_MAX - 10)) and the like).
REAL = {
    'STAGE': '/data/local/tmp/oneos', 'GUEST_OPLUS': '0', 'RETURN_MAX': '600', 'RETURN_BLACK': '150',
    'SESSION_MAX': '0', 'SCHED_TOKEN': '', 'ONEOS_LOGCAT': '1',
}
SHELL = shutil.which('dash') or shutil.which('sh')


def blocks():
    lines = SWITCH.read_text().split('\n')
    found = []
    for i, line in enumerate(lines):
        if START.match(line):
            end = next(j for j in range(i + 1, len(lines)) if END.match(lines[j]))
            found.append((i + 1, '\n'.join(lines[i + 1:end]) + '\n'))
    return found


def sq(s):
    return "'" + s.replace("'", "'\\''") + "'"


def expand(body, tmp):
    names = sorted(set(VAR.findall(body)))
    script = ''.join(f'{n}={sq("/x_" + n)}\n' for n in names)
    script += ''.join(f'{n}={sq(v)}\n' for n, v in REAL.items())
    # The block's only unescaped command substitution is a `[ ... ] && echo` (panel keeper); run in an
    # empty HOME and cwd with a clean environment all the same, so expansion reaches no real path.
    script += f'printf %s "{body}" > {sq(str(tmp / "out.sh"))}\n'
    r = subprocess.run(['bash', '-c', script], cwd=tmp, env={'HOME': str(tmp), 'PATH': os.environ['PATH']},
                       capture_output=True, text=True)
    return r, (tmp / 'out.sh')


@unittest.skipUnless(SHELL, 'neither dash nor sh found')
class WatcherSyntax(unittest.TestCase):
    def test_blocks_found(self):
        # Net watch, diag series, heat cap, boost, local HBM keeper, panel keeper, session watcher.
        self.assertGreaterEqual(len(blocks()), 7)

    def test_expanded_blocks_parse(self):
        for start, body in blocks():
            with self.subTest(line=start), tempfile.TemporaryDirectory() as d:
                r, out = expand(body, Path(d))
                self.assertEqual(r.returncode, 0, f'expanding line {start}: {r.stderr}')
                c = subprocess.run([SHELL, '-n', str(out)], capture_output=True, text=True)
                self.assertEqual(c.returncode, 0, f'{SHELL} -n on the block at line {start}: {c.stderr}')


if __name__ == '__main__':
    unittest.main()
