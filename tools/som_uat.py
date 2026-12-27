#!/usr/bin/env python3
"""VCU UAT, 27 Dec 2026: the parts of the SOM and the SOM composite as dummy files, put into the demo GAR (vsms-demo-generic).
Run in Cloud Shell from a clone of this repo:  python3 tools/som_uat.py        (--make: only make the files, no upload)
Nothing here runs on a vehicle. Packages: vcu-b2c-sdk, vcu-android-app (what RE brings in), vcu-som (what the supplier sends back).
"""
import hashlib, json, os, subprocess, sys

def body(seed, size):
    out, b = bytearray(), seed.encode()
    while len(out) < size:
        b = hashlib.sha256(b).digest(); out += b
    return bytes(out[:size])
sha = lambda d: hashlib.sha256(d).hexdigest()

def part(pkg, name, ext, size, version, bad=False):
    data = body(f"{pkg}|{version}", size); fn = f"{pkg}_{version}.{ext}"; h = "0" * 64 if bad else sha(data)
    man = {"component": pkg, "name": name, "version": version, "hwRevision": "1.0", "files": [{"name": fn, "sha256": h, "size": size}], "demo": True}
    return pkg, version, {fn: data, fn + ".sha256": f"{h}  {fn}\n".encode(), "manifest.json": (json.dumps(man, indent=2) + "\n").encode()}, sha(data)

def som(version, env, reos, sdk, app, with_list=True):
    """env: uat / prod (the SDK inside has other certificates), prod2 = the supplier corrected the Production file"""
    parts = [("REOS", reos, None), ("B2C SDK", sdk, SHA.get(("vcu-b2c-sdk", sdk))), ("Android app", app, SHA.get(("vcu-android-app", app)))]
    data = body(f"vcu-som|{version}|{env}|{reos}|{sdk}|{app}", 3 << 20); fn = f"vcu-som_{version}_{env}.img"
    man = {"component": "vcu-som", "name": "SOM", "version": version, "environment": "PRODUCTION" if env.startswith("prod") else "UAT", "hwRevision": "1.0", "files": [{"name": fn, "sha256": sha(data), "size": len(data)}], "demo": True}
    if with_list: man["parts"] = [{k: v for k, v in (("name", n), ("version", v), ("sha256", h)) if v} for n, v, h in parts]
    return "vcu-som", f"{version}-{env}", {fn: data, fn + ".sha256": f"{sha(data)}  {fn}\n".encode(), "manifest.json": (json.dumps(man, indent=2) + "\n").encode()}, sha(data)

SHA, builds = {}, []
def add(b): SHA[(b[0], b[1])] = b[3]; builds.append(b)
add(part("vcu-b2c-sdk", "B2C SDK", "zip", 1 << 20, "2.0.0"))
add(part("vcu-android-app", "Android app", "apk", 1 << 20, "3.0.0"))
add(part("vcu-android-app", "Android app", "apk", 1 << 20, "3.1.0"))
add(part("vcu-android-app", "Android app", "apk", 1 << 20, "3.2.0", bad=True))      # fault: wrong checksum
add(som("1.0.0", "uat", "14.0.0", "2.0.0", "3.0.0"))
add(som("1.0.1", "uat", "14.0.0", "2.9.9", "3.0.0"))                   # fault: an SDK that VSMS never sent
add(som("1.0.2", "uat", "14.0.0", "2.0.0", "3.0.0", with_list=False))  # fault: no parts list
add(som("1.0.0", "prod", "14.0.0", "2.0.0", "3.0.0"))
add(som("1.1.0", "uat", "14.0.0", "2.0.0", "3.1.0"))
add(som("1.1.0", "prod", "14.0.0", "2.0.0", "3.0.0"))                  # fault: Production file with the old app
add(som("1.1.0", "prod2", "14.0.0", "2.0.0", "3.1.0"))
bad = 0
for pkg, version, files, _ in builds:
    d = os.path.join("dist", pkg, version); os.makedirs(d, exist_ok=True)
    for n, b in files.items(): open(os.path.join(d, n), "wb").write(b)
    if "--make" in sys.argv: print("made", pkg, version); continue
    r = subprocess.run(["gcloud", "artifacts", "generic", "upload", "--project=vsms-504810", "--location=us-central1", "--repository=vsms-demo-generic",
                        f"--package={pkg}", f"--version={version}", f"--source-directory={d}", "--quiet"], capture_output=True, text=True)
    ok = r.returncode == 0 or "ALREADY_EXISTS" in r.stderr or "already exists" in r.stderr
    bad += not ok; print("OK  " if ok else "FAIL", pkg, version, "" if ok else r.stderr.strip()[-300:], flush=True)
print("ALL DONE" if not bad else f"{bad} failed, send Claude the text above")
