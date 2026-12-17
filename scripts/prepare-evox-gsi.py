#!/usr/bin/env python3
"""Create a guest-only image from the pinned donor; never mount or flash it."""
import argparse
import hashlib
import os
from pathlib import Path
import shutil
import subprocess
import tempfile

RAW_SHA = "e5a0b0c167e3bcbfda2b184a837ac5549145e24661cc87d36a487dee3fcc7993"
RAW_SIZE = 3352383488
# PHH's full-device administrative paths are not compatible with a shared kernel.
# Remove the known entry points and TrebleApp, not Evolution X's customization.
REMOVE = {
    "/system/bin/phh-ota": "73a387c0fd067cda7b57547230183fc581ce01c309d526a81b2db36ed9b5f9ed",
    "/system/bin/ota.sh": "f61786478b084ccdc8cd72ca70825db6074456b86bee2aaa5703e10bf31fb754",
    "/system/bin/phh-on-boot.sh": "32574e8ee00a6feb3d1fd80c97bf6d100bc4b0ea07ab8bd5c90254b51f87e85f",
    "/system/bin/phh-on-data.sh": "d662c9a1a41fe8e3d13b86b0053b9b9a91aaaa4c29f4188269ea751dcca900f2",
    "/system/bin/phh-device-props.sh": "f51ddd9de61cbab1bff04237bccab57ccb392b86b80dad135e932417cb5edc41",
    "/system/bin/phh-prop-handler.sh": "9e0d1ec51a1e7d9fa815e1e903685b96990b3fdbfe664353bdea9d9e8dd3a596",
    "/system/bin/resetprop_phh": "f45ce8bf2cd115f8b4e64267dd9b3d79272301054fd0ef9ccccb8090050ff653",
    "/system/etc/init/phh-ota.rc": "6c60b525b5e533223b108426c171a8d11f1b09aafd52bab869ec1c5d50ee8f84",
    "/system/priv-app/TrebleApp/TrebleApp.apk": "b9abb96de12b1f2e019614f6b19d7106bdd9d6671fa68a834b8707bfd87b9339",
}
PRESERVE = {
    "/system/bin/vold": "cc6561d96d713a2f18cca06cf4445e198014dff2405b210ce649ea0589ae8921",
    "/system/lib64/service.incremental.so": "03fdc0558874b1396558aa2a424d322895837bb8458b469d44a6a77c5d8b4df7",
    "/system/framework/services.jar": "84059b949e1eed9f485d19beb58a98ea0333b738c0d156168bd0742f0e3a7ecd",
    "/system/framework/framework.jar": "9a3207545477fc57967c4e5cb3f4fa3d1cc2b35b98b781d1c6bc09abf4da5d6a",
    "/system/apex/com.android.crashrecovery.apex": "17981e6268569ff8e72cd5d7478b2787ddfb5308bf5e4d790617f17bfb137966",
}


def sha(path):
    with path.open("rb") as stream:
        return hashlib.file_digest(stream, "sha256").hexdigest()


def debugfs(tool, image, command, write=False):
    args = [tool]
    if write:
        args.append("-w")
    args += ["-R", command, str(image)]
    env = dict(os.environ, E2FSPROGS_FAKE_TIME="1796083200")
    return subprocess.run(args, env=env, capture_output=True, text=True, check=True)


def verify_file(tool, image, path, expected, temp):
    target = temp / "file"
    target.unlink(missing_ok=True)
    debugfs(tool, image, f"dump {path} {target}")
    if not target.is_file() or sha(target) != expected:
        raise ValueError(f"unexpected contents of {path}")


def build(source, output, tool, checker):
    if not source.is_file() or source.is_symlink():
        raise ValueError("donor must be a regular file")
    if source.stat().st_size != RAW_SIZE or sha(source) != RAW_SHA:
        raise ValueError("donor does not match pinned original")
    if output.exists() or output.is_symlink():
        raise ValueError("output must not exist")
    output.parent.mkdir(parents=True, exist_ok=True)
    with tempfile.TemporaryDirectory(prefix="evox-verify-") as work, \
            tempfile.TemporaryDirectory(prefix=".evox-image-", dir=output.parent) as staging:
        temp = Path(work)
        result = Path(staging) / "system.raw"
        for path, expected in REMOVE.items():
            verify_file(tool, source, path, expected, temp)
        shutil.copyfile(source, result)
        for path in REMOVE:
            debugfs(tool, result, f"rm {path}", write=True)
            parent, name = path.rsplit("/", 1)
            listing = debugfs(tool, result, f"ls -p {parent}").stdout
            entries = [line.split("/")[5] for line in listing.splitlines() if line.count("/") >= 6]
            if not entries or name in entries:
                raise ValueError(f"failed to remove {path}")
            print("Removed full-device entry point", path)
        for path, expected in PRESERVE.items():
            verify_file(tool, result, path, expected, temp)
        subprocess.run([checker, "-fn", str(result)], check=True)
        if result.stat().st_size != RAW_SIZE or sha(source) != RAW_SHA:
            raise ValueError("source changed or unexpected output size")
        print("Guest candidate raw SHA-256:", sha(result))
        # Do not overwrite even on a concurrent build. Both paths are on the same FS.
        os.link(result, output)


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--source", type=Path, required=True)
    p.add_argument("--output", type=Path, required=True)
    p.add_argument("--debugfs", default="debugfs")
    p.add_argument("--e2fsck", default="e2fsck")
    a = p.parse_args()
    build(a.source.absolute(), a.output.absolute(), a.debugfs, a.e2fsck)


if __name__ == "__main__":
    main()
