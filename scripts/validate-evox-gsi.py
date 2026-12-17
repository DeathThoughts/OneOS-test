#!/usr/bin/env python3
"""Fail-closed host-side checks for the exact EvoX donor and candidate overlays."""
import argparse
import hashlib
from pathlib import Path
import re

RAW_SHA = "e5a0b0c167e3bcbfda2b184a837ac5549145e24661cc87d36a487dee3fcc7993"
RAW_SIZE = 3352383488
NATIVE = {
    "vold_patched": "04bd87113d352df43720b89b02b7d57eef41b072a673a96205df1edfaf3321af",
    "service.incremental_patched.so": "890fa2d5f4717aed6a625e487ff12da9349ac6f85e86f017a38fada402ebf692",
}


def digest(path):
    if not path.is_file() or path.is_symlink():
        raise ValueError(f"not a regular file: {path}")
    with path.open("rb") as stream:
        return hashlib.file_digest(stream, "sha256").hexdigest()


def check_image(image):
    if image.stat().st_size != RAW_SIZE or digest(image) != RAW_SHA:
        raise ValueError("unexpected raw GSI donor")
    with image.open("rb") as stream:
        stream.seek(1080)
        if stream.read(2) != b"\x53\xef":
            raise ValueError("expected ext4")
    print("Pinned raw donor verified:", RAW_SHA)


def check_overlays(root):
    required = (*NATIVE, "services_patched.jar", "framework_patched.jar",
                "telephony-common_patched.jar", "guards.txt", "crashrecovery_payload.img")
    for name in required:
        digest(root / name)
    for name, sha in NATIVE.items():
        if digest(root / name) != sha:
            raise ValueError(f"wrong native patch: {name}")
    guards = (root / "guards.txt").read_text()
    if "ONEOS_GUEST_OWN_BIOMETRICS:" in guards:
        raise ValueError("own biometrics are not permitted in this initial build")
    entries = {}
    for line in guards.splitlines():
        if not line.strip() or line.startswith("#"):
            continue
        match = re.fullmatch(r"([0-9a-f]{64})\s+\*?([A-Za-z0-9_.-]+)", line)
        if not match:
            raise ValueError(f"unexpected guard entry: {line}")
        sha, name = match.groups()
        if name in entries or digest(root / name) != sha:
            raise ValueError(f"duplicate or mismatched guard: {name}")
        entries[name] = sha
    for name in (*NATIVE, "services_patched.jar", "framework_patched.jar"):
        if name not in entries:
            raise ValueError(f"required guard not pinned: {name}")
    print("Candidate overlay hashes checked; this is not a boot or safety certification.")
    for path in sorted(root.iterdir()):
        if path.is_file():
            print(digest(path), path.name)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--image", required=True, type=Path)
    parser.add_argument("--overlays", type=Path)
    args = parser.parse_args()
    check_image(args.image)
    if args.overlays:
        check_overlays(args.overlays)


if __name__ == "__main__":
    main()
