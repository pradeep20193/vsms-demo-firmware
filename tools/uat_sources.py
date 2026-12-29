#!/usr/bin/env python3
"""Dummy software for the VSMS UAT (29 Dec 2026). No real firmware.
   python3 tools/uat_sources.py first|next|bad|bundles OUT
writes OUT/git/<tag>/<files> (tag folders joined with "__") and OUT/gar/<package>/<version>/<files>.
Git tag:  <ECU>/[<module>/]<software>/<region>/v<version>   e.g. MCU/application_sw/IN/v1.0.0   VSMS pattern: MCU/application_sw/*
GAR:      <package>/<version>                               e.g. vcu-som-reos/1.0.0"""
import hashlib, json, os, sys

def noise(seed, size):   # a readable first line, then a repeatable pattern
    out = [f"DUMMY FILE FOR THE VSMS UAT, NOT FIRMWARE. {seed}\n"]; h = seed; n = len(out[0])
    while n < size: h = hashlib.sha256(h.encode()).hexdigest(); out.append(h + "\n"); n += 65
    return "".join(out).encode()

def ihex(seed, base, size=4096):   # a valid Intel HEX file at `base`
    data = noise(seed, size)[:size]; out = []
    def rec(addr, kind, b): r = bytes([len(b), addr >> 8 & 255, addr & 255, kind]) + b; out.append(":" + r.hex().upper() + f"{-sum(r) & 255:02X}")
    rec(0, 4, (base >> 16).to_bytes(2, "big"))
    for i in range(0, len(data), 16): rec((base + i) & 0xFFFF, 0, data[i:i + 16])
    rec(0, 1, b""); return ("\n".join(out) + "\n").encode()

sha = lambda b: hashlib.sha256(b).hexdigest()
GIT = {  # path: (file stem, kind)
    "MCU/bootloader": ("mcu_boot", "hex"), "MCU/application_sw": ("mcu_app", "bin"),
    "OBC/bootloader": ("obc_boot", "hex"), "OBC/application_sw": ("obc_app", "bin"),
    "VCU/BCM/bootloader": ("bcm_boot", "hex"), "VCU/BCM/application_sw": ("bcm_app", "bin"), "VCU/BLE/ble_sw": ("ble_sw", "bin")}
GAR = {"vcu-som-reos": ("reos", "img", "RE.OS"), "vcu-som-b2c": ("b2c", "bin", "B2C"), "vcu-som-weather-app": ("weather_app", "apk", "Weather App")}

def sw(stem, kind, region, v):
    name = f"{stem}_{region}_v{v}.{kind}" if region else f"{stem}_v{v}.{kind}"
    return name, (ihex(name, 0x08000000) if kind == "hex" else noise(name, 32768))
def git(out, path, region, v, broken=False):
    stem, kind = GIT[path]; n, b = sw(stem, kind, region, v); s = "0" * 64 if broken else sha(b)
    out[f"git/{path}/{region}/v{v}"] = {n: b, "checksums.sha256": f"{s}  {n}\n".encode()}
def gar(out, pkg, v, broken=False):
    stem, kind, _ = GAR[pkg]; n, b = sw(stem, kind, "", v); s = "0" * 64 if broken else sha(b)
    out[f"gar/{pkg}/{v}"] = {n: b, f"{n}.sha256": f"{s}  {n}\n".encode()}
def som(out, v, env, parts):
    n = f"som_image_v{v}_{env}.bin"; b = noise(n, 65536); l = []
    for pkg, pv in parts.items():
        stem, kind, name = GAR[pkg]; l.append({"name": name, "version": pv, "sha256": sha(sw(stem, kind, "", pv)[1])})
    man = {"name": "SOM", "version": v, "environment": "Production" if env == "prod" else "UAT", "parts": l}
    out[f"gar/vcu-som-image/{v}-{env}"] = {n: b, f"{n}.sha256": f"{sha(b)}  {n}\n".encode(), "manifest.json": (json.dumps(man, indent=2) + "\n").encode()}
def bundle(out, where, name, v, items, env="UAT"):   # a finished bundle: files + manifest.json
    files, l = {}, []
    for app, (n, b), sv in items: files[n] = b; l.append({"id": app, "version": sv, "files": [{"name": n, "sha256": sha(b)}]})
    files["manifest.json"] = (json.dumps({"name": name, "version": v, "environment": env, "sw": l}, indent=2) + "\n").encode(); out[where] = files

def build(which):
    o = {}; P = lambda v: {"vcu-som-reos": v, "vcu-som-b2c": v, "vcu-som-weather-app": v}
    if which == "first":
        for p in GIT: git(o, p, "IN", "1.0.0")
        for p in GAR: gar(o, p, "1.0.0")
        som(o, "1.0.0", "uat", P("1.0.0")); som(o, "1.0.0", "prod", P("1.0.0"))
    elif which == "next":   # another region, found by the same wildcard
        for p in ("MCU/application_sw", "OBC/application_sw", "VCU/BCM/application_sw", "VCU/BLE/ble_sw"): git(o, p, "EU" if p.startswith("MCU") else "IN", "1.1.0")
        for p in ("vcu-som-b2c", "vcu-som-weather-app"): gar(o, p, "1.1.0")
        som(o, "1.1.0", "uat", {**P("1.1.0"), "vcu-som-reos": "1.0.0"}); som(o, "1.1.0", "prod", {**P("1.1.0"), "vcu-som-reos": "1.0.0"})
    elif which == "bad":
        git(o, "VCU/BCM/application_sw", "IN", "1.2.0", True); git(o, "OBC/application_sw", "IN", "3.5.0"); gar(o, "vcu-som-weather-app", "1.2.0", True)
        som(o, "1.2.0", "uat", {**P("1.1.0"), "vcu-som-reos": "9.9.9"})
    elif which == "bundles":   # finished bundles, for the way in "Finished, from outside"
        g = lambda p, r="IN", v="1.0.0": sw(*GIT[p], r, v)
        bundle(o, "git/bundles/BLE_BCM/v2.0.0", "BLE_BCM", "2.0.0", [("VCU01_BOOTLOADER", g("VCU/BCM/bootloader"), "1.0.0"), ("VCU01_APPLICATION", g("VCU/BCM/application_sw"), "1.0.0"), ("VCU01_BLE_SW", g("VCU/BLE/ble_sw"), "1.0.0")])
        bundle(o, "git/bundles/MCU_OBC/v2.0.0", "MCU_OBC", "2.0.0", [("MCU01_BOOTLOADER", g("MCU/bootloader"), "1.0.0"), ("MCU01_APPLICATION", g("MCU/application_sw"), "1.0.0"), ("OBC01_BOOTLOADER", g("OBC/bootloader"), "1.0.0"), ("OBC01_APPLICATION", g("OBC/application_sw"), "1.0.0")])
        for env in ("uat", "prod"): n = f"som_image_v1.0.0_{env}.bin"; bundle(o, f"gar/bundle-som/2.0.0-{env}", "SOM", "2.0.0", [("VCU01_SOM", (n, noise(n, 65536)), "1.0.0")], "Production" if env == "prod" else "UAT")
    else: sys.exit("say first, next, bad or bundles")
    return o

if __name__ == "__main__":
    which, out = sys.argv[1], sys.argv[2]
    for path, files in build(which).items():
        kind, rest = path.split("/", 1); d = os.path.join(out, kind, rest.replace("/", "__") if kind == "git" else rest); os.makedirs(d, exist_ok=True)
        for n, b in files.items(): open(os.path.join(d, n), "wb").write(b)
        print(kind, rest)
