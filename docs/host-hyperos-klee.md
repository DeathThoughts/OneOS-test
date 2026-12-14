# HyperOS as the host: a feasibility study for the POCO X8 Pro (klee)

Whether OneOS could run on a phone whose main system is HyperOS 3, not One UI.
Read-only study from the owner's OneOS Probe reports of 2026-12-14 (probe app
0.5.71-fork.1, 29 tests, 25 ok; then the phase-1 probe, 42 tests, 38 ok). Nothing was run on the phone beyond that
probe, and no OneOS session has ever been tried on a non-Samsung host. Every
statement about the phone comes from that report or is marked "to verify".
Every statement about OneOS comes from reading the scripts and the app's
model code in this repository.

## Verdict

Technically plausible, and a project the size of the S23 port or larger. The
host's HALs are MediaTek and Xiaomi. The phone's owner will most likely run a
pure Android (AOSP) ROM built for klee as the first guest (AlphaDroid 16 or
Infinity X): it asks for no Xiaomi framework HALs, and a ROM built for klee
should carry the MediaTek pieces the radio and display need (to verify per
ROM). Stock HyperOS for klee is the second choice and needs no bridge either.
What is large is the host side: every script
that stops, guards and restarts the host system was written for One UI, and a
locked bootloader leaves no way to flash back from a mistake. The work is gated
on one more round of read-only probe entries (phase 1), which is done. The next
gate is the phone owner's agreement, then phase 2 (the host-family abstraction
in code, no change on Samsung); nothing on the phone is stopped before that.

**Whose phone this is.** The POCO X8 Pro belongs to a friend of the owner, not
to the owner. Every risk in the Safety section below (a locked bootloader with
no fastboot; recovery only by factory reset or by Mi Flash/EDL with an
authorized account) falls on that friend, who must agree before anything
beyond the read-only probe is run on the phone.

## What was read from the phone

From the first report's `summary.txt`, `props/getprop.txt`, `hal/*.txt`, `display/*`,
`input/proc_bus_input_devices.txt` (taken before the phone's update to
HyperOS 4, see "Phase 1 results"); personal values (serials, IMEI, device ids,
account data) are redacted in the bundle and are not repeated here.

| Fact | Value |
|---|---|
| Phone | POCO X8 Pro, codename `klee`, model 2511FPC34G (`ro.product.vendor.*`) |
| SoC | MediaTek MT6899 (Dimensity 8500-Ultra), `ro.board.platform` and `ro.hardware` = `mt6899` |
| CPU | 8 x Cortex-A725 r0p1; SVE yes, SVE2 yes, SME no, SME2 no, MOPS no, BF16 yes, I8MM yes |
| GPU | Mali (`ro.hardware.vulkan=mali`, `ro.hardware.egl=meow`) |
| System | HyperOS 3, Android 16 (SDK 36), `POCO/klee_global/klee:16/BP2A.250605.031.A3/OS3.0.309.0.WPJMIXM:user/release-keys` |
| Vendor | Android 15 (SDK 35): `ro.vendor.build.fingerprint` is `...klee:15/AP3A.240905.015.A2/OS3.0.309.0.WPJMIXM...`; Treble on, dynamic partitions on, slot `_a` |
| Kernel | 6.6.102-android15-8 |
| Bootloader | locked (`ro.boot.flash.locked=1`), verified boot green |
| Root | a temporary root (the owner's tool) giving KernelSU 3.3.1, su context `u:r:ksu:s0`, SELinux enforcing. A framework restart (soft reboot) keeps it, as the phone's owner reports from routine module use (not a OneOS test); a hard reboot loses it |
| Display | one internal panel, 1268 x 2756, 60/30/90/120 Hz, HWC display 0, no cover screen, not foldable |
| Input | `NVTCapacitiveTouchScreen` (event5), `mtk-pmic-keys`, `uinput-xiaomi`, `awinic_haptic`, jack nodes; handlers include `xiaomitouch` and `perfmgr` |
| Free space | 409 GB on /data (the probe's check wants about 22.1 GB) |

HALs (`hal/services.txt`, `hal/vendor_bin_hw.txt`, `init_svc.txt`): about 40
`vendor.xiaomi` and 32 `vendor.mediatek` entries; AOSP keymint (default and
strongbox on NXP), weaver (NXP), gatekeeper (`ro.hardware.gatekeeper=mitee`,
service `vendor.gatekeeper_mitee`), secureclock, sharedsecret, fingerprint
(`persist.vendor.sys.fp.vendor=goodix_fod` but a `#jiiov` comment in the HAL's
rc: the sensor vendor is not certain, see "Phase 1 results"; `ro.hardware.fp.fod=true`,
init service `mfp-daemon`), face (`mifaced`), power (`mtkpower`), thermal (`mi_thermald`,
`thermald`, `thermal-service.mediatek`), composer3 (init service
`vendor.hwcomposer`), lights, vibrator, health, radio (`mtkfusionrild`, IMS
slots), NFC from NXP and TMS.

### The spoof

A spoof module makes the phone report as "Lenovo TB-9707F" (maker `lenovo`,
brand `POCO`), so the probe's header and its "Not a Samsung phone" findings
read spoofed props. In `getprop.txt` the following are not changed by it and
are what a host detector should use: `ro.product.device` = `klee`,
`ro.product.name` = `klee_global`, `ro.board.platform` / `ro.hardware` /
`ro.boot.hardware` = `mt6899`, `ro.soc.model` = `MT6899`,
`ro.build.fingerprint`, `ro.product.vendor.{device,model,manufacturer}` and
`ro.vendor.build.fingerprint`. The changed ones are `ro.product.model` and
`ro.product.manufacturer` (the two a Samsung-style check would read first).
Profiles.kt already matches on codename plus SoC model, so a klee profile would
not depend on the spoofed props; the brand and "is Samsung" checks (below)
would. Whether the spoof changes anything the guest or the scripts read
(Play Integrity, `ro.product.*` seen by the guest) is to verify.

### The probe's own warnings

- **SME missing.** The probe warns that the system images' linker uses SME.
  The Galaxy S23 (SM8550) has no SME either and runs the same Android 17
  images in OneOS, so this is probably not a blocker. To verify on klee.
- **Screen lock is set.** The warning applies unchanged: OneOS refuses to
  switch with a lock set, and on this phone the reason is stronger (no Download
  Mode, locked bootloader).
- Four tests found nothing: `input.ports`, `input.tsp`, `backlight.sysfs`,
  `storage.stage`. They look for Samsung nodes (`sec_touchscreen` in the
  display port map, `/sys/class/sec/tsp*`, a Samsung backlight path, the OneOS
  stage), so "not present" says the Samsung node does not exist, not that the
  phone has no backlight or touch.

## Phase 1 results (2026-12-14)

From the second OneOS Probe report (probe app 0.5.71-fork.1-probe, build 215,
the 13 phase-1 `host.*` entries, run 2026-12-14). It ran 42 of 42 tests: 38
ok, 4 not present (`input.ports`, `input.tsp`, `backlight.sysfs`,
`storage.stage`, the four Samsung-only entries above). Nothing on the phone
was changed and nothing was run beyond the probe; every value below is a read,
not a trial. The redaction held: serials, `hwid` values, the panel serial and
the ramoops address are `REMOVED` in `cmdline.txt` and none are repeated here.
The entries that needed `ps` options worked: toybox `ps` accepted `-A -w -o`
and the `LABEL`/`NAME`/`ARGS` fields (`process_labels.txt`).

**The phone changed between the two reports.** The first report was HyperOS 3
(Android 16, `OS3.0.309.0.WPJMIXM`, kernel 6.6.102, slot `_a`). The second
shows `ro.build.fingerprint` `...klee:17/CP2A.260605.016/OS4.0.3.0.XPJMIXM`
(Android 17, SDK 37, HyperOS 4), kernel `6.6.118-android15-8`
(`cpu/uname.txt`), slot `_b` (`ro.boot.slot_suffix`), and the vendor still
Android 15 (`ro.vendor.build.version.sdk=35`, `ro.vendor.build.fingerprint`
`...klee:15/AP3A.240905.015.A2/OS4.0.3.0.XPJMI`). So the host was updated
(the active slot flipped), and the vendor gap that "Guest images" 2 describes
for a HyperOS 4 guest, Android 17 over an Android 15 vendor, is the host's own
state today. Values quoted from the first report in this document (OS3.0.309,
6.6.102, slot `_a`) are from before that update.

### Partitions (`host/block_by_name.txt`, `host/mountinfo.txt`)

A/B device. The by-name directory points at `sdc` partitions; the dynamic
partitions are device-mapper devices in `/dev/block/mapper`, and the active
ones are slot `_b`: `system_b`, `system_ext_b`, `product_b`, `vendor_b`,
`odm_b`, `mi_ext_b`, `mi_product_b`, the `*_dlkm_b` set, plus `cust`.
`system` is mounted from `dm-40` (erofs) and several overlays (`/product/*`,
`/system/app`, `/system/framework`) are Xiaomi's `mi_ext`/`mi_product` layered
over the stock partitions (mountinfo). `super` is the physical dynamic
partition.

| Partition (by-name) | What it likely is | Mounted by init (mountinfo) | Guard candidate |
|---|---|---|---|
| `frp` | factory reset protection (Samsung's guard targets `pdb`, so the name differs) | not seen mounted | yes |
| `persist` | calibration and vendor data | `/mnt/vendor/persist`, ext4, rw | yes |
| `protect1`, `protect2` | MediaTek modem/radio calibration | `/mnt/vendor/protect_f`, `protect_s`, ext4, rw | yes |
| `nvram`, `nvdata`, `nvcfg` | MediaTek modem NV (IMEI, radio calibration, config) | `nvdata` and `nvcfg` mounted rw under `/mnt/vendor`; `nvram` raw | yes |
| `seccfg` | MediaTek security config (bootloader lock state) | not mounted | yes |
| `metadata` | Android metadata (encryption keys' metadata, OTA state) | `/metadata`, f2fs, rw | yes |
| `misc` | boot control (BCB) | not mounted | yes |
| `para`, `boot_para` | MediaTek boot parameters | not mounted | to decide |
| `secinfo`, `proinfo`, `efuse`, `otp`, `sec1`, `md_sec` | device identity and fuses | not mounted | to decide, read-only in any case |
| `userdata` | `/data` (via `dm-94`, f2fs) | `/data` | the stage lives here |
| `super` | dynamic partitions | not mounted as such | read-only |
| `oops`, `rescue`, `ffu`, `expdb`, `blackbox`, `flashinfo` | crash, rescue, update and debug areas | not mounted | to decide |

The guard list for a klee host must cover at least `frp`, `persist`,
`protect1`, `protect2`, `nvram`, `nvdata`, `nvcfg`, `seccfg`, `metadata` and
`misc`. What each partition holds is a guess from its name and from the mount
points; no partition was read. Which of them a guest can actually reach (the
guest uses the host's `/dev` and its SELinux labels; whether the guest's
mount namespace or policy blocks block-device writes) was not probed and
stays open.

### Kernel features (`host/kernel_features.txt`)

| Feature | On klee |
|---|---|
| `/proc/filesystems` | `ext4`, `f2fs`, `erofs`, `fuse`, `overlay`, `incremental-fs`, `vfat`, `exfat` |
| Kernel config (`CONFIG_IKCONFIG_PROC=y`) | set: `BLK_DEV_LOOP`, `BLK_DEV_DM`, `DM_VERITY`, `DM_DEFAULT_KEY`, `OVERLAY_FS`, `EROFS_FS`, `EXT4_FS`, `F2FS_FS`, `FUSE_FS`, `NET_NS`, `UTS_NS`, `MODULES`. **Not set: `USER_NS`, `PID_NS`** |
| Loop | `max_loop=16`, `max_part=7`, 49 loop devices present, `/dev/loop-control` present |
| Device mapper | `/dev/device-mapper` present, 57 dm devices |
| Tools | `/system/bin/nsenter`, `unshare`, `losetup` |
| Namespaces seen for the probe's process | `cgroup`, `mnt`, `net`, `time`, `uts` (no `pid`, no `user` entries) |

What this means: overlayfs, erofs, loop and dm-verity, the pieces the staging
needs, are there (open question 3: the kernel part is answered, the
staging itself was not tried). The two missing options matter only if a script
needs them. A grep of `switcher/assets/*.sh` and
`app-android/app/src/full/assets/root/oneos_root.sh` for `unshare` finds only
`unshare -m` (mount namespace: `oneos_switch.sh`, `guest_start.sh`,
`guest_prepare.sh`, `oneos_root.sh`) and a comment in `guest_partitions.sh`; no
`unshare -p`, `-U` or `--pid`/`--user`, and no `CLONE_NEW*` flag. `nsenter` is
in `oneos_switch.sh`'s tool check and exists on klee; its calls were not
re-audited one by one for a pid or user namespace. That `mnt`, `net` and `uts` namespaces exist was read from `/proc/self/ns`,
not exercised.

### Init: critical services and the zygote restart (`host/init_framework.txt`, `host/init_rc_services.txt`)

- Services marked `critical` in the rc files read: `ueventd`, `servicemanager`,
  `hwservicemanager`, `keystore2` (as read, `critical window=0`; not
  interpreted here), `lmkd`, `mmd`, `charger`, and `zygote`.
- `zygote` (`init.zygote64.rc`, `init.zygote32.rc`, and the HBT override in
  `/system_ext/etc/init/init.hbt.rc`) has
  `critical window=${zygote.critical_window.minute:-off} target=zygote-fatal`.
  With the property unset the window is `off`, so by the rc text a zygote
  restart is not a critical-service reboot to recovery. Whether the property
  is set on this phone (a Xiaomi or MediaTek init script, `persist.*`, a
  module) was not read; to verify on the phone.
- zygote's `onrestart` list on klee: `vdc volume abort_fuse`,
  `write /sys/power/state on`, the `zygote_kwl` wakelock, restart of
  `audioserver`, `cameraserver`, `media`, `media.tuner` (only if running),
  `netd`, `wificond`, and `vendor.ipacm` (a MIUI addition, "WIFI_BugFixUpstream").
  `netd` itself restarts `zygote` and `zygote_secondary`; `surfaceflinger`
  restarts `zygote` if running; `servicemanager` restarts `apexd`, `audioserver`,
  `gatekeeperd` and the `main`, `hal` and `early_hal` classes. `vold` has
  `reboot_on_failure reboot,vold-failed` (as on Samsung, per the comment in
  `return_to_oneui.sh`).
- A second, HBT, 32-bit zygote (`zygote_HBT`, `/system_ext/bin/hbt_translator`
  running `app_process32`) is defined in `init.hbt.rc`; whether it runs here
  was not read.

Compared with the in-place return (`docs/inplace-return.md`,
`return_to_oneui.sh`): the return restarts `cameraserver`, `media`,
`mediaextractor`, `mediametrics`, `wificond`, `gnss_service`, `perfmond`,
`media.tuner` (if running), `update_engine` and `netd` by hand, because
`ctl.start zygote` skips zygote's `onrestart` list. The klee list matches
that for `audioserver`, `cameraserver`, `media`, `media.tuner`, `netd`,
`wificond` and `abort_fuse`. Differences: `vendor.ipacm` is new and no Samsung
script restarts it; `perfmond` is Samsung's perf daemon and does not exist
here (its role would be MediaTek's `mtkpower` and `fpsgo`, below). The return
checks `servicemanager`, `hwservicemanager`, `keystore2`, `lmkd`, `vold` and
`installd`; on klee `mmd` and `charger` are critical too, and the baseline
would have to include them (to verify).

Open question 2 (what a host framework stop does) is therefore narrowed, not
answered: the default zygote critical window is off, so a zygote restart
should not reboot to recovery by the init rules read. A property could set the
window. The phone's owner also reports that a framework restart (a soft reboot,
which he does routinely for modules) does not reboot the phone or end in
recovery, which fits the window being off. That is his report from routine use,
not a OneOS test; OneOS has not stopped the framework on klee. Still open: a
long stop with the host's `system_server` down for minutes, since HyperOS's
watchdog daemons were not read. To verify on the phone, with the return's
failsafe in place.

### Biometric HALs (`host/biometric_hal.txt`, `host/process_labels.txt`)

| HAL | What was read |
|---|---|
| Fingerprint | init service `mfp-daemon` (`/odm/bin/hw/mfp-daemon`, `init.mfp-daemon.aidl.rc`): class `late_start`, user `system`, groups `system drmrpc diag input uhid`, `seclabel u:r:hal_fingerprint_default:s0`, `capabilities SYS_NICE`, socket `fpsensor_socket`; serves `android.hardware.biometrics.fingerprint.IFingerprint/default` and `vendor.qti.hardware.fingerprint.IQfpExtendedFingerprint/default`. Running, label `hal_fingerprint_default` |
| Face | init service `odm.miface` (`/odm/bin/hw/mifaced`, `miface.rc`): class `hal`, user `system`, disabled in the rc (started by the system). Running as `mifaced`, label `hal_miface_default`. A second definition `vendor.miface` points at `/vendor/bin/hw/mifaced` |

The fingerprint sensor vendor is **not certain**. The rc file carries a
`#jiiov` comment, while `persist.vendor.sys.fp.vendor` reads `goodix_fod`
(`getprop.txt`); `ro.hardware.fp.fod=true` and `fod.location=low` say it is an
under-display sensor, nothing more. Neither the comment nor the property was
checked against the sensor, so this document does not name a vendor.

### Performance and thermal nodes (`host/cpufreq.txt`, `host/devfreq.txt`, `host/mtk_perf_nodes.txt`, `host/thermal.txt`)

| Node | Read |
|---|---|
| cpufreq | driver `mtk-cpufreq-hw`, governor `sugov_ext` (also available: `conservative`, `powersave`, `performance`, `schedutil`); three policies: `policy0` cpus 0-3, hardware max 2.2 GHz; `policy4` cpus 4-6, 3.2 GHz; `policy7` cpu 7, 3.4 GHz. `scaling_max_freq` was below the hardware max at probe time (1.2, 1.4 and 1.4 GHz): a ceiling is in place on the running host, set by something not read |
| GPU devfreq | `13000000.mali`, governor `dummy` (GED drives the clock, not devfreq), `max_freq` 546 MHz; `mtk-dvfsrc-devfreq` with governor `userspace`; `112b0000.ufshci` `simple_ondemand` |
| MediaTek nodes present | `/proc/perfmgr` (`fpsgo_lr_ioctl`, `perf_ioctl`, `xgff_ioctl`), `/sys/kernel/fpsgo` (`common`, `composer`, `fbt`, `fstb`, `minitop`, `xgf`), `/proc/gpufreqv2` (OPP tables, `fix_target_opp_index`, `limit_table`; mostly `root`-only), `/sys/kernel/ged` and `ged/hal` (many tunables; some owned by `system`), 13 `/proc/mtk_*` entries (`mtk_scheduler`, `mtk_mali`, `mtk_lpm`, ...) |
| Power HAL | `vendor.mediatek.hardware.mtkpower-service.mediatek` (label `mtk_hal_power`) and `vendor.mediatek.hardware.mtkpower_applist-service.mediatek` (label `mtkpower_applist`), both running |
| Thermal | many `thermal_zone*` and `cooling_device*` entries (`soc_max`, `battery`, `mtktsAP`, `vtskin*`, `consys`, GPU and APU coolers); `mi_thermald` per the earlier report |

These are reads. Which node a guest session should touch to clear a host's
limits (the analogue of One UI's `cpufreq_limit` and SSRM clears), whether any
is writable and safe, and what restores it, was not tried. For CLAUDE.md's
performance rules: HyperOS and ColorOS guests are the ones that matter most,
and on this phone the lever is MediaTek's `mtkpower`/`fpsgo`/GED, not Samsung's
HyPer. The probe saw a Zygisk module's `dex2oat64` bind-mounted over the ART
APEX binary on the host (`mountinfo.txt`, `/adb/modules/zygisk_vector/...`);
whether it affects odex compilation of the guest's patched files is to verify.

### Display and backlight (`host/panel.txt`)

- `/sys/class/backlight` exists but is empty, so `backlight.sysfs` being "not
  present" was right.
- Brightness is `/sys/class/leds/lcd-backlight` (`max_brightness` 16383; the
  probe's value was 0 while the screen was off). There is also an
  `aw21024_led` (an LED driver; not looked at further).
- `/sys/class/drm`: `card0`, `card0-DSI-1`, `card0-DP-1`.
- Xiaomi panel nodes under `/sys/class/mi_display/disp-DSI-0`: `backlight`,
  `brightness_clone`, `doze_brightness`, `dynamic_fps`, `disp_param`,
  `disp_count`, `dc_status`, `gir`, `idle`, `panel_info`, `wp_info`,
  `factory_max_brightness`, `mipi_rw`, `led_i2c_reg`, `panel_event`, `sn_info`
  and others. Several are `system`-writable. Some are identifiers (`sn_info`,
  `panel_info`) and a session must never read them into a log. What
  `disp_param` accepts was not read.
- The composer is `android.hardware.graphics.composer@3.3-service`
  (`hal_graphics_composer_default`), running.

### Host state worth knowing

- **A Zygisk implementation is loaded on the host.** `mountinfo.txt` shows a
  module directory under `/adb/modules` (`zygisk_vector`) bind-mounted over
  `dex2oat64`. This is host state like NeoZygisk on the owner's S23 (see
  `docs/inplace-return.md`); what its daemon holds open was not probed.
- **`zygote_next` runs, and it is stock.** `process_labels.txt` lists
  `u:r:zygote_next:s0 zygote_next`; `init_rc_services.txt` defines
  `zygote_next` in `/system/etc/init` (`--species android-native-app`,
  `disabled`, so something starts it). It is the same native-app zygote that
  `return_to_oneui.sh` restarts on One UI, not a module, so the return's
  `zygote_next` step applies here as written.
- **Last power-off reason.** `cmdline.txt` carries `aee_aed.poffreason=AP_WDT`
  (an application-processor watchdog) and `aee_aed.pureason=reboot`. An
  observation only; no cause was found and none is claimed. `kvm-arm.mode=protected`
  and `arm64.nomte` are also on the command line.

## What OneOS assumes today

OneOS is built for a Samsung host running One UI. Read in this repository:

- **The compat gate.** `CompatEvaluator.kt`
  (`app-android/core/model/src/main/kotlin/com/fahadali/oneos/core/model/`)
  emits a BLOCK "Not a Samsung phone" when `!f.isSamsung`, and its scope rule
  is a Z Fold, Z Flip or S Ultra or a phone with an explicit profile. Its own
  header comment lists "not Samsung" among the BLOCKs. The probe's "Not
  supported" verdict on klee is this rule.
- **The profile.** A switch needs a `PhoneProfile` (`Profiles.kt`), resolved
  from `ro.product.device` plus `ro.soc.model`. There is no profile for klee.
  Every profile carries One UI version rules, and the images offered are keyed
  to One UI's Android version.
- **The return.** `switcher/assets/return_to_oneui.sh` restarts One UI's
  framework on the same kernel boot (`docs/inplace-return.md`) and its
  failsafe reboots; its checks (the APEX devices, `vold`'s names, the
  servicemanager names One UI cannot re-register) are written around Samsung's
  init and a One UI system.
- **Host scripts.** `oneos_switch.sh` (8,936 lines), `guest_prepare.sh`
  (14,193), `guest_start.sh` (6,252), `return_to_oneui.sh` (1,737) and the
  root script `app-android/app/src/full/assets/root/oneos_root.sh` (3,744) all
  name One UI, Samsung paths and Samsung services. The table below lists the
  interfaces; line numbers are from `origin/debug` at d3f6984 and move.
- **The guest.** Every guest runs on the host's own kernel and vendor and
  shares its keystore, gatekeeper, weaver, vold and installd services, which
  stay One UI's. The guards in `scripts/make-overlays.sh` exist for that
  sharing (`docs/new-guest-systems.md`).

### Samsung-only interfaces in the host scripts

Grep of `switcher/assets/*.sh` and `oneos_root.sh` (counts are matching lines,
not call sites). "klee" is what the probe shows; everything else is "unknown,
to verify" and needs phase 1.

| Interface | Used by | What it does there | klee equivalent |
|---|---|---|---|
| `/sys/class/sec/tsp*` (`cmd`, `enabled`, `ear_detect_enable`, `input/event*`) | oneos_switch.sh, guest_start.sh, return_to_oneui.sh (15, 15, 13 lines) | turns the touch controller on and off with the display state, ear detect | none: the touch is `NVTCapacitiveTouchScreen` (Novatek, event5); its sysfs or procfs controls were not probed (the phase-1 list has no touch entry), to verify |
| `sec_touchscreen` / `sec_touchscreen2` in the display port map | guest_start.sh | maps the touch device to the display port | the probe's input device is `NVTCapacitiveTouchScreen`; the map file is unknown, to verify |
| `/sys/class/lcd/panel/{screen_mode,local_hbm}` | oneos_switch.sh (12), return_to_oneui.sh, guest_prepare.sh, guest_props.sh | screen mode saved and restored; local high brightness mode keeper | no `lcd/panel` node; the Xiaomi side is `/sys/class/mi_display/disp-DSI-0` (`disp_param`, `dynamic_fps`, `doze_brightness`, `backlight`, ...) plus `vendor.xiaomi.hardware.displayfeature_aidl`. What `disp_param` holds and whether a screen mode must be saved and restored is to verify (nothing was written or run) |
| `/sys/class/backlight`, Samsung brightness nodes | oneos_switch.sh, guest_start.sh, guest_prepare.sh | brightness bridge for the guest | read in phase 1: `/sys/class/backlight` is empty; brightness is `/sys/class/leds/lcd-backlight` (`max_brightness` 16383) and the Xiaomi `mi_display/disp-DSI-0/backlight`. Which one HyperOS's framework drives, and how a guest bridge should write it, is to verify (`ILights` is in the HAL list) |
| `vendor.samsung.hardware.hyper-default` and `vendor.samsung.power-default` (restart to clear One UI's boost locks) | oneos_switch.sh, return_to_oneui.sh | restarts Samsung's HyPer and power HAL at the switch and return | `mtkpower-service.mediatek` (power), `mtkpower_applist`, `fpsgo`, `mi_thermald`, `mimd2`, `miperf2` run on klee; both power HAL services run (labels `mtk_hal_power`, `mtkpower_applist`; phase 1). Which hold votes from HyperOS's framework, and whether a restart is needed or safe, is to verify |
| `ISehHyPer`, `vendor.samsung.hardware.*` (radio channel, bluetooth audio `ISehBluetoothAudioProviderFactory`) | guest_prepare.sh (17), oneos_switch.sh (15) | bridges and checks for Samsung's vendor interfaces | none apply; the radio is `mtkfusionrild` with `android.hardware.radio.*` slots and IMS slots, Bluetooth is `bluetooth-service-mediatek` (oneos_switch.sh already has an `_a2dp_mtk_aidl` branch) |
| `/sys/class/input_booster/enable_event` | oneos_switch.sh, return_to_oneui.sh | switches Samsung's touch booster off in a session, restores it | no `input_booster` node was probed; the input devices carry `perfmgr` and `xiaomitouch` handlers (`/proc/perfmgr` has `perf_ioctl`, `fpsgo_lr_ioctl`, `xgff_ioctl`, the MediaTek side), to verify |
| `cpufreq_limit/{cpufreq_max_limit,cpufreq_min_limit,over_limit}`, `/sys/kernel/gpu/gpu_max_clock`, `gpu_tmu` | oneos_switch.sh, return_to_oneui.sh, fold8_coloros.sh | clears One UI's SSRM CPU ceiling, heat cap, GPU clock limit | read in phase 1: three cpufreq policies (`mtk-cpufreq-hw`, `sugov_ext`; `scaling_max_freq` was below the hardware max on the running host), Mali devfreq `13000000.mali` with governor `dummy` (GED drives it; `/sys/kernel/ged/hal` has `system`-owned tunables), `/proc/perfmgr`, `/sys/kernel/fpsgo`, `/proc/gpufreqv2`. Which to write, and whether it sticks, is to verify. Not a gate: `fold8_coloros.sh` skips when the nodes are not writable |
| `persist.vendor.softdog`, `/dev/softdog`, `/dev/watchdog*` | oneos_switch.sh (24), guest_prepare.sh (16) | One UI's framework opens the watchdog; the session feeds or disables it | the MediaTek A-series note in oneos_switch.sh says `/dev/softdog` is `watchdog1` there; klee not probed, to verify (its last boot logged `aee_aed.poffreason=AP_WDT`, an observation, no cause known) |
| FRP partition `pdb` ("pdb" guard) | guard list in `guards.txt`, checked by oneos_switch.sh and guest_prepare.sh | the guest may not write One UI's factory-reset-protection partition | on klee the FRP partition is `frp` (`/dev/block/by-name/frp`, phase 1); the guard list needs its klee names, see "Phase 1 results". Not tried: whether a guest can reach it |
| `/efs`, `/mnt/vendor/efs`, `sec_efs`, `/efs/FactoryApp/bsoh` | guest_prepare.sh, oneos_switch.sh | modem and IMS NV files, battery state of health | MediaTek modem NV is `nvram`, `nvdata`, `nvcfg`, `protect1`, `protect2` and `persist` (by-name list); `nvdata`, `nvcfg`, `persist`, `protect_f` and `protect_s` are mounted rw under `/mnt/vendor` (phase 1). What the guest's RIL path needs from them is to verify |
| `com.sec.imsservice`, `libsec-ril`, `libsec-ril-patch.sh`, `ril.*` props | guest_prepare.sh, libsec-ril-patch.sh | Samsung IMS and RIL patching for the guest | not applicable; klee's IMS is MediaTek's (`mtkfusionrild`, `IRadioIms` slots). The Android 16 vendor's radio HAL set is on the list above |
| Samsung Camera stack (`*.camera.samsung.so`, `scamera_sdk_util.jar`) | guest_prepare.sh | the Samsung Camera app runs in the guest | not applicable; the host camera is Xiaomi's (`camerahalserver`, `dynamiccameraserver`) and a HyperOS guest's own camera app is the natural fit, to verify |
| Gatekeeper, keymint, weaver | the guards, `guest_prepare.sh` | One UI's credentials stay One UI's | present on klee (see the HAL list); `gatekeeper` is `mitee`, `weaver` is NXP. Same interfaces, different vendors, to verify. `keystore2` is a critical init service here (`critical window=0` as read) |
| `ro.boot.hardware`, `ro.csc*`, `ro.config.sec*`, One UI version props | oneos_switch.sh, guest_props.sh, CompatEvaluator | profile and One UI version gates | `ro.boot.hardware` = `mt6899`; the One UI version has no counterpart: the host's "version" becomes HyperOS's `ro.build.version.incremental` and Android SDK |
| Fingerprint and face HAL (Samsung's `sec-biometrics-*` services, restarted by the return) | return_to_oneui.sh, the guest biometric scripts | the guest's HAL stays stopped/started around the session | klee: `mfp-daemon` (`hal_fingerprint_default`, serves `IFingerprint/default` and `IQfpExtendedFingerprint/default`, socket `fpsensor_socket`) and `mifaced` (`odm.miface`, `hal_miface_default`); sensor vendor not certain (phase 1). Whether a guest can share them is to verify |
| zygote restart list and criticality (`zygote`'s `onrestart`, `perfmond`, `media.tuner`) | return_to_oneui.sh | restarts what One UI's zygote would have restarted | klee's zygote restarts `audioserver`, `cameraserver`, `media`, `media.tuner`, `netd`, `wificond`, `vendor.ipacm`; `critical window=${zygote.critical_window.minute:-off}`, off by default (phase 1; the property was not read). No `perfmond`. To verify on the phone |
| Display composer by init service name | oneos_switch.sh (via the MediaTek profile) | found by name (`vendor.hwcomposer-3-1` on the A07) | `vendor.hwcomposer` on klee, composer3 in the HAL list; the running composer is `android.hardware.graphics.composer@3.3-service` (phase 1) |
| `bootloader`/"Download Mode" recovery path | the app's warnings (screen lock) | the stated reason for removing the lock | Samsung's Download Mode does not exist here; the recovery path is Mi Flash/EDL, see "Safety". The by-name list shows `rescue`, `oops`, `ffu` partitions; what they do was not read |

### What carries over from the MediaTek Galaxies

OneOS already runs on MediaTek Galaxy A phones (`docs/devices.md`: Helio G99
MT6789, MT6835, MT6877); the profiles are in `Profiles.kt` (the profiles for MT6789,
MT6835 and MT6877 phones carry a shared `MEDIATEK` note, "First runs on
MediaTek").

- **Carries over, plausibly:** the guest system takes the host's vendor through
  Android's standard interfaces (the profile note says this in so many words);
  the display composer is found by its init service name; there is no
  `/sys/class/backlight` node on the first MediaTek Galaxy and the sessions
  cope; the MediaTek softdog and A2DP branches in oneos_switch.sh; the
  mtkradioex/MtkRIL handling in guest_prepare.sh, which exists because a
  guest MtkRIL waits on MediaTek's `mtkradioex` services (the vivo
  OriginOS guest on a Samsung host is the other way round).
- **Still Samsung:** every one of those phones has One UI as host, so
  everything in the table above that concerns the host's own system (touch,
  panel, HyPer, SSRM, `pdb`, `efs`) is Samsung's on those phones too. The
  MediaTek Galaxies prove the guest side on a MediaTek vendor; they prove
  nothing about stopping, guarding and restarting a HyperOS host.
- **Different in kind:** the MediaTek Galaxies are A-series phones, some
  with an old vendor (the profile notes say "vendor API 31 (Android 12)" and
  kernel 6.12 for the MT6789 ones); klee is a flagship-class MT6899 with an Android 15 vendor and a
  6.6 kernel. Whether the host kernel has what the staging needs (overlayfs,
  loop and dm-verity, nsenter, the root manager's own busybox) is to verify.

## Guest images: ranking for klee

The owner wants to use ROMs that already exist for klee. In order:

### 1. AOSP-based ROMs built for klee (first choice; unverified aggregator listing)

Listed on thecustomrom.com, which was not checked against the ROMs' own pages:

- Project Infinity X 4.1: Android 17, build dated 2026-10-18, GAPPS, OFFICIAL.
- AlphaDroid 16: Android 16, v4.6, dated 2026-08-15, gapps.
- LineageOS and crDroid for klee were not found.

Why first: the phone's owner will most likely run a pure Android ROM, and an
AOSP guest asks for no Xiaomi framework HALs (`vendor.xiaomi.*`, displayfeature
and the like), which removes the two-Xiaomi-frameworks-on-one-kernel problem
that item 2 has. A ROM built for klee should carry in its `system`,
`system_ext` and `product` the MediaTek pieces the radio, IMS and display need
(`mtkradioex` for telephony and IMS, `mtksf_ext` and `composer_ext` for the
display); to verify per ROM, by reading its image, none was downloaded.

Like the Lineage S23 port (`docs/lineage-s23.md`, set `lineage-dm1q`), OneOS
would take only `system`, `system_ext` and `product`, and possibly odm overlays
(display cutout, rounded corners, brightness curve, power profile, fingerprint
position live in the device's own `odm` and `vendor`, which a guest never uses),
and run them on the host's own HyperOS vendor.

The gate to check first: the firmware or vendor each ROM requires. MediaTek
Xiaomi ROMs usually name a stock HyperOS firmware version they need; it must
match what the phone has (OS4.0.3.0.XPJMIXM in the phase-1 report, OS3.0.309.0.WPJMIXM before its update; vendor SDK 35), otherwise the
guest may not boot. A ROM that ships its own vendor and expects a matching
firmware is the usual case for MediaTek devices and may simply not fit.

Android level against the vendor: klee's vendor is Android 15. Infinity X
(Android 17) sits two levels above it, AlphaDroid 16 one level above. The S23
port runs Android 17 over an older Samsung vendor, but that is a different
vendor; AlphaDroid may be the safer first try. To verify on klee.

### 2. Stock HyperOS for klee itself (still zero bridge, an option later)

HyperOS 3 (OS3.0.x) and HyperOS 4 (for example OS4.0.7.0.XPJEUXM, listed for
the EU region; not downloaded or read here). Same device, same vendor family:
the guest's Xiaomi and MediaTek framework pieces already match the host's
HALs (`vendor.xiaomi.*`, `vendor.mediatek.*`, `mtkpower`, `displayfeature`,
`mtkfusionrild`), so no bridge is needed for telephony, display feature, fingerprint
position or sensors. That is the opposite of every guest OneOS runs today.

- HyperOS 4 is Android 17 on an Android 16 base; klee's vendor is Android 15
  (`ro.vendor.build.version.sdk=35`). Treble allows a newer system on an older
  vendor, and the S23 port runs this way (Android 17 over Samsung's older
  vendor), but a Xiaomi framework may call vendor interfaces a version too new
  for this vendor. To verify on klee.
- `docs/hyperos.md` already covers a HyperOS guest on One UI (the lhasa image,
  `miui-services.jar` guards in `switcher/patches/miui_guards.py`, the
  `guest_*` services.jar guards). Those guards apply to klee's HyperOS as a
  guest too; the new part is that on klee the host is also HyperOS, so two
  copies of `miui-services.jar`, MiuiInit, the Xiaomi netd extension and the
  Xiaomi vold method share one kernel, one init, one vold and one netd. The
  guards that make the guest's Xiaomi code leave the host's netd, vold, BCB
  and package folders alone are the safety work here, and the host's own
  Xiaomi daemons (MiuiInit, `miui` system services, `mi_thermald`) will see a
  second Xiaomi framework asking them things. To verify.
- Which of the stock firmware's partitions to take: system, system_ext,
  product as a start; whether `mi_ext` and `odm` overlays are needed (klee's
  `ro.product.odm.*` and the product's `miproduct_klee` name suggest klee
  specific overlays live there) is to verify.

### 3. OneOS's existing images (worst fit, stay last)

The ColorOS, HyperOS Madrid and Lineage dm1q images, and the rest, were built
from Snapdragon devices. On a MediaTek vendor they lack the MediaTek framework
pieces: `mtkradioex` for telephony and IMS, `mtksf_ext` and `composer_ext` for
the display. The guest_prepare.sh comments about MtkRIL waiting for
`mtkradioex` show what happens. A guest from a Snapdragon device is a
research item, not a plan.

## Host-side work: a phased plan

### Phase 0 (done)

The OneOS Probe report: read only, 29 tests, nothing changed on the phone.

### Phase 1: more read-only probe entries, before any code (done 2026-12-14, results above)

The 13 entries ran; "Phase 1 results" has the answers. Not covered by them: the
touch controller's controls, the input port map, a data-path audit of the
fingerprint HAL, `hal/vendor_etc_init.txt` read for who restarts what, and any
trial. The plan as written:

Additions to the probe list (`app-android/app/src/*/assets/probe/commands.list`,
grammar in `ProbeList.kt`: `run <id> <timeout> <file> '<command>'`, only
auditable read-only commands). Wanted:

- the block device by-name list (`ls -l /dev/block/by-name`, `/dev/block/mapper`)
  to find the FRP and persistent partitions and anything the guards must
  protect (`pdb` has a Samsung name; klee's is unknown);
- MediaTek performance and thermal nodes: `/proc/perfmgr`, `/sys/kernel/fpsgo`,
  `/proc/mtk_*`, the cpufreq policies, the Mali devfreq node; the vendor's
  power stat nodes (names to verify);
- backlight and panel nodes (`/sys/class/backlight`, `/sys/class/leds`,
  `/sys/class/drm`, the Xiaomi display feature node);
- the touch controller's sysfs/procfs controls and the input port map;
- the fingerprint HAL process (`mfp-daemon`), its data paths and the SELinux
  contexts the guest would share; the face HAL;
- the init services a return must restart (the full `init.svc.*` list is
  already in `hal/init_svc.txt`; which of them have `oneshot`/`disabled`
  and who restarts them is in `hal/vendor_etc_init.txt`, 123 lines, to read);
- mounts and `/proc/mounts`, the APEX set and `apexd` state, the dm devices,
  `getprop` for `ro.boot.dynamic_partitions`, the free-space check on the
  partition the stage would use;
- whether overlayfs, loop, dm-verity and `nsenter` exist on this kernel.

What can go wrong: a probe entry that is not read-only is the only way phase 1
can hurt the phone, and the list audit (`ProbeAudit`) exists to refuse it. The
risk is cost: if the answers are poor (no writable perf nodes, no by-name for
FRP), the project stops here, which is the point of doing it first.

### Phase 2: a "host family" abstraction, no behaviour change on Samsung

Replace the places where "One UI" is an assumption with a host family
(`oneui`, later `hyperos`), chosen once from the profile:

- **Return target.** `return_to_oneui.sh` restarts One UI's framework in
  place. For HyperOS the equivalent is a framework restart that keeps the
  temporary root (the owner reports a soft reboot does), whose daemon list
  differs (Xiaomi's init services listed above).
- **Guards.** The `pdb`, `gatekeeper`, `apexd`, `appid15000` and the other
  guards in `guards.txt` stay; the names of the partitions and services they
  protect become host-specific.
- **Bridges.** The Samsung-only ones (HyPer, SSRM, the touch and panel nodes,
  the Samsung IMS and camera) become "none" or the Xiaomi/MediaTek equivalent;
  `bridges.sh` and `stock_parts.sh` are small.
- **Profile detection.** `PhoneProfile` gets a family and a detection that
  uses `ro.product.device` and `ro.soc.model` (not the spoofable
  manufacturer/brand/model), and `CompatEvaluator`'s "not Samsung" BLOCK
  becomes "not a supported host family". One UI version rules become the
  host's own version rule.

What can go wrong: with 40,000 lines of shell that say "One UI", a change meant
to do nothing on Samsung can change Samsung. It must come with the existing
checks (`scripts/check-dex.py`, the model tests) and the family default must
be `oneui` everywhere an old profile is read. A host family field that only
the app knows is no use to the root scripts: it has to be written to the
session environment the scripts already read (`session.env`).

### Phase 3: first guest = an AOSP ROM built for klee (AlphaDroid 16 or Infinity X), boot and return only

One system, no extras: no Google, no biometrics, no camera. The goal is the
session's boot to the guest's launcher and a return to the host's HyperOS in
place, with the failsafe tried deliberately. Order: stage and mount, start the
guest's init pieces, display and touch, return; then the in-place return.

Before any build: read the chosen ROM's firmware/vendor requirement against
the phone's OS4.0.3.0.XPJMIXM (OS3.0.309.0.WPJMIXM before its update) and vendor SDK 35 (ranking item 1), and start
with AlphaDroid 16 (one level above the vendor) unless it fails that gate.

What can go wrong: the ROM wants a different firmware or ships its own vendor
and does not boot on the host's stock vendor; the guest is one or two Android
levels above the Android 15 vendor and may crash in HAL calls; an AOSP system
has no Xiaomi framework, so the fingerprint on-screen position, the display
feature and the MediaTek power hints are missing (a battery and heat cost, not
a safety one); a ROM built for klee may still lack a MediaTek piece the radio
or display needs (to verify per ROM). A black screen on a phone
with no Download Mode and a locked bootloader is recovered only by the
auto-return and then, if that fails, by a hard reboot (which drops the root and
restores a stock host, provided nothing in /data was changed that stops
HyperOS from booting; see "Safety"). The auto-return that exists
today ("if the screen stays black, OneOS returns to One UI by itself") has to
exist before the first boot attempt, and be tried before the guest is started
with the display on.

### Phase 4: stock HyperOS for klee

Only after phase 3 returns reliably. Take system, system_ext and product from
the stock firmware (whether `mi_ext` and `odm` are needed is to verify), build a
package set and guards list on `docs/hyperos.md` and `lineage-dm1q`, reuse the
`miui_guards.py` guards, and try one image.

What can go wrong: the guest and host both run Xiaomi framework code against
one set of vendor services (see ranking item 2): two copies of
`miui-services.jar`, MiuiInit and the Xiaomi netd and vold methods share one
kernel, one init, one vold and one netd, and the host's own Xiaomi daemons see
a second framework asking them things. HyperOS 4 (Android 17) sits two levels
above the Android 15 vendor and may call interfaces that vendor lacks.

## Safety

The repository's rules (CLAUDE.md, "Biometrics in the guest") apply to a
HyperOS host unchanged, with the host's system substituted for One UI.

- **Credentials.** Nothing of the host's credentials is read or written: the
  PIN, the gatekeeper handle (`gatekeeper` is `mitee` here), synthetic-password
  blobs, weaver slots (NXP). On klee the guest shares the host's keystore2,
  keymint, gatekeeper and weaver exactly as on Samsung, so the same guards in
  `services.jar` (gatekeeper, weaver, FRP `pdb`, apexd, app ids from 15000, no
  new users, no storage guards) are required before the first session. A guest
  that reached them could change the phone's lock or wipe keys.
- **Biometrics.** The host's enrollments (the under-display fingerprint, sensor
  vendor not certain, through `mfp-daemon`, and the `mifaced` face HAL) are never read, changed or removed. The
  guest-own biometrics chain (`guest_fp_own.py`, `guest_face_own.py`, throwaway
  secure user 90) is a Samsung-host feature with its own conditions
  (`ONEOS_GUEST_FP_CHAIN`); it is not part of this study, and the blockers
  (`guest_no_biometric_writes.py`, `guest_fingerprint_readonly.py`) stay on
  until a phone has shown the chain safe. Whether a Xiaomi HAL's data paths
  give the guest enough isolation is to verify in phase 1.
- **Fall back to the PIN; no lockout.** A biometric path that fails falls back
  to the guest's PIN, and no change may be able to lock the owner out of
  HyperOS. On a locked bootloader this is stricter than on Samsung: see below.
- **A locked bootloader means no flashing.** `fastboot` is not available. If
  a write in /data stops HyperOS from booting, recovery is a factory reset, or
  Mi Flash/EDL with an authorized Xiaomi account (both cost the user's data
  or need an account the owner holds; not tried). A hard reboot drops the
  temporary root and boots stock HyperOS, which helps only with what was not
  persisted in /data. So every write the return does not undo is a risk.
- **Host-side writes into the guest's data go through the no_symlink
  guard** (CLAUDE.md). The root script also refuses a symlinked stage path
  (`refuse "... contains a symlink"`) and moves things aside to
  `$STAGE/attic/<epoch>` instead of deleting them.

### Writes OneOS makes on a Samsung host that persist

Read from `oneos_root.sh`, `oneos_switch.sh`, `guest_prepare.sh`. "How it would
be checked on klee" is what phase 1 and the first sessions must show, never
assumed.

| Write | Where | Undone by | Check on klee |
|---|---|---|---|
| The stage: images, overlays, guest `/data` | `/data/local/tmp/oneos` (`$STAGE`), renamed to `oneos.old-<epoch>` and purged by `purge`/`remove`, all after mount and loop checks | the app's Remove/Purge; not by the return | free space (409 GB free), SELinux label of /data/local/tmp under `u:r:ksu:s0`, no mount left behind |
| Persist props: a snapshot of `persist.*` before anything else, then resetprop writes in a session | `/data/property` | `return_to_oneui.sh` restores the snapshot; the root script's `recover` runs `guest_props.sh recover` | resetprop must write and delete a persist prop first (the switch does this probe and refuses otherwise): to verify with KernelSU 3.3.1 on klee. HyperOS has many `persist.sys.miui*` props; a restore that deletes a prop the host set itself between snapshot and return would be a regression |
| `setenforce 0` | kernel SELinux mode | the return is expected to set enforcing again (not re-read here) | on klee, to verify that permissive mode lasts only for the session and returns; a failed return leaves it permissive until a hard reboot (which restores enforcing: SELinux is not persisted) |
| `persist.vendor.softdog`, watchdog feeders | prop, `/dev/watchdog*` | the return restores the prop | node names unknown (phase 1) |
| Touch booster, CPU/GPU limits, panel `screen_mode`, `local_hbm` | sysfs, in memory only | the return restores the saved value; a hard reboot resets them | none of these nodes exist on klee as such (table above); equivalents, if any, to verify |
| `pm disable-user` for a package, the root-manager helper | `/data/system/users/0`, the host's package state | the owner re-enables it (not re-read here whether the script does) | HyperOS's package manager and MIUI's own auto-start/watch of packages may re-enable or kill it: to verify |
| `settings put` in the **guest** (guest's own settings DB, in the stage) | the stage's `data/system` | not host-side | none |
| The guest's own biometric templates and handle (guest_fp_own) | `$STAGE/data/system/...`, secure user 90 in the vendor's templates | `oneos_root.sh` wipes user 90's templates and gatekeeper slot on return | out of scope here |
| Host's `apexd`, `vold`, `installd` state | host daemons; the guest has its own `vold` ("gvld") and an installd ABI proxy | in-place return checks their pids, names and the APEX devices against the baseline | the host's HyperOS has its own APEX set and Xiaomi vold extension; the baseline must record them, to verify |

Persistent writes outside the stage are few by design (the file comments say
the script touches nothing else). That claim was read here, not re-audited
line by line; a full audit of what a first klee session changes (the stage
diff and a before/after of `/data/property`, `/data/system`, `/data/misc`) is
part of phase 3's exit criteria.

## Open questions

1. Can the temporary root run a OneOS session at all (the session starts
   `oneos_switch.sh` in init's mount namespace and uses the root manager's
   busybox and resetprop)? KernelSU 3.3.1 is at uapi 5; the paths the root
   script finds (`$ADB/ksu/bin/resetprop`) are to verify. A hard reboot loses
   root, so every session starts from a fresh temporary root and the return must
   not depend on a root that a crash removes. The phone's owner reports that
   the temporary root survives a soft reboot (framework restart), which he does
   routinely for modules and which does not hard reboot the phone (his report,
   not a OneOS test). OneOS's own stop is longer, though: the host framework
   stays down for the whole guest session, not seconds, so whether root and
   HyperOS's watchdogs tolerate that is still to verify in the first session.
   Phase 1 did not answer this
   (read-only); the probe itself ran under that root (`u:r:ksu:s0`, KernelSU
   3.3.1), which says only that the probe's reads worked.
2. What does HyperOS's own watchdog (`jxnosfastswitch`, `hypsys_system`,
   `MiuiInit`, `ProcessManager`, the memory/`swap` services) do when the host's
   `system_server` stops for the guest? On One UI the framework stop is the
   core of the takeover. Whether HyperOS's init restarts it, kills the session,
   or reboots (rescue party) is the first thing to find out. Phase 1 narrowed
   it: zygote's critical window is off by default and its onrestart list is
   read (see "Phase 1 results"), so by init's rules a zygote restart should not
   reboot. The phone's owner adds (2026-12-14, his routine use, not a OneOS
   test) that a framework restart (soft reboot) does not reboot the phone or
   end in recovery. Still open: whether a property sets the window, and what
   HyperOS's watchdog daemons do when `system_server` stays down for minutes
   rather than seconds. OneOS has not stopped the framework on klee.
3. Does the kernel (6.6.102 in the first report, 6.6.118 in phase 1) take the
   staging (loop devices, dm-verity, overlay or the bind mounts the S23's
   `android12-5.10` fallback uses)? Phase 1 answered what the kernel offers:
   overlay, erofs, ext4, f2fs, loop, dm and dm-verity are there, `USER_NS` and
   `PID_NS` are not, and OneOS's scripts use only `unshare -m`. The staging
   itself was not tried.
4. FRP and persistent partition names, by-name list, `nvram` and modem NV
   handling: answered by name in phase 1 (`frp`, `persist`, `protect1/2`,
   `nvram`, `nvdata`, `nvcfg`, `seccfg`, `metadata`, `misc`). Open: which of them a
   guest can reach (the probe did not test device access), and what each holds
   beyond the name.
5. Which of the guest's Xiaomi services act on the host's shared daemons
   (netd, vold, installd, MiuiInit, the Xiaomi radio ext) and what the guards
   must stop (ranking item 2, stock HyperOS; an AOSP guest has no such services).
6. Does the spoof module matter (Play Integrity, `ro.product.model` in the
   guest, an app's compat check)? Only `ro.product.model` and
   `ro.product.manufacturer` were seen changed.
7. SME: S23 precedent says no; try, don't assume.
8. Does the in-place return exist for HyperOS at all, or only the reboot return
   (which loses root and needs the temporary root again)? The reboot return
   is what a first phase should settle for.
9. The aggregator's AOSP ROM listings (Infinity X 4.1, AlphaDroid 16): are
   they real, current and what do they ship? Unverified.
10. New from phase 1: the host moved from HyperOS 3 to HyperOS 4 (Android 17
    over the Android 15 vendor) between the two reports. Does a host update
    change anything a profile or a guard list keys on (slot, partition names,
    init rc contents)? The by-name list and rc files above are from the
    updated phone; the first report's props are from before.
11. Which fingerprint sensor vendor the phone has (rc comment `#jiiov`, prop
    `goodix_fod`), and whether a guest could share `mfp-daemon` safely. Not
    needed before a first AOSP guest, which runs without biometrics.
12. Is a locked, temporarily rooted phone a supportable target at all, if a
    support request means "factory reset"? The owner's call; the compat gate
    and the app's warnings must say it plainly before any switch is offered.

## What was only read, what was never tried

Only read: the probe report (the numbers above), the OneOS scripts and model
code named here, the existing docs. Never tried on a phone: any OneOS step on
klee or on any non-Samsung host, any HyperOS guest on klee, any of the three
image candidates (none were downloaded), whether the host's root survives a
framework stop of a whole guest session (the owner's soft reboots are not that), every "to verify" above. The ROM listings (Infinity X 4.1,
AlphaDroid 16, the EU OS4 build name) come from the owner and an aggregator
and are unchecked. Nothing in this document is a claim that OneOS works on
this phone.
