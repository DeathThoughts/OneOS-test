#!/usr/bin/env python3
"""The Light performance profile (oneos_switch.sh, ONEOS_GUEST_LIGHT_PERF=1).

One UI's own Light profile, read on the owner's S23 SM-S911B (2026-12-13),
Standard to Light: scaling_max_freq of policy0 2016000 -> 1900800, policy3
2803200 -> 2457600, policy7 3360000 -> 2726400 kHz, the GPU 719 -> 550 MHz. A
session stops One UI's SSRM, which applies it, so the switch sets the same
ceilings itself: per-mille of each policy's cpuinfo_max_freq by its place in
policy order (the first 943, the last 812, any between 877; the GPU 765),
each down to the highest step at or under it.

These tests run oneos_light_ceil against a fake sysfs tree, the heat cap's loop
and the heat-cap-off path with the profile on and off, the Qualcomm GPU floor
(skipped with it), the performance worker (kept under it) and the return (the
full clock back). The frequency lists are representative of the S23's; the
ceilings asserted are the values One UI's Light set there.
"""
import os
import subprocess
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
SWITCH = (ROOT / 'switcher/assets/oneos_switch.sh').read_text()
RETURN = (ROOT / 'switcher/assets/return_to_oneui.sh').read_text()
FOLD8 = (ROOT / 'switcher/assets/fold8_coloros.sh').read_text()


def between(text, start, end, keep_start=True):
    a = text.index(start)
    b = text.index(end, a + len(start))
    return text[a if keep_start else a + len(start):b]


LIGHT_BLOCK = between(SWITCH, '# Light performance profile (ONEOS_GUEST_LIGHT_PERF=1, Advanced: Light\n',
                      '\n# Samsung CPU/GPU votes survive the host framework')
APPLY_BLOCK = between(SWITCH, '# Light performance profile with the heat cap off',
                      '\n# Guest boost (S23 SM-S911B')
FLOOR_BLOCK = between(SWITCH, '    QG=/sys/class/kgsl/kgsl-3d0\n',
                      '    if [ "$(cat /sys/devices/system/cpu/present 2>/dev/null)" = 0-9 ]; then')
RETURN_BLOCK = between(RETURN, '# The Light performance profile (oneos_switch.sh, light_perf.active) the same',
                       'rm -f $S/heat_cap.level')
HEAT_START = '    $BB sh -c "\n    : oneos_heat_cap\n'
HEAT_END = '\n" </dev/null >/dev/null 2>&1 &\n    [ $HEAT_CAP = 1 ] && '
FOLD8_FUNCTIONS = between(FOLD8, "# Samsung's userspace votes", 'case "$1" in')

# The S23 SM-S911B (Snapdragon 8 Gen 2): cpuinfo_max_freq, scaling_available_frequencies (kHz).
S23 = {
    'policy0': (2016000, '307200 441600 556800 672000 787200 902400 1017600 1132800 1248000 1363200 '
                         '1478400 1593600 1708800 1785600 1900800 2016000'),
    'policy3': (2803200, '499200 614400 729600 844800 960000 1075200 1190400 1305600 1420800 1555200 '
                         '1670400 1785600 1900800 2016000 2131200 2246400 2361600 2457600 2572800 2649600 '
                         '2745600 2803200'),
    'policy7': (3360000, '595200 729600 864000 998400 1132800 1248000 1363200 1478400 1593600 1708800 '
                         '1843200 1977600 2092800 2227200 2342400 2476800 2592000 2726400 2803200 2918400 '
                         '3014400 3110400 3187200 3283200 3360000'),
}
S23_GPU_HZ = '719000000 680000000 615000000 550000000 475000000 401000000 348000000 295000000 220000000 124800000'
S23_LIGHT = {'policy0': '1900800', 'policy3': '2457600', 'policy7': '2726400'}


class Tree:
    """A fake /sys (and a stage) in a temp dir."""

    def __init__(self, test, policies=S23, gpu_hz=S23_GPU_HZ):
        self.temp = tempfile.TemporaryDirectory(prefix='oneos-light-')
        test.addCleanup(self.temp.cleanup)
        self.r = Path(self.temp.name)
        self.stage = self.r / 'stage'
        (self.stage / 'data').mkdir(parents=True)
        self.cpufreq = self.r / 'sys/devices/system/cpu/cpufreq'
        for name, (hw, avail) in policies.items():
            d = self.cpufreq / name
            d.mkdir(parents=True)
            (d / 'cpuinfo_max_freq').write_text(f'{hw}\n')
            (d / 'scaling_max_freq').write_text(f'{hw}\n')
            if avail is not None:
                (d / 'scaling_available_frequencies').write_text(avail + ' \n')
        kgsl = self.r / 'sys/class/kgsl/kgsl-3d0'
        (kgsl / 'devfreq').mkdir(parents=True)
        if gpu_hz is not None:
            (kgsl / 'gpu_available_frequencies').write_text(gpu_hz + '\n')
        gpu = self.r / 'sys/kernel/gpu'
        gpu.mkdir(parents=True)
        (gpu / 'gpu_max_clock').write_text('719\n')
        cfl = self.r / 'sys/devices/system/cpu/cpufreq_limit'
        cfl.mkdir(parents=True)
        (cfl / 'cpufreq_max_limit').write_text('-1\n')

    def sys(self, text):
        return text.replace('/sys/', str(self.r) + '/sys/')

    def freq(self, name):
        return (self.cpufreq / name / 'scaling_max_freq').read_text().strip()

    def gpu(self):
        return (self.r / 'sys/kernel/gpu/gpu_max_clock').read_text().strip()


def sh(script, env=None, shell='dash'):
    done = subprocess.run([shell, '-c', script], capture_output=True, text=True, timeout=60,
                          env={**{k: v for k, v in os.environ.items() if not k.startswith('ONEOS_')}, **(env or {})})
    return done


class LightCeilTest(unittest.TestCase):
    def ceil(self, tree):
        fn = between(SWITCH, 'oneos_light_ceil() {\n', '\nLIGHT_PERF=0;')
        done = sh(fn + f'\noneos_light_ceil {tree.cpufreq} {tree.r}/sys/class/kgsl/kgsl-3d0 '
                       f'{tree.r}/sys/kernel/gpu/gpu_freq_table\n')
        self.assertEqual(0, done.returncode, done.stderr)
        return dict(l.split() for l in done.stdout.splitlines())

    def test_s23_gives_one_uis_light_values(self):
        self.assertEqual({**S23_LIGHT, 'gpu': '550'}, self.ceil(Tree(self)))

    def test_one_policy_takes_the_last_ones_812(self):
        out = self.ceil(Tree(self, {'policy0': (2000000, None)}, gpu_hz=None))
        self.assertEqual({'policy0': '1624000'}, out)

    def test_two_policies_943_and_812(self):
        out = self.ceil(Tree(self, {'policy0': (2000000, None), 'policy4': (3000000, None)}, gpu_hz=None))
        self.assertEqual({'policy0': '1886000', 'policy4': '2436000'}, out)

    def test_policy_order_is_numeric(self):
        # policy10 sorts before policy2 as text; it is the last (highest) policy.
        out = self.ceil(Tree(self, {'policy0': (2000000, None), 'policy2': (2000000, None),
                                    'policy10': (2000000, None)}, gpu_hz=None))
        self.assertEqual({'policy0': '1886000', 'policy2': '1754000', 'policy10': '1624000'}, out)

    def test_an_unreadable_list_takes_the_computed_value(self):
        policies = dict(S23)
        policies['policy3'] = (2803200, None)
        out = self.ceil(Tree(self, policies))
        self.assertEqual('2458406', out['policy3'])  # 2803200 * 877 / 1000, not snapped
        self.assertEqual('1900800', out['policy0'])

    def test_samsungs_gpu_table_without_kgsl(self):
        tree = Tree(self, gpu_hz=None)
        (tree.r / 'sys/kernel/gpu/gpu_freq_table').write_text('1000 900 800 700 600 500\n')
        self.assertEqual('700', self.ceil(tree)['gpu'])  # 765 of 1000 -> the 700 step

    def test_32_bit_shell_arithmetic_is_not_used(self):
        # mksh's arithmetic is 32-bit; 3360000 * 812 is past it: the product is awk's.
        fn = between(SWITCH, 'oneos_light_ceil() {\n', '\nLIGHT_PERF=0;')
        self.assertNotIn('$((lc_hw *', fn)


class SessionStartTest(unittest.TestCase):
    """The switch's Light block and its heat-cap-off application."""

    def run_switch(self, tree, env, heat_cap='0', low_power='0'):
        script = ('STAGE=' + str(tree.stage) + '\n' + tree.sys(LIGHT_BLOCK) + '\n'
                  + f'HEAT_CAP={heat_cap}\nHOST_LOW_POWER={low_power}\n' + tree.sys(APPLY_BLOCK))
        done = sh(script, env)
        self.assertEqual(0, done.returncode, done.stderr)
        return done.stdout

    def test_unset_writes_nothing(self):
        tree = Tree(self)
        out = self.run_switch(tree, {})
        self.assertEqual('', out)
        for name, (hw, _) in S23.items():
            self.assertEqual(str(hw), tree.freq(name))
        self.assertEqual('719', tree.gpu())
        self.assertEqual([], sorted(p.name for p in tree.stage.iterdir() if p.is_file()))

    def test_zero_writes_nothing(self):
        tree = Tree(self)
        self.run_switch(tree, {'ONEOS_GUEST_LIGHT_PERF': '0'})
        self.assertEqual('2016000', tree.freq('policy0'))
        self.assertFalse((tree.stage / 'light_perf.active').exists())

    def test_heat_cap_off_applies_the_ceilings_once(self):
        tree = Tree(self)
        out = self.run_switch(tree, {'ONEOS_GUEST_LIGHT_PERF': '1'})
        for name, want in S23_LIGHT.items():
            self.assertEqual(want, tree.freq(name))
        self.assertEqual('550', tree.gpu())
        self.assertEqual('719', (tree.stage / 'gpu_max_clock.before').read_text().strip())
        self.assertTrue((tree.stage / 'light_perf.active').exists())
        self.assertIn('policy0 1900800', (tree.stage / 'light_perf.ceil').read_text())
        self.assertIn('gpu 550', (tree.stage / 'light_perf.ceil').read_text())
        self.assertIn('policy7=2726400/3360000', out)

    def test_heat_cap_off_keeps_power_savings_gpu_vote(self):
        tree = Tree(self)
        self.run_switch(tree, {'ONEOS_GUEST_LIGHT_PERF': '1'}, low_power='1')
        self.assertEqual('1900800', tree.freq('policy0'))
        self.assertEqual('719', tree.gpu())

    def test_heat_cap_on_leaves_the_writes_to_the_heat_cap(self):
        tree = Tree(self)
        out = self.run_switch(tree, {'ONEOS_GUEST_LIGHT_PERF': '1'}, heat_cap='1')
        self.assertEqual('2016000', tree.freq('policy0'))
        self.assertTrue((tree.stage / 'light_perf.active').exists())
        self.assertIn("the heat cap's full clock", out)

    def test_a_stale_marker_from_an_earlier_session_goes(self):
        tree = Tree(self)
        (tree.stage / 'light_perf.ceil').write_text('policy0 1\n')
        (tree.stage / 'light_perf.active').write_text('')
        self.run_switch(tree, {}, heat_cap='1')
        self.assertFalse((tree.stage / 'light_perf.ceil').exists())
        self.assertFalse((tree.stage / 'light_perf.active').exists())

    def test_knob_is_validated(self):
        self.assertIn('case "${ONEOS_GUEST_LIGHT_PERF:-0}" in 0|1) ;; *) refuse "ONEOS_GUEST_LIGHT_PERF=', SWITCH)


class GpuFloorTest(unittest.TestCase):
    def run_floor(self, env):
        tree = Tree(self)
        df = tree.r / 'sys/class/kgsl/kgsl-3d0/devfreq'
        (df / 'available_frequencies').write_text(S23_GPU_HZ + '\n')
        (df / 'min_freq').write_text('124800000\n')
        script = f'''STAGE={tree.stage}
ep_trim() {{ printf '%s' "$1" | sed 's/[[:space:]]*$//'; }}
ep_apply() {{ echo "$2" > "$1"; }}
''' + tree.sys(FLOOR_BLOCK)
        done = sh(script, env)
        self.assertEqual(0, done.returncode, done.stderr)
        return done.stdout, (df / 'min_freq').read_text().strip(), (tree.stage / 'qti_gpu_floor').exists()

    def test_the_floor_is_skipped_with_light(self):
        out, mf, marker = self.run_floor({'ONEOS_GUEST_LIGHT_PERF': '1'})
        self.assertEqual('124800000', mf)
        self.assertFalse(marker, 'no qti_gpu_floor: the steady script does not write it again either')
        self.assertIn('Qualcomm GPU floor: skipped, the Light performance profile', out)

    def test_the_floor_stays_without_light(self):
        out, mf, marker = self.run_floor({})
        self.assertEqual('550000000', mf)
        self.assertTrue(marker)


class HeatCapLoopTest(unittest.TestCase):
    """The heat cap's loop with the profile on: the full clock is its ceilings, levels at most them."""

    def run_loop(self, tree, skins, light=True, low_power='0'):
        ceil, gpu = ('policy0=1900800 policy3=2457600 policy7=2726400', '550') if light else ('', '0')
        (tree.stage / 'guest_mntns').write_text('1\n')
        for n, s in enumerate(skins, 1):
            (tree.r / f'round{n}').write_text(f"printf '%s' '{s}' > {tree.stage}/skin\n")
        a = SWITCH.index(HEAT_START) + len('    $BB sh -c "')
        b = SWITCH.index(HEAT_END, a)
        render = subprocess.run(
            ['sh', '-c', 'printf "%s" "' + SWITCH[a:b] + '"'],
            env={**os.environ, 'BB': 'busybox', 'STAGE': str(tree.stage), 'HEAT_CAP': '1', 'HEAT_CAP_CPU': '0',
                 'GUEST_THERMAL_MAP': '0', 'HOST_LOW_POWER': low_power, 'LIGHT_PERF': '1' if light else '0',
                 'LIGHT_CEIL': ceil, 'LIGHT_GPU': gpu, 'LIGHT_TAG': ', light profile' if light else ''},
            capture_output=True, text=True)
        self.assertEqual(0, render.returncode, render.stderr)
        stubs = f'''
pidof() {{ echo 1234; }}
timeout() {{
    s=$(cat {tree.stage}/skin 2>/dev/null)
    echo 'Current temperatures from HAL:'
    [ -n "$s" ] && echo "	Temperature{{mValue=$s, mType=3, mName=SKIN, mStatus=0}}"
    echo 'Current cooling devices from HAL:'
}}
n=1
sleep() {{
    echo "$(cat {tree.stage}/heat_cap.level) $(cat {tree.cpufreq}/policy*/scaling_max_freq | tr '\\n' ' ')$(cat {tree.r}/sys/kernel/gpu/gpu_max_clock)" >> {tree.stage}/trace
    n=$((n + 1))
    if [ -f {tree.r}/round$n ]; then . {tree.r}/round$n; else : > {tree.stage}/data/oneos_rec_stop; fi
}}
. {tree.r}/round1
'''
        done = subprocess.run(['sh', '-c', stubs + tree.sys(render.stdout)], capture_output=True, text=True,
                              timeout=60)
        self.assertEqual(0, done.returncode, done.stderr)
        return (tree.stage / 'trace').read_text().splitlines(), (tree.stage / 'heat_cap.log').read_text()

    def test_light_from_the_start_capped_and_back_to_light(self):
        tree = Tree(self)
        trace, log = self.run_loop(tree, ['40', '45.5', '46.6', '42', '42', '42', '40', '40', '40'])
        # Level 0 is the Light ceilings, from before the first reading.
        self.assertEqual('0 1900800 2457600 2726400 550', trace[0])
        # Level 1: 80% of the top clock (under every Light ceiling); the GPU 80% of 719 is over 550, so 550.
        self.assertEqual('1 1612800 2242560 2688000 550', trace[1])
        # Level 2: 65%; the GPU's 467 MHz goes to the 401 step.
        self.assertEqual('2 1310400 1822080 2184000 401', trace[2])
        # Back at level 0: the Light ceilings, not the full clock.
        self.assertEqual('0 1900800 2457600 2726400 550', trace[-1])
        self.assertIn('light profile at the start: policy0=1900800/2016000 policy3=2457600/2803200 '
                      'policy7=2726400/3360000 gpu=550/719', log)
        self.assertIn('# light profile (ONEOS_GUEST_LIGHT_PERF=1)', log)
        self.assertIn(': 80%, light profile:', log)
        self.assertIn('level 2 to 0: full clock, light profile: policy0=1900800/2016000', log)
        self.assertIn('skin 40 C: no cap', log)

    def test_without_light_the_full_clock_stays_full(self):
        tree = Tree(self)
        trace, log = self.run_loop(tree, ['40', '45.5', '42', '42', '42'], light=False)
        self.assertEqual('0 2016000 2803200 3360000 719', trace[0])
        self.assertEqual('0 2016000 2803200 3360000 719', trace[-1])
        self.assertNotIn('light', log)

    def test_a_lower_cap_left_by_one_ui_is_lifted_to_the_light_ceilings(self):
        tree = Tree(self)
        (tree.cpufreq / 'policy7' / 'scaling_max_freq').write_text('1555200\n')
        # The start writes the ceilings at once; the first reading then finds no cap.
        trace, log = self.run_loop(tree, ['40'])
        self.assertEqual('0 1900800 2457600 2726400 550', trace[0])


class PerformanceWorkerTest(unittest.TestCase):
    """fold8_coloros.sh's worker (heat cap off) keeps under light_perf.ceil."""

    def run_worker(self, light):
        tree = Tree(self)
        (tree.r / 'sys/kernel/gpu/gpu_tmu').write_text('35000\n')
        (tree.r / 'sys/devices/system/cpu/cpufreq_limit/cpufreq_max_limit').write_text('1267200\n')
        (tree.r / 'sys/kernel/gpu/gpu_max_clock').write_text('220\n')
        (tree.r / 'boot').write_text('test-boot\n')
        if light:
            (tree.stage / 'light_perf.ceil').write_text(
                'policy0 1900800\npolicy3 2457600\npolicy7 2726400\ngpu 550\n')
        source = FOLD8_FUNCTIONS.replace('/proc/sys/kernel/random/boot_id', str(tree.r / 'boot'))
        script = f'STAGE={tree.stage}\nBB=/bin/false\nset -eu\n' + tree.sys(source) + '''
selected() { return 0; }
plain_tree() { [ ! -L "$1" ]; }
fail() { echo "$*" >&2; exit 3; }
perf_snapshot live
perf_guest() { echo 123; }
timeout() { echo 'Current temperatures from HAL:'; echo 'Temperature{mValue=35.0, mType=3, mName=SKIN, mStatus=0}'; echo 'Current cooling devices'; }
sleep() { for p in ''' + str(tree.cpufreq) + '''/policy*; do cat $p/scaling_max_freq; done > "$STAGE/seen"; cat ''' + str(tree.r) + '''/sys/kernel/gpu/gpu_max_clock >> "$STAGE/seen"; touch "$PSTATE/stop"; }
perf_worker
'''
        done = sh(script, shell='sh')
        self.assertEqual(0, done.returncode, done.stdout + done.stderr)
        return (tree.stage / 'seen').read_text().split()

    def test_the_worker_stays_under_the_light_ceilings(self):
        self.assertEqual(['1900800', '2457600', '2726400', '550'], self.run_worker(light=True))

    def test_the_worker_without_light_gives_the_full_clock(self):
        self.assertEqual(['2016000', '2803200', '3360000', '719'], self.run_worker(light=False))


class ReturnTest(unittest.TestCase):
    def run_return(self, tree):
        (tree.stage / 'fold8_coloros.sh').write_text('[ "$1" = gpu-top ] && echo 719\n')
        script = f'S={tree.stage}\n' + tree.sys(RETURN_BLOCK).replace('/system/bin/sh ', 'sh ')
        done = sh(script)
        self.assertEqual(0, done.returncode, done.stderr)
        return done.stdout

    def light_tree(self):
        tree = Tree(self)
        for name, v in S23_LIGHT.items():
            (tree.cpufreq / name / 'scaling_max_freq').write_text(v + '\n')
        (tree.r / 'sys/kernel/gpu/gpu_max_clock').write_text('550\n')
        (tree.stage / 'gpu_max_clock.before').write_text('719\n')
        (tree.stage / 'light_perf.ceil').write_text('policy0 1900800\n')
        return tree

    def test_light_perf_active_gives_the_full_clock_back(self):
        tree = self.light_tree()
        (tree.stage / 'light_perf.active').write_text('')
        out = self.run_return(tree)
        for name, (hw, _) in S23.items():
            self.assertEqual(str(hw), tree.freq(name))
        self.assertEqual('719', tree.gpu())
        for f in ('light_perf.active', 'light_perf.ceil', 'gpu_max_clock.before'):
            self.assertFalse((tree.stage / f).exists(), f)
        self.assertIn('Light performance profile: ended, CPU policies and GPU at full clock:', out)

    def test_with_the_heat_cap_the_line_says_both(self):
        tree = self.light_tree()
        (tree.stage / 'light_perf.active').write_text('')
        (tree.stage / 'heat_cap.active').write_text('')
        out = self.run_return(tree)
        self.assertEqual('3360000', tree.freq('policy7'))
        self.assertFalse((tree.stage / 'heat_cap.active').exists())
        self.assertIn('Heat cap: stopped, light profile ended, CPU policies and GPU at full clock:', out)

    def test_no_marker_writes_nothing(self):
        tree = self.light_tree()
        out = self.run_return(tree)
        self.assertEqual('1900800', tree.freq('policy0'))
        self.assertEqual('550', tree.gpu())
        self.assertEqual('', out)


class KnobReachesTheScriptsTest(unittest.TestCase):
    def test_root_script_forwards_it(self):
        root = (ROOT / 'app-android/app/src/full/assets/root/oneos_root.sh').read_text()
        env_keys = next(l for l in root.splitlines() if l.startswith('ENV_KEYS='))
        self.assertIn(' ONEOS_GUEST_LIGHT_PERF ', env_keys)
        self.assertIn('-e "s/^ONEOS_GUEST_LIGHT_PERF=.*/ONEOS_GUEST_LIGHT_PERF=$lightperf/"', root)


if __name__ == '__main__':
    unittest.main()
