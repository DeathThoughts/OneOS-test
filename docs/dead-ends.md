# Known dead ends (do not plan these again)

Moved out of CLAUDE.md (owner's decision, 2026-11-17) to keep the rules short;
CLAUDE.md's "Research before planning a fix" says to read this file before
planning and to add to it whenever a new dead end is found.

- ColorOS ORMS / screen-on CPU boost: ScreenOnCpuBoostHelper tries "orms core
  service" (`Orms_ManagerInner: cannot connect to orms core service!`), then
  UAH `urcc` (`Urcc is not declared`). Both are OPPO vendor-side; Samsung has
  neither (session 25b4785c4206828f). Any boost must come from OneOS's side
  (kernel nodes or Samsung's HYPER-HAL), measured first.
- Other OPPO vendor HALs missing on Samsung, same reason:
  `vendor.oplus.hardware.performance.IPerformance` (audioserver retries every
  5 s, AudioBoost rt boost ret -1), `cryptoeng.ICryptoeng` (system_server main
  thread waits 5 s at boot), `touch.IOplusTouch`, `displaypanelfeature`,
  `mmdisplayfeature`, `rpmh`, `charger`.
- CPU held at about 2.4 GHz all session: One UI's power saving
  (`settings global low_power=1`) sets `cpufreq_max_limit`; the heat cap
  respects it on purpose. Owner's setting, not a bug. One UI's framework
  stops for the guest, but the limit it wrote stays in the kernel; with power
  saving off the heat cap clears One UI's leftover limit and the guest runs at
  full clock (session 4d2e95c67f065941: 2246400 -> -1, 3.53/4.47 GHz).
- Samsung's lazy artd started by init during a guest session aborts with
  `Got callback on service which we did not register: ...IArtd`; the guest's
  own artd serves the compiles. Seen in every session, harmless.
- ColorOS face unlock that needs a swipe: the guest's
  `oplus_customize_face_unlock_remain_unlock_switch` (stay on lock screen) is
  on. Owner's setting.
- Face match time (0.8-2 s): Samsung's face HAL loads its TA on every
  authenticate (about 0.35 s) and needs several frames in low light. Inside
  Samsung's HAL; not touched.
- ColorOS Wi-Fi driver commands: OplusWifiHalService logs `Can't call
  executeDriverCommandWithResult: mIOplusWifiHalService is null` about 240
  times a minute from system_server. It needs OPPO's vendor Wi-Fi HAL, which
  Samsung does not have (ColorOS 17 audit on the Galaxy S25 Ultra,
  2026-11-16, log1-log11).
- OPPO additions to ART: `VMRuntime.SupressionGC`,
  `VMRuntime.updateProcessValue` and `setOplusAppLaunchOptFlags` are missing
  ("export/Mainline has no Oplus natives"), one line per process start. They
  come from the image's own export ART module (inferred: the same on a real
  IN Find X9 Ultra); not Samsung's or OneOS's (same audit).
- OplusCpuLimitManager: `/dev/cpuset/l-background`, `h-background` and
  `kswapd-like` fail with ENOENT. These are OPPO kernel cpusets; do not
  create them on One UI's cgroups (same audit).
- OplusStorageManagerFeature `writeF2fsRelatedNode` EACCES (about 54 traces a
  minute): ColorOS retuning Samsung's f2fs. Letting it through would change
  One UI's storage behaviour, so it stays denied (same audit).
- libprocessgroup at boot: "Unknown profile action: SetClamps", "unknown
  attribute CfqWeight/BfqWeight/GpisSfCpuset", "JoinCgroup: controller
  schedtune is not found". The guest's libprocessgroup reads Samsung's vendor
  task profiles; a few lines at boot, probably harmless (inferred; same
  audit).
- `minksocket: MinkIPC ERROR ... Client down` bursts at the framework stop,
  the return and face unlock: a side effect of killing the processes that
  held those clients; harmless (same audit).
- HYPER-HAL `set_uclamp_min(): sched_setattr failed ... err = -1` (70 of 255
  requests): inside Samsung's HAL; harmless (inferred; same audit).
- ColorOS `DynamicFramerate ... LP_SUPPORT ... not enabled`: from the feature
  `oplus.software.display.adfr_v32_lp` (OPPO ADFR), checked in
  DynamicFrameRateManagerImpl. It only sends SurfaceControl frame-rate votes,
  which cannot go below the guest's 120 Hz refresh pin (oneos_switch.sh, set
  because SurfaceFlinger thrashed 10-120 Hz during the fingerprint wave)
  (same audit, from the image's jars).
- `cpufreq_max_limit` 1958400 appearing mid-session: only while Samsung's
  camera (`com.sec.android.app.camera`) runs (log9 05:57:25, log11 07:30:29
  and 07:31:09; 3 of 3, never without the camera). It is Samsung camera's own
  CPU limit, the same as in One UI (not a bug while the camera is running).
  In session `a12bf19e1931e81a` (`04:03:39`-`04:05:11`, S25 Ultra
  `coloros17-findx9u-in-1105`) it lingered 92 s after camera exit while
  `oneos_heat_cap` stayed warm at level 1, so `oneos_heat_cap` now also lifts
  a leftover `cpufreq_max_limit` (writing `-1` and recording
  `cpufreq_max_limit.released`) on any level 1 or 2 tick once
  `com.sec.android.app.camera` is gone (when One UI power saving
  `HOST_LOW_POWER=0`). Samsung's design while active, not a bug (same audit).
- MediaProvider's `StorageManager: Failed to set extended attributes for
  /storage/emulated/0/<path> to set project id.: Operation not permitted`
  (then `Failed to update quota type`, StorageManager.updateExternalStorageFileQuotaType
  from MediaProvider's onInsert): the guest's MediaProvider cannot set the
  quota project id on any file, its own included (20-22 lines a session in the
  album mode, guest paths such as Android/media). It only shows in volume when
  thousands of rows are inserted at once: with Share my files (full access) on
  for the first time, session `f8c0108ef1bea94a` (S25 Ultra,
  `coloros17-findx9u-in-1105`) logged 13,020 of them in 79 s (03:45:01-03:46:20,
  DCIM 10,566), from MediaProvider's own scan after the binds, not OneOS's
  rescan. Log-only; the rows are inserted. The cause of the EPERM is inferred
  (no kernel log shows the check) and no AOSP property turns the call off. The
  heat of that session was the first index of One UI's library (MediaProvider
  and Google Photos), not this error.
- Running a custom ROM's own power or fingerprint HAL in the guest (the
  Galaxy S23 LineageOS 24 build's, docs/lineage-s23.md): they register the
  AIDL names One UI's HALs already hold in the shared servicemanager
  (`IPower/default` v7, `IFingerprint/default` v4), so a second instance
  either fails to register or takes the name from One UI's (inferred). The guest's
  framework already reaches Samsung's HALs through those names. The
  precedent is vold before gvld: the guest's vold took "vold" and the return
  could only reboot (read from the image, not run).
- Bringing a device build's `precompiled_sepolicy` or `*_contexts`,
  `ueventd.rc`, firmware or `vendor_dlkm` into the guest: they are
  kernel-level and shared with One UI. init loads the policy once, at the
  kernel's boot; One UI already loaded its firmware, and a different GPU zap
  shader can hang the GPU (same build; not tried).
- A device build's `vendor`/`odm` `build.prop` and SKU props: they describe a
  vendor that is not running (One UI's is), so they are not merged; an
  overlay keyed on such a prop (Lineage's WifiResTarget) is left out instead
  (same build).
- Device and Strong Play Integrity (and Play Protect certification) inside the
  guest: not achievable. The guest's non-Samsung framework (ColorOS, HyperOS)
  runs on the Samsung kernel, whose SELinux policy has no labels for the
  guest's services. Enforcing, servicemanager refuses the guest's vold (gvld,
  default_android_service) and the guest cannot boot, so OneOS keeps SELinux
  permissive while the guest is up (guest_start.sh: "SELinux is enforcing:
  servicemanager refuses gvld"). The kernel, and its SELinux state, is shared
  with One UI, so the guest cannot be enforcing. Google's DroidGuard
  (gms.unstable) reads the SELinux mode at runtime; permissive is, by
  inference (Google's checks are not visible), the signal that caps the
  verdict: it stays at MEETS_BASIC_INTEGRITY and Play Protect shows "Device
  not certified" (inferred: Google appears to tie certification to Device
  Integrity). Proven on a Galaxy S23 (dm1q, SM-S911B), ColorOS guest,
  2026-12-15/16:
  - Hardware attestation is not the problem: the TEE (KeyMint 2, via RKP:
    Droid CA3, Droid CA2, Key Attestation CA1) and StrongBox key-attestation
    chains both verify to Google's root, with the bootloader locked, verified
    boot green, Samsung boot key, Android 17, patch 2026-10. GMS already sees
    One UI's own build fingerprint (samsung/dm1qxxx/.../S911BXXUAGZIF) and
    model SM-S911B, so the software identity matches what the TEE attests.
  - Play Integrity returned only MEETS_BASIC_INTEGRITY; Play Protect showed
    "Dispositivo nao certificado". `getenforce` in the guest = Permissive. The
    owner confirmed that forcing SELinux enforcing kills the guest at once and
    returns to One UI.
  - DroidGuard is injected by the guest's Zygisk (GMS, gms.unstable and
    com.android.vending each show 2 zygisk/vector mappings). Disabling the
    zygisk_vector module and rebooting the guest did not raise the verdict, so
    the permissive state, not the injection, is the ceiling. (The guest's
    /system/xbin/su is also visible to apps, a secondary signal; fixing it
    would not lift the verdict while SELinux is permissive.)
  - Routes rejected, do not retry: (1) AlwaysStrong / Tricky Store on One UI:
    wrong layer (it spoofs hardware attestation, which the guest already
    passes) and it hooks One UI's keystore, not the guest's own keystore2 or
    DroidGuard, so it does not carry into the guest. (2) Spoofing
    /sys/fs/selinux/enforce to 1: DroidGuard is expected to probe SELinux
    behaviourally, not only through the file (not tested), and the spoof would
    need per-GMS injection, itself a signal. (3) Per-domain permissive (system enforcing, only the guest's
    domains permissive, so getenforce reports enforcing): the only theoretical
    door, but it means changing the SELinux policy shared with One UI (OneOS
    already disables modules carrying sepolicy.rule for this reason,
    guest_runtime.sh), so it risks One UI and breaks the rule never to
    endanger it; huge effort, and su, injection and behavioural signals may
    still fail it. Not pursued.
  - Consequence: apps that need only MEETS_BASIC_INTEGRITY work (most apps,
    most games, most streaming). Apps that require Device or Strong (Google
    Wallet, some banking apps, a few strict ones) refuse, and OneOS cannot fix
    that.
