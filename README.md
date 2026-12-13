Set files of `lineage-dm1q` (LineageOS 24, the Galaxy S23's own nightly of
2026-12-10, dm1q), each named by its SHA-256, the name the OneOS app downloads it
under. Files larger than GitHub's per-file limit would be stored as
`<sha256>.part-NN` and joined in order (none here).

lineage-dm1q-r1: scripts/make-overlays.sh with ONEOS_GUEST_FP_CHAIN=1 and
ONEOS_GUEST_OWN_BIOMETRICS=1 on system.raw 7833f28f, then the telephony signal
gate and the One UI 9.5 camera files. The files it shares with lineage r22
(OneOSGuest.apk, Samsung Camera, the RROs and a few payloads) are already hosted
and are not here.

The owner publishes them as the release named after this branch (the part after
`set-files/`) by running the "Publish set files" workflow by hand with
set = lineage-dm1q; the workflow checks every file against the hash pinned in
`app-android/packages/lineage-dm1q.sha256` before anything is published.
