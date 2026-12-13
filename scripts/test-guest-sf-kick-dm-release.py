#!/usr/bin/env python3
"""/data/oneos_sf_kick.sh (guest_start.sh) hands an adaptive panel back to DisplayManager.

Galaxy S23 LineageOS 24 (owner, 12-13): /data/oneos_adaptive and /data/oneos_dm_refresh both there,
and SurfaceFlinger still at physical [120, 120], render [96, 120] all session: the fork's kick never
carried upstream 0.5.56's release of the pin. The S23's panel has 120, 96 and 60 Hz modes and no LFD.
Runs the real kick script on that panel's dump with dumpsys and service call stubbed.
"""
import os
from pathlib import Path
import subprocess
import tempfile
import unittest

ROOT = Path(__file__).resolve().parents[1]
START_SH = (ROOT / 'switcher/assets/guest_start.sh').read_text()
KICK = START_SH.split("cat > /data/oneos_sf_kick.sh <<'SFKICK'\n", 1)[1].split('\nSFKICK\n', 1)[0] + '\n'

DUMP = '''Display 4619827259835644672
    activeMode={id=0, hwcId=0, resolution=1080x2340, vsyncRate=120.00 Hz, dpi=425.00x425.00, group=0}
    {id=0, hwcId=0, resolution=1080x2340, vsyncRate=120.00 Hz, dpi=425.00x425.00, group=0, vrrConfig=N/A}
    {id=1, hwcId=1, resolution=1080x2340, vsyncRate=96.00 Hz, dpi=425.00x425.00, group=0, vrrConfig=N/A}
    {id=2, hwcId=2, resolution=1080x2340, vsyncRate=60.00 Hz, dpi=425.00x425.00, group=0, vrrConfig=N/A}
'''
IDS = 'Display 4619827259835644672 (HWC display 0): port=0 pnpId=SDC\n'


class DmRelease(unittest.TestCase):
    def run_kick(self, flags, oplus=False):
        with tempfile.TemporaryDirectory() as d:
            d = Path(d)
            (d / 'dump').write_text(DUMP)
            (d / 'ids').write_text(IDS)
            for f in flags:
                (d / f).write_text('')
            body = KICK.replace('/data/oneos_', f'{d}/oneos_')
            if oplus:
                (d / 'oplus-services.jar').write_text('')
            body = body.replace('/system/framework/oplus-services.jar', str(d / 'oplus-services.jar'))
            prelude = f'''
dumpsys() {{ if [ "$2" = --display-id ]; then cat "{d}/ids"; else cat "{d}/dump"; fi; }}
service() {{ shift 2; echo "$*" >> "{d}/calls"; echo "Result: Parcel(00000000    '....')"; }}
timeout() {{ shift; "$@"; }}
sleep() {{ :; }}
'''
            r = subprocess.run(['sh', '-c', prelude + body], capture_output=True, text=True, timeout=30)
            self.assertEqual(r.returncode, 0, r.stderr)
            calls = (d / 'calls').read_text().split('\n')[:-1] if (d / 'calls').exists() else []
            return r.stdout, calls

    def test_adaptive_dm_panel_is_released(self):
        out, calls = self.run_kick(['oneos_adaptive', 'oneos_dm_refresh'])
        self.assertEqual(calls[0], '1035 i32 1 i64 4619827259835644672 f 96 f 96')
        self.assertEqual(calls[1], '1035 i32 0 i64 4619827259835644672 f 96 f 120')
        self.assertEqual(calls[2], '1035 i32 2147483647 i64 4619827259835644672 f 96 f 120')
        self.assertEqual(len(calls), 3)
        self.assertIn('pin released to DisplayManager (panel 96-120 Hz)', out)

    def test_adaptive_without_dm_refresh_stays_pinned(self):
        out, calls = self.run_kick(['oneos_adaptive'])
        self.assertEqual(len(calls), 2)
        self.assertNotIn('released', out)
        self.assertIn('rendering 96-120', out)

    def test_not_adaptive_is_pinned_at_the_top(self):
        out, calls = self.run_kick(['oneos_dm_refresh'])
        self.assertEqual(calls[-1], '1035 i32 0 i64 4619827259835644672 f 120 f 120')
        self.assertEqual(len(calls), 2)
        self.assertNotIn('released', out)

    def test_coloros_keeps_its_own_handoff(self):
        out, calls = self.run_kick(['oneos_adaptive', 'oneos_dm_refresh'], oplus=True)
        self.assertNotIn('released to DisplayManager', out)
        self.assertIn('pin released:', out)


if __name__ == '__main__':
    unittest.main()
