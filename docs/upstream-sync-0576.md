# Upstream sync: OneOS 0.5.72 to 0.5.76 (fork 0.5.76-fork.1)

Upstream fahadalijaved/OneOS 0.5.72 (4f35567c), 0.5.73 (e9014259), 0.5.74
(33a16182), 0.5.75 (6a34fb33) and 0.5.76 (02627f8e) were merged into `debug`
(base 18314ffb) one at a time, one merge commit each. The fork had already
merged 0.5.71 (32c75dcd).

**Nothing here was tried on a phone.** The merges were read, checked with the
loss audit below, tested with the repository's host tests and syntax checks,
and built (fullDebug and probeDebug). Everything that touches the guest's boot
path, biometrics or the root script's writes still needs a phone test from
`debug`.

## Commits

| Commit | What |
| --- | --- |
| ea190bd8 | Merge upstream OneOS 0.5.72 |
| 5afbfd29 | Merge upstream OneOS 0.5.73 |
| 5e0dfeb9 | Merge upstream OneOS 0.5.74 |
| 251b6a96 | Merge upstream OneOS 0.5.75 |
| f9a82705 | Merge upstream OneOS 0.5.76 |
| 5774be9c | guest_prepare: compile only once the package manager lists the apps |
| 4611e532 | Bump to 0.5.76-fork.1 (versionCode 220, app and in-guest app) |
| df584b09 | Update tests left stale by the 0.5.74 and 0.5.75 merges |
| (this)   | This report |

## How the loss audit worked

After each merge, a scratch script (not in the repository) took every file
upstream changed between the previous and the new version and checked:

- every non-blank line upstream added is in the merged file;
- every line the fork had at the merge's first parent, and upstream did not
  delete, is still there.

`remote.txt` was compared by hash. Every missing line was either restored or
is listed below with its reason. A last run over the whole range
(32c75dcd..02627f8e against `debug` and the result) left 81 upstream lines and
12 fork lines missing, all of them accounted for under "Lines deliberately not
taken".

## 0.5.72: brightness slider on the Galaxy A phones, fingerprint fixes

What came in, besides the conflicts: the 0.5.72 brightness and fingerprint
changes, the hyper-hk r9 and lineage r23 sets, and x9u-in-1105-a16 r14.

Conflicts (9 files):

- `switcher/assets/guest_prepare.sh`, the guest biometrics and HIDL
  fingerprint check (**biometrics**). The fork's comment on the owner's
  Galaxy S23 (AIDL HAL) is kept. Upstream's `guest_fp_own_hidl` group-90 path
  is taken whole after it. On HIDL phones it:
  - creates `/data/vendor/biometrics/fp/User_90`, copying owner, mode and
    SELinux label from `User_0` and refusing symlinks;
  - writes the `oneos_guest_fp_hidl` flag;
  - drops the guest's `settings_fingerprint*.xml`.

  `oneos_root.sh` (upstream's, auto-merged) wipes `User_90` on return. It
  touches no One UI credential, and `User_0` is only read for its owner, mode
  and label.
- `app-android/app/build.gradle.kts`: x9u-in-1105-sultra stays on the fork's
  r2 overlays, and hyper-hk r9 and lineage r23 come in. The fork's
  hyper-popsicle, hyper-madrid, lineage-dm1q, twinity-s23 and pyb110-s23 rows
  are kept.
- `PackageSets.kt`: x9u-in-1105-sultra keeps the fork's r2. x9u-in-1105-a16
  takes upstream's r14 with the fork's wave-file filter.
- `x9u-in-1105-sultra.sha256` and `.guards.txt` (packages and test
  resources): the fork's r7 pins are kept exactly.
- `remote.txt` and `sizes.txt`: rebuilt with
  `scripts/sync-upstream-catalog.py`.

## 0.5.73: HyperOS on the S22s, NFC, fingerprint circle on the A34 and S23 FE, heat limiter watches the battery

The fork had already ported part of 0.5.73 by hand in 3c2f8083 (PR #96): the
HyperOS torch, display config, epoll shim and NFC fixes. Each is kept once, in
the fork's form.

What came in: the new hyper-hk-a16 set (HyperOS 4 Global on the S22s on
One UI 8), x9u-in-1105-a16 r16, and the rest of 0.5.73. From `oneos_root.sh`
(auto-merged; **the root script**), hyper-hk-a16 joined `a17_on_a16_set`,
`set_files` and `set_image`. From `return_to_oneui.sh`, the
host_lhbm_owner and host_green_owner restore came in.

Conflicts (11 files):

- `guest_prepare.sh`:
  - The HyperOS torch block stays the fork's port. Its gate reads the
    resolved `$GUEST_SYSTEM_EXT`.
  - The local-HBM marker clean-up takes upstream's `oneos_fp_green` removal.
    Upstream's `FF=` line is not repeated, because the fork defines `FF`
    earlier in the same function.
- `oneos_switch.sh`, the heat cap (**safety**). The fork's Curve B loop is
  kept, and upstream's change is fitted into it:
  - `SKIN*` sensor names are matched case-insensitively.
  - Owner's decision (2026-12-15, Galaxy S23 ColorOS, battery 49.6 C):
    the heat cap follows SKIN whenever present. The battery is only a
    fallback after a successful HAL report without SKIN, and a missed
    reading after SKIN has been seen never switches to the battery.
    The Z Flip5 report (59.5 C battery, 47.6 C skin, charging at 3 A)
    is no longer caught by the performance cap when SKIN exists; the
    independent thermal and battery protections remain unchanged.

  The fork reads the sensors every tick, so upstream's `sample_therm` gate
  around the battery read is not used.
- `build.gradle.kts`, `PackageSets.kt`, `PackageSetsTest.kt`: sultra stays
  the fork's r2. hyper-hk-a16 and x9u-in-1105-a16 r16 come in.
  `PackageSets.ALL` is the fork's list plus `HYPER_HK_A16`.
- The sultra set files: the fork's pins are kept.
- `remote.txt` and `sizes.txt`: rebuilt with the sync script.

## 0.5.74: QR scanners in ColorOS, fingerprint spot on HIDL phones, HyperOS on the A56, MediaTek Galaxy A fixes

What came in (auto-merged):

- `return_to_oneui.sh`: the zygote restart in gate C.
- `oneos_switch.sh`: the perf-stub test reads `oplus-services.jar`.
- `guest_start.sh`: the audioserver stop and the MediaTek AolExtraService
  disable.
- `make-overlays.sh`: `coloros_sc_brightness_auto`,
  `guest_udfps_hidl_location`, the looper guard and the camera1 package.
- The sets hyper-hk r10 and x9u-in-1105-a16 r18.

Conflicts (12 files):

- `guest_start.sh`, odrefresh (**boot path**). Upstream's `--- before:` line
  is taken, and `--compile` now runs only when a boot image exists
  (otherwise `rc=none`). The fork's rebuilt boot profiles (B1-B3) are kept
  ahead of it. Upstream's `before:` line truncates `/data/odrefresh.log`; in
  the fork it appends (`>>`), so the profile lines the fork writes there
  first are kept.
- `build.gradle.kts`, `PackageSets.kt`, `PackageSetsTest.kt`: n6-f8u stays
  the fork's parity rebuild (r23 overlays) and sultra stays r2. hyper-hk r10
  and x9u-in-1105-a16 r18 come in.
- The n6-f8u and sultra set files: the fork's pins are kept.
- `remote.txt` and `sizes.txt`: rebuilt with the sync script.

## 0.5.75: fingerprint on the F55, S23 FE and S22s, HyperOS on the S23 FE, Chinese and Turkish, community fixes

What came in (auto-merged):

- The fingerprint boost watcher.
- S23 HIDL A2DP through OneOSAudioParam; the fork's `OneOSEdmStub.dex`
  contains it.
- `refresh_rate_mode` for a One UI guest.
- The LHBM handover, only with `LOCAL_HBM`.
- The batched `umount` in `return_to_oneui.sh`.
- The apprecover debloat and the preload quarantine.
- `HYPEROS_A16_PROFILES` with the S23 FE.
- The Chinese and Turkish strings and `docs/contributors.md`.
- x9u-in-1105-a16 r20.

Conflicts (9 files):

- `guest_prepare.sh`: upstream's `mount --make-private` on the Samsung Camera
  and biometric-features overlays is taken. The fork's
  `hyperos_sigperms_into` stays in both layers.
- `guest_runtime.sh`: the fork's timing lines are kept, with upstream's
  audit and SELinux failure messages around them.
- `oneos_root.sh`, `check_files` (**the root script**): upstream's 0.5.75
  scripts that are written at every switch are accepted
  (`oneos_exynos_steady.sh`, `oneos_uxboost.sh`, `oneos_colormode.sh`,
  `oneos_aodfp.sh`, `oneos_aodzone.sh`). The fork's `SystemUI_wave.dex` and
  `OneOSWaveRepack.dex` stay in the pattern.
- `README.md`: the fork's credits are kept, and upstream's link to
  `docs/contributors.md` is added.
- `values-ru/strings.xml`: the fork's own wording is kept in all 3 hunks.
- `build.gradle.kts`, `PackageSets.kt`: x9u-in-1105-a16 r20 with the fork's
  wave-file filter.
- `remote.txt` and `sizes.txt`: rebuilt with the sync script.

**Commits that upstream lists in its history but not in its tree.**
Upstream's 0.5.75 recorded ten community pull-request merges (#442, #450-#452
and others) whose own tree change is empty. Their commits are now ancestors of
the fork, so git treats them as merged, but only what upstream's own 0.5.75
commit took from them is in the tree. Not imported, because upstream's 0.5.76
tree does not have them either:

- 4b53875f, "HyperOS: stand-in for Xiaomi's performance HAL"
  (`OneOSUniperf.java`, a new `OneOSEdmStub.dex`, guest_start.sh and
  return_to_oneui.sh hooks). Nothing named uniperf is in upstream's 0.5.76.
- 563a6dab, 7604e0a3, d7465184, 99286413, a4d0ca2f, 052c5ef0, df6a65cb,
  0cb4eed9 and 2917e08a.
- The S22 waves ab1c8e4b, c243d403 and 5321896e.
- 28a1470d and 7b5b746f (partly), 14145211, Turkish fragments, and the a24
  workflows.

0f67c1f7 (S23 ColorOS A2DP routing) is fully present. 7c7f6e25 has one line
missing. If any of these is wanted, it has to be cherry-picked on purpose and
tested.

## 0.5.76: ColorOS smooth again after updating, wired headphones on MediaTek Galaxies, Galaxy M33 5G

What came in (auto-merged):

- The Galaxy M33 5G profile.
- The MediaTek jack overlay.
- The `fp_boost.sh` refactor (`FPBOOST`).

Conflicts (2 files):

- `guest_prepare.sh`, the in-guest watcher (**boot path**): the fork's
  version is kept. The fork has no dexopt-ui step (its full dexopt step is on
  by default and compiles every app), and it runs no `net_fix.sh` inside the
  guest. Upstream's 0.5.76 rework of dexopt-ui is therefore not taken. Its
  fix is applied to the fork's full step in 5774be9c (below).
- `build.gradle.kts`: the version is left to the bump commit.

## The fork's fix: compile only once the package manager lists the apps (5774be9c)

Upstream 0.5.76 found that its UI-dexopt step ran before the package manager
answered (S23 FE ColorOS, Zeydush R3361; F55, Harsh 12-12). It got an empty
list, wrote its done mark anyway, and ColorOS ran uncompiled. The fork's full
step in `guest_prepare.sh` (the APPLOOP section, `app_storage_loop.sh`) had
the same flaw. It now works like this:

- It asks `pm list packages` up to 30 times, 10 s apart.
- If the list stays empty, it logs that, writes no mark, and the next start
  tries again.
- It counts the successful `cmd package compile` runs. The mark,
  `<framework.jar md5> full2`, is written only when at least one compiled.
- A run where nothing compiled says so in the log and in a last notification,
  "Apps not optimized". This notification is new.
- The progress and done notifications are unchanged.

Because the mark has a new form, every phone runs the step once more after
updating. `compile` skips the apps that are already up to date.

Tests:

- `scripts/test-dexopt-waits-for-package-manager.py` runs the real step under
  dash, busybox sh, mksh and bash. It checks: empty list gives no mark, a list
  gives a mark, a late package manager, nothing compiled, and the current and
  earlier marks. It fails on the old code.
- `test-app-storage-loop-gate.py`: the preset mark now uses the new form.

## Lines deliberately not taken

**Package-set pins of the fork-owned sets.** x9u-in-1105-sultra and n6-f8u
keep the fork's pins. Upstream's revisions of those sets are therefore missing
from:

- `.sha256` and `.guards.txt`, in both packages and test resources;
- six `remote.txt` hashes;
- the r25/r29 `sourceDir` and overlay rows in `PackageSets.kt`,
  `PackageSetsTest.kt` and `build.gradle.kts`.

The list is under "Pending set ports".

**Version lines.** Upstream's `versionCode = 219` and `versionName = "0.5.76"`
are replaced by the fork's 220 and 0.5.76-fork.1.

**`PackageSets.ALL`.** Upstream's `ALL` list is replaced by the fork's list
plus `HYPER_HK_A16`.

**`guest_prepare.sh`:**

- Upstream's HyperOS torch gate line (`[ -e "$ROOTFS/system_ext/...` form).
  The fork's 3c2f8083 port gates on `$GUEST_SYSTEM_EXT` instead.
- Upstream's 0.5.76 dexopt-ui block (`uikey`, `uipkgs`,
  `/data/oneos_dexopt_ui.done`, `ui2`). The fork has no dexopt-ui step; the
  fix is in 5774be9c.
- The fork's own old lines of the full dexopt step, which 5774be9c replaced:
  the single `pm list packages`, the unconditional done mark and the old done
  notification.

**`guest_start.sh`:**

- Upstream's `--- before:` line is present with `>>` instead of `>`.
- The fork's unconditional `"$ODR" --compile` line is now inside upstream's
  boot-image check.

**`oneos_switch.sh`, heat cap:**

- Upstream's `if [ $sample_therm = 1 ]` gate and its indentation. The fork
  reads every tick; the battery fallback is narrowed to HALs without SKIN.
- Upstream's form of the thermalservice `sk=` read. It is in, with the
  case-insensitive regex in the fork's loop.
- The fork's old exact `mName=SKIN` regex, replaced by the case-insensitive
  one.

**`README.md`.** Upstream's shortened credits block (OneLineage, MysticGSI,
Josh Skinner, the CREDITS.md line). The fork's longer credits for the same
people are kept, and upstream's contributors link was added.

**`values-ru/strings.xml`.** Upstream's rewording of five strings; the fork's
wording is kept.

**Already absent before this sync.** Upstream 0.5.63's heat-cap battery
siop/lcd bridge, the policy0 minimum clamp and `sample_therm` were dropped in
the 0.5.71 merge and are still absent; the fork keeps Curve B.

## Pending set ports

These are upstream revisions of fork-owned sets that were not taken. Each
needs the fork's set rebuilt on top of it, new payloads published, and a phone
test.

- **x9u-in-1105-sultra** (the fork's r7 pins, overlays r2):
  - Upstream r26: `services_patched.jar` with
    `patches/guest_seh_touch_refresh.py` (One UI's SEH touch-refresh) and
    `guest_fp_own_hidl` (the guest's own HIDL prints in group 90). Hash
    dd5358683cf2..., guards 6f56f550....
  - Upstream r27 and r28: `guest_seh_touch_refresh`, the panel light circle
    and the white circle. Hash 0ed2a45e..., guards 1b2977a1....
  - Upstream r29: `framework_patched.jar` and `framework_patched_oneui95.jar`
    with `coloros_camera1_package`, which fixes QR scanners on the old camera
    API. Hashes 2b95a323... and f83cdc09..., guards eedf191c....
- **n6-f8u** (the fork's ColorOS parity rebuild, overlays r23):
  - Upstream n6g r25: `framework_patched.jar` with `coloros_camera1_package`.
    Hash cd94fcbe..., guards 90899fed....

## Payloads still to publish

`scripts/sync-upstream-catalog.py` routed the 75 new upstream pins (the new
and updated sets the fork did not touch) to `fork-payloads-v2` in
`remote.txt`. It also recorded them in
`scripts/patch-migration/fork-payloads-v2.json`. They still have to be
published to that release by the migrate workflow
(`migrate-all-patch-payloads.py`) before the APK can download those sets.

## Tests

The baseline is `debug` at 18314ffb. The final run is at 4611e532. Each run
covers every `scripts/test-*.py`, plus `bash -n`, `dash -n` and `mksh -n` on
every shell script in the repository.

| | Baseline (18314ffb) | After the merges (f9a82705) | Final (4611e532, then df584b09) |
| --- | --- | --- | --- |
| Syntax checks (bash, dash, mksh) | 288 pass | 288 pass | 288 pass |
| Tests | 140 pass, 9 fail (149) | 138 pass, 11 fail (149) | 139 pass, 11 fail (150) at 4611e532; 141 pass, 9 fail with df584b09's two test updates |

The new failures after the merges were two stale tests:

- `test-boot-profile.py` cut the boot-profile block of `guest_start.sh` up to
  the old plain `--compile` line, which 0.5.74 moved.
- `test-uninstalled-app-cleanup.py` expected the old preload log line, which
  0.5.75 changed. Upstream's own copy of this test fails the same way at
  0.5.76.

Both were updated in df584b09 and pass. The new
`test-dexopt-waits-for-package-manager.py` passes.

The 9 failures shared by the baseline and the final run are the same tests,
failing with the same assertions:

- test-battery-ram-opt
- test-coloros-appfeature-seed
- test-coloros-services-fod-wake-patch
- test-coloros-vrr-auto-config
- test-coloros-vrr-auto-runtime-patch
- test-exynos-perf-tuning
- test-samcam-oat-readonly
- test-samcam-resolution-lookup
- test-staging-apk

They are stale or environment-dependent tests already failing on `debug`; this
sync did not touch them.

## Build

- `sh scripts/build-guest-manager.sh debug`: built.
- `./gradlew :app:assembleFullDebug :app:assembleProbeDebug`: BUILD
  SUCCESSFUL, including `oneosFiles`, `checkFullDebugStagingApk` and
  `checkProbeDebugApk`.
- `./gradlew :core:model:test` (PackageSetsTest included): BUILD SUCCESSFUL.

The APKs were built, not installed or run.

## What needs a phone

- The guest boot with the merged `guest_start.sh` odrefresh change and the
  0.5.74 audioserver stop.
- The full dexopt step: the log shows "compiling all N apps", then
  "done (k of N compiled)", once per framework.
- The heat cap on a phone whose battery runs hotter than its skin sensor,
  and the battery fallback on a HAL without SKIN (including missed reads).
- On a HIDL fingerprint phone (not the owner's S23, which is AIDL): the
  guest's own prints in group 90, and that One UI's prints and PIN are
  unchanged after the return.
- The return: the zygote restart in gate C, the batched `umount`, and the
  host_lhbm_owner and host_green_owner restore.
