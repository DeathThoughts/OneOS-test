"""Make the guest framework reach the phone's fingerprint HAL whatever transport it uses.

The guest's FingerprintService picks its sensor adapter from
FingerprintSensorConfigurations.resetLockoutRequiresHardwareAuthToken: false
adds HidlToAidlSensorAdapter wrappers and asks hwservicemanager for the HIDL
2.1 IBiometricsFingerprint HAL, true adds the native AIDL sensor. ColorOS 17
reports false, and on a phone whose HAL is AIDL only (Samsung, Pixel, most
2023+ devices) the guest then logs "Fingerprint HAL not available" and
FingerprintUpdateActiveUserClient retries forever with a NullPointerException,
so the keyguard never offers fingerprint.

The flag is replaced with a question the phone answers: is
android.hardware.biometrics.fingerprint.IFingerprint/default registered? It is
on every AIDL HAL; on a HIDL-only phone the lookup returns null and the image's
own value is used, which is what that image shipped for its own HAL.

Two shapes of getProviders are known, and the patch is the same for both:
- `private`, `.locals 4`, the flag read into v3 (ColorOS 17, HyperOS);
- `public final`, `.locals 2`, the flag read into p1 (Galaxy S23 LineageOS 24
  20261210, R8). Writing p1 there is safe: the image's own code already
  overwrites p1 with the flag at that point, so the configurations argument is
  not read after it.
The method is found by its signature whatever its access flags. The scratch
register is a new local vN (`.locals N` becomes N+1, which renumbers the
p-registers); the patch is refused unless the scratch, the result register and
p1 all stay 4-bit registers after that, as invoke {vN}/{p1} and const/4 need.

Usage: guest_force_aidl_fingerprint.py <smali root dir>
Prints the smali_* directories (dex files) it changed, one per line.
"""
import os
import re
import sys

SIG = "getProviders(Landroid/hardware/fingerprint/FingerprintSensorConfigurations;)Ljava/util/List;"
METHODS = re.compile(r"(?ms)^\.method ([^\n]*)\n(.*?)^\.end method\n")
LOCALS = re.compile(r"\A(?:[ \t]*\n)*(?P<indent>[ \t]*)\.locals (?P<n>\d+)[ \t]*\n")

# The read sits in a different .line block per image (ColorOS 1201, HyperOS
# 1182); match the instruction, not its line number. The result register is
# v3 on ColorOS and HyperOS, p1 on the Galaxy S23 LineageOS 24 image (R8).
INVOKE = re.compile(
    r"(?m)^(?P<indent>[ \t]*)"
    r"invoke-virtual \{p1\}, Landroid/hardware/fingerprint/FingerprintSensorConfigurations;->"
    r"getResetLockoutRequiresHardwareAuthToken\(\)Z[ \t]*\n"
    r"(?:[ \t]*\n)?"
    r"(?P<move>[ \t]*)move-result (?P<reg>[vp]\d+)[ \t]*\n"
)
NEW = """{indent}# OneOS: the image's flag names its own HAL's transport (false = HIDL 2.1).
{indent}# Ask the phone instead: the AIDL instance is there on every AIDL HAL, and
{indent}# its absence leaves a HIDL image with the value it shipped.
{indent}const-string {tmp}, "android.hardware.biometrics.fingerprint.IFingerprint/default"

{indent}invoke-static {{{tmp}}}, Landroid/os/ServiceManager;->getService(Ljava/lang/String;)Landroid/os/IBinder;

{indent}move-result-object {tmp}

{indent}if-eqz {tmp}, :oneos_fingerprint_hidl

{indent}const/4 {reg}, 0x1

{indent}goto :oneos_fingerprint_transport

{indent}:oneos_fingerprint_hidl
{indent}invoke-virtual {{p1}}, Landroid/hardware/fingerprint/FingerprintSensorConfigurations;->getResetLockoutRequiresHardwareAuthToken()Z

{indent}move-result {reg}

{indent}:oneos_fingerprint_transport
"""


def register_number(reg, locals_count):
    """The register's number once .locals is locals_count (pK follows the locals)."""
    n = int(reg[1:])
    return n if reg[0] == "v" else locals_count + n


def find(root, rel_suffix):
    hits = [os.path.join(d, f) for d, _, fs in os.walk(root) for f in fs
            if os.path.join(d, f).endswith(rel_suffix)]
    if len(hits) != 1:
        sys.exit(f"expected exactly one {rel_suffix}, found {len(hits)}")
    return hits[0]


def main(root):
    rel = os.path.join("com", "android", "server", "biometrics", "sensors",
                       "fingerprint", "FingerprintService.smali")
    path = find(root, rel)
    src = open(path).read()
    methods = [m for m in METHODS.finditer(src) if m.group(1).split()[-1:] == [SIG]]
    if len(methods) != 1:
        sys.exit(f"{rel}: getProviders is not there once (found {len(methods)})")
    method = methods[0]
    body_start, body = method.start(2), method.group(2)
    loc = LOCALS.match(body)
    if not loc:
        sys.exit(f"{rel}: getProviders does not start with .locals")
    n = int(loc.group("n"))
    hits = list(INVOKE.finditer(body))
    if len(hits) != 1:
        sys.exit(f"{rel}: the getResetLockoutRequiresHardwareAuthToken read is not there once (found {len(hits)})")
    m = hits[0]
    reg, tmp = m.group("reg"), f"v{n}"
    # After the bump to n+1 locals: invoke-static {tmp}, invoke-virtual {p1}
    # and const/4 reg take 4-bit registers only.
    for r in (tmp, reg, "p1"):
        if register_number(r, n + 1) > 15:
            sys.exit(f"{rel}: getProviders has .locals {n}; {r} would be v{register_number(r, n + 1)}, "
                     "past the 4-bit registers the patch needs")
    new = NEW.format(indent=m.group("indent"), tmp=tmp, reg=reg)
    body = (body[:loc.start("n")] + str(n + 1) + body[loc.end("n"):m.start()]
            + new + body[m.end():])
    src = src[:body_start] + body + src[method.end(2):]
    open(path, "w").write(src)
    print("FingerprintService.getProviders: AIDL sensor when the AIDL HAL is registered, "
          "the image's flag otherwise", file=sys.stderr)
    print(os.path.relpath(path, root).split(os.sep)[0])


if __name__ == "__main__":
    main(sys.argv[1])
