# Official LineageOS dm1q guest handoff

Continue from branch `port/lineage-s23` in neguinmaisbrabo-design/OneOS-test,
draft PR https://github.com/DeathThoughts/OneOS-test/pull/87.

## Goal and source

Run the official Galaxy S23 dm1q LineageOS distribution as a OneOS guest.
Source nightly is lineage-24.0-20261210-nightly-dm1q-signed.zip.
Download from https://download.lineageos.org/devices/dm1q/builds.
Archive size is 1656224011 bytes, SHA-256
`6e2c5e0453bee7e479981e7306cbdf2d7040f3ba7c11fb7f24359d23684e301a`.

## Committed work

- scripts/extract-lineage-dm1q.py verifies that archive and extracts system,
  system_ext and product from Brotli block transfer lists. Requires Brotli.
  Validated with the actual official OTA.
- scripts/make-overlays.sh recognizes this build's exact vold, incremental
  library and crashrecovery CAPEX hashes. Commit 4c2a703e.
  Verified all patched bytes and independent rejection of three hash mismatches.
- docs/new-guest-systems.md describes the source and extraction.
- The earlier infiniti staging test was removed from the final diff.

## Local artifacts and verification

Workspace checkout is /workspace/oneos-lineage-s23.
Official archive is /workspace/scratch/dm1q/lineage.zip.
MysticGSI checkout is /workspace/scratch/dm1q/mysticgsi at
e9d0fd3dfcf016b42462be5bffc2b7acd956f305.
It built a merged ext4 image from the three guest partitions, using
--type=custom --no-debloat.
Image is under mysticgsi/out/lineage-dm1q-20261210/.
Size is 2244800512 bytes, SHA-256
`d9fa32cdc57d9e80415c2a679b0c7a69d7965bc8d216444e1559a84cf1ea94ea`.

The branch inherits an older biometric-write blocker from the fork.
The user explicitly wants upstream's independent guest enrollment.
Upstream OneOS 0.5.72 at 4f35567c removes that blocker and uses
guest_fp_own plus guest_face_own with isolated secure user 90.
Relevant patchers already match the branch. Reconcile the build pipeline
with upstream instead of restoring the old enrollment blocker.
Full runtime behavior also needs review when integrating that change.

A separate worktree /workspace/scratch/dm1q/oneos-0572 contains upstream
0.5.72 plus the same local dm1q vold table entry.
Its overlay build used ONEOS_GUEST_FP_CHAIN=1 and completed successfully.
Log is /tmp/oneos-dm1q-guards-0572-vold.log.
Outputs are /dev/shm/oneos-dm1q-work/guards-0572-vold.
Every guards.txt hash passed sha256sum -c.
Framework, services, telephony and injection reference checks report zero
missing oneos targets.
The generated vold registers gvld, its vendor service registration takes
the undeclared path, and framework and incremental lookups use gvld.
RescueParty's enable_rescue precedence and disable_rescue behavior were
read in this exact crashrecovery APEX and match guest_start.sh checks.

These large artifacts and /dev/shm outputs are local only. Recreate them
if the environment is replaced. Available disk space is limited.

## Remaining work

1. Integrate the current upstream independent-enrollment pipeline into this
   branch and validate through the normal builder.
2. Build and include the guest manager APK. The separate overlay run
   reported that OneOSGuest.apk was unavailable.
3. Finish device overlays and the complete package inventory, publish
   verified payloads, then register a distinct dm1q image and package set
   with measured pins in the model, root tables and catalog.
4. Build the app and run staging tests for the new dm1q image.
5. Test boot, independent fingerprint enrollment and return to One UI on
   physical SM-S911B hardware. No phone was connected during this work.

The PR stays draft pending integration and device validation.
