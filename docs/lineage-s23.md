# LineageOS 24 on the Galaxy S23: the device's own build

Image `lineage24-dm1q` (Images.LINEAGE24_DM1Q), package set `lineage-dm1q`
(PackageSets.LINEAGE_DM1Q), offered on the base Galaxy S23 only (profile
`s-8550`, SM-S911), right before the OnePlus 15 build (`lineage24-infiniti`,
set `lineage`) on the same LineageOS card. Experimental: built and read on a
host only; nothing of it has run on a phone yet.

## The image

- Source: LineageOS's official nightly for the S23,
  `lineage-24.0-20261210-nightly-dm1q-signed.zip` (SHA-256
  `6e2c5e0453bee7e479981e7306cbdf2d7040f3ba7c11fb7f24359d23684e301a`, as the
  LineageOS download API lists it), Android 17 (SDK 37), build
  CP2A.260605.016, security patch 2026-12-01.
- Archive `OneOS_LineageOS24_S23.img.gz`: 1,019,704,936 bytes, SHA-256
  `3715118bd66bef021b5f1db505bd541a4457dd978640e1adcdce09d9621f28bf`.
  Unpacked `system.raw`: 2,247,540,736 bytes, SHA-256
  `7833f28f493d455e8694e0f8028bf4d400e9cc04345165cb0112d7a9db27da45`.
- Published as the pre-release
  [lineage24-dm1q-nightly-20261210](https://github.com/DeathThoughts/OneOS-test/releases/tag/lineage24-dm1q-nightly-20261210)
  (the app's download and mirror links).

### Why a device build

The OnePlus 15 build runs on every phone, but what makes LineageOS fit a
particular phone lives outside `system`: the display cutout, the rounded
corners, the status bar height, the brightness curve, `power_profile` and the
in-display fingerprint position are overlays in the device's `odm` and
`vendor` partitions. A OneOS guest never uses those partitions (One UI's
vendor is the one that runs), so the S23's own build is the only source of
the S23's overlays, and they are taken from it on their own.

### How it was made

1. The zip is a block OTA (`*.new.dat.br` + `*.transfer.list`, no
   `payload.bin`): `system`, `system_ext` and `product` were converted with
   sdat2img.
2. MysticGSI e9d0fd3 (`scripts/mysticgsi-from-images.py`, partitions
   `system,system_ext,product`). It detected the ROM type `lineageOS`; it has
   no SDK 37 patch set, so only its generic patches ran (phh scripts, VNDK
   apexes, generic props). Nothing was debloated.
3. `odm` was not merged (below). Only its overlays were taken.
4. The 14 S23 overlays from Lineage's `odm/overlay` and `vendor/overlay`
   were copied byte for byte into `/system/product/overlay`:
   FrameworksResDm1q, SystemUIResDm1q, SettingsProviderResDm1q,
   LineageResDm1q, ApertureResDm1q, FlipFlapResDm1q, FrameworksResSamsung,
   FrameworksResTarget, FrameworksResCommon, SystemUIResCommon,
   SettingsResCommon, SettingsResSamsung, TelephonyResCommon and
   CarrierConfigResCommon.

### Left out, and why

- **odm's `precompiled_sepolicy`, `ueventd.rc`, firmware and SKU props.**
  They belong to the kernel and the vendor that boot the phone, which in a
  guest are One UI's: init loads the policy once at the kernel's boot, One UI
  already loaded its firmware, and the props describe a vendor that is not
  running (docs/dead-ends.md).
- **FrameworkResOverlayIms and TelephonyOverlayIms**: they switch on Lineage's
  `com.android.imsstack`. Off for now (owner's decision, 2026-12-12).
- **The Wi-Fi overlays**: WifiResTarget depends on Lineage's vendor SKU
  property, which nothing sets in a guest.
- **NcmTetheringOverlay**: tethering stays One UI's (the set leaves out the
  tethering module as every set does).

## The guest vold (gvld) pins

`scripts/make-overlays.sh`, entry "LineageOS 24.0 CP2A.260605.016 (dm1q)":

- `vold` 4a1b9cb5…: its own layout; start() takes its only `"\0vold\0"`, the
  name at 0xe001, and try_start's `tbz w19, #0, +0xd4` is at 0x62b74.
- `service.incremental.so` 2f21b3c9…: the name at 0x64480 (lookups at
  0xbc51c and 0xbea7c), the OnePlus 15 build's offset in other bytes.
- The compressed crashrecovery APEX 4c88ffb0… has AOSP's
  RescueParty.isDisabled.
- SurfaceFlinger has no Qualcomm composer client: no skip needed.

## The package set

`lineage-dm1q` has the `lineage` set's files and roles
(app-android/packages/lineage.sha256's names) but ims-ext-common_patched.jar
(this image has no ims-ext-common.jar), built for this image:
`scripts/make-overlays.sh` with `ONEOS_GUEST_FP_CHAIN=1` and
`ONEOS_GUEST_OWN_BIOMETRICS=1` on the S23 image
(into `out/overlays_lineage_dm1q_r1`), then the telephony signal gate and the
One UI 9.5 camera files as lineage r11-r19 got them; OneOSGuest.apk,
samcam_a.tar and samcam_bar.tar are lineage r22's. Neither tethering nor the
source-built cellbroadcast module. Its Google apps come from One UI as for
`lineage`: `guest_google.sh` (FULL mode, keyed on the set id) lays One UI's
Play services, Play Store and Services Framework over the guest's product
partition, so a launch may hide them (root's IMAGES_GMS) and none is
presented from a payload.

The guest enrolls its own fingerprints and faces (owner, 2026-12-13; CLAUDE.md):
under the throwaway secure user 90, through the phone's own HAL, while One UI's
enrollments are never removed (guest_no_biometric_cleanup,
guest_no_biometric_remove). guest_no_biometric_writes.py and
guest_fingerprint_readonly.py are left out; the first refused this build anyway
(`FingerprintEnrollClient.doEnroll()V reaches ISession's enroll past
startHalOperation()`). This build is R8-compiled, so
guest_force_aidl_fingerprint.py and guest_pdb_frp_inactive.py learnt its shapes
(the older shapes come out byte for byte as before). The RROs,
oneos-telephony.jar and OneOSPixelDoze.apk are lineage r22's files: the ones
built here had the same contents under a throwaway signing key.

Its files that no other release hosts are published from the branch
`set-files/lineage-dm1q-r1` with the **Publish set files** workflow
(Actions tab, `set` = `lineage-dm1q`, `tag` = `lineage-dm1q-r1`): it publishes
every hash the set pins whose remote.txt line names
`gh:DeathThoughts/OneOS-test:lineage-dm1q-r1`, after checking each file's
SHA-256.

## Lineage's vendor HALs

The image carries the S23 build's own HALs only in the partitions OneOS does
not use, and they would not help anyway:

- **Power and fingerprint**: Lineage's register the same AIDL names that One
  UI's HALs already hold in the shared servicemanager (`IPower/default` v7,
  `IFingerprint/default` v4). The guest's framework therefore already reaches
  Samsung's HALs; Lineage's are not run, and a second instance of those names
  must not be started (docs/dead-ends.md).
- **The four `vendor.lineage.*` HALs** (health charge control, livedisplay,
  powershare, touch) have no Samsung counterpart. They are a possible later
  step: they would have to run from the guest session, need a VINTF
  declaration and an SELinux domain One UI's policy lacks, and the `/sys`
  nodes they change would have to be restored on the return to One UI.
  Nothing of this is done.

## What to look at in the first session

- `bootstrap/linker64` has SVE/SME code paths, and the SM8550 has no SVE. In
  the OnePlus 15 build these were loader routines run only when the CPU
  reports the feature; not yet checked in this build.
- MysticGSI moved `com.android.hardware.biometrics.fingerprint.virtual.apex`
  from `system_ext/apex` to `system/apex` (the same file).
- The version name shows "Ported.Using.MysticGSI.Tool" / "Lineageos 17.0"
  (cosmetic, from MysticGSI's generic props).
