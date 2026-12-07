#!/usr/bin/env python3
"""Apply ONLY reviewed text resolutions to the pinned merge review.
Never commits or promotes an incomplete candidate.
"""
import pathlib, re, subprocess, tempfile

BASE = "69b9689c92079f96bf822f7783277eaa5969c04b"
UPSTREAM = "3b3b7ee8e3e2e3da11d9c4e881a9045102e7a012"

def git(*args):
    return subprocess.check_output(["git", *args])

assert git("rev-parse", "HEAD").decode().strip() == BASE
assert git("rev-parse", "MERGE_HEAD").decode().strip() == UPSTREAM

app = "app-android/app/src/"
full = app + "full/"
main = app + "main/"
model = "app-android/core/model/src/main/kotlin/com/fahadali/oneos/core/model/"
rules = {
    full+"kotlin/com/fahadali/oneos/ui/LastSessionActivity.kt": ["fork"],
    full+"res/values/strings_advanced.xml": ["both"],
    main+"kotlin/com/fahadali/oneos/ui/FindingsActivity.kt": ["fork"],
    main+"res/values-ru/strings.xml": ["fork","fork"],
    main+"res/values/strings.xml": ["fork","fork"],
    model+"Plain.kt": ["plain"],
    "app-android/guest/build.gradle.kts": ["guest"],
    "docs/download-images.md": ["both","both"],
    "scripts/patch-framework-camera.sh": ["both"],
    "scripts/test-guest-power-request.py": ["upstream"],
    # Retain the fork's existing policy; do not add an emergency sysrq reboot
    # without review of the entire host-return sequence.
    "switcher/assets/return_to_oneui.sh": ["fork"],
}
marker = re.compile(r"^<<<<<<< FORK\n(.*?)^=======\n(.*?)^>>>>>>> UPSTREAM\n", re.M | re.S)
for path, choices in rules.items():
    with tempfile.TemporaryDirectory() as directory:
        tmp = pathlib.Path(directory)
        for stage in (1,2,3):
            (tmp/str(stage)).write_bytes(git("show", f":{stage}:{path}"))
        proc = subprocess.run(["git","merge-file","-p","-L","FORK","-L","BASE","-L","UPSTREAM",
                               str(tmp/"2"),str(tmp/"1"),str(tmp/"3")],capture_output=True)
        assert proc.returncode == len(choices), (path,proc.returncode)
        source = proc.stdout.decode()
        hunks = list(marker.finditer(source))
        assert len(hunks) == len(choices), path
        for match, choice in reversed(list(zip(hunks, choices))):
            ours, theirs = match.group(1,2)
            if choice == "fork":
                replacement = ours
            elif choice == "upstream":
                replacement = theirs
            elif choice == "both":
                replacement = ours + theirs
            elif choice == "plain":
                assert "raw ext4 or erofs image" in ours and "damagedDownload(system)" in theirs
                replacement = ours.replace('"It may not have finished. Download $system again."', 'damagedDownload(system)')
            elif choice == "guest":
                assert 'versionCode = 188' in ours and 'manifestPlaceholders["knoxAuthority"]' in theirs
                replacement = ours + "".join(theirs.splitlines(keepends=True)[2:])
            else:
                raise ValueError(choice)
            source = source[:match.start()] + replacement + source[match.end():]
        assert not re.search(r"^(<<<<<<<|=======|>>>>>>>)", source, re.M), path
        if path.endswith(".xml"):
            import xml.etree.ElementTree as ET
            root = ET.fromstring(source)
            names = [(e.tag,e.get("name")) for e in root if e.get("name")]
            assert len(names) == len(set(names)), path
        if path.endswith("Plain.kt"):
            assert "fun damagedDownload(" in source, path
        pathlib.Path(path).write_text(source)
        subprocess.check_call(["git","add","--",path])
        print("Reviewed:",path)

# Fork deliberately removed direct reporting to upstream. Preserve deletion;
# reference checks for non-conflicting upstream additions remain required.
path = main+"kotlin/com/fahadali/oneos/report/ReportSender.kt"
assert b" 2\t" not in git("ls-files","-u","--",path)
subprocess.check_call(["git","rm","--",path])
print("Reviewed: retain fork report transport policy",path)
