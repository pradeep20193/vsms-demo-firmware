#!/usr/bin/env python3
"""Make one demo build for the VSMS intake test (dummy firmware, no real code).

Tag format: <COMPONENT>-<VERSION>[-hw<REV>][-<variant>]
  e.g. BMS01-1.0.0.0   BMS01-2.0.0.0-hw2.0   BL02-1.0.1.0-badsha
Variants (each must be caught by VSMS):
  good (default)  payload + manifest.json + .sha256
  badsha          the .sha256 and manifest carry a wrong digest
  nomanifest      no manifest.json
  badversion      manifest version does not match the dotted-number format
  wronghw         manifest names HW revision 9.9 (not on any branch)
  republish       same version, different bytes (conflict test: publish after the good one)
  nosig           marks the build as unsigned (for a component whose policy requires a signature)
Output: dist/<COMPONENT>/<VERSION>/ with the files to publish.
"""
import hashlib, json, os, re, sys

def payload_bytes(comp, version, hw, salt=""):
    seed = f"{comp}|{version}|{hw}|{salt}".encode()
    out, block = bytearray(), seed
    while len(out) < 16384:
        block = hashlib.sha256(block).digest()
        out += block
    return bytes(out[:16384])

def intel_hex(data, base=0x08000000):
    lines, upper = [], None
    for off in range(0, len(data), 16):
        addr = base + off
        if addr >> 16 != upper:
            upper = addr >> 16
            rec = bytes([2, 0, 0, 4, upper >> 8, upper & 0xFF])
            lines.append(":" + rec.hex().upper() + f"{(-sum(rec)) & 0xFF:02X}")
        chunk = data[off:off + 16]
        rec = bytes([len(chunk), (addr >> 8) & 0xFF, addr & 0xFF, 0]) + chunk
        lines.append(":" + rec.hex().upper() + f"{(-sum(rec)) & 0xFF:02X}")
    lines.append(":00000001FF")
    return ("\n".join(lines) + "\n").encode()

def main(tag):
    m = re.fullmatch(r"([A-Z0-9]+)-(\d+(?:\.\d+)+)((?:-hw[\d.]+)?)((?:-[a-z]+)?)", tag)
    if not m:
        sys.exit(f"tag {tag!r} does not match <COMPONENT>-<VERSION>[-hw<REV>][-<variant>]")
    comp, version, hwpart, varpart = m.groups()
    hw = hwpart[3:] if hwpart else "1.0"
    variant = varpart[1:] if varpart else "good"
    comps = json.load(open(os.path.join(os.path.dirname(__file__), "..", "components.json")))
    if comp not in comps:
        sys.exit(f"unknown component {comp}")
    c = comps[comp]
    data = payload_bytes(comp, version, hw, "republish" if variant == "republish" else "")
    ext = "hex" if c["payload"] == "hex" else "bin"
    body = intel_hex(data) if ext == "hex" else data
    fname = f"{comp}_{version}_HW{hw}.{ext}"
    digest = hashlib.sha256(body).hexdigest()
    shown = ("0" * 64) if variant == "badsha" else digest
    outdir = os.path.join("dist", comp, version)
    os.makedirs(outdir, exist_ok=True)
    open(os.path.join(outdir, fname), "wb").write(body)
    open(os.path.join(outdir, fname + ".sha256"), "w").write(f"{shown}  {fname}\n")
    if variant != "nomanifest":
        man = {
            "component": comp, "name": c["name"], "ecuModel": c["ecu_model"],
            "version": "v" + version + "-beta" if variant == "badversion" else version,
            "hwRevision": "9.9" if variant == "wronghw" else hw,
            "files": [{"name": fname, "sha256": shown, "size": len(body)}],
            "signed": False if variant == "nosig" else None,
            "demo": True, "variant": variant,
        }
        man = {k: v for k, v in man.items() if v is not None}
        open(os.path.join(outdir, "manifest.json"), "w").write(json.dumps(man, indent=2) + "\n")
    print(json.dumps({"component": comp, "version": version, "hw": hw, "variant": variant,
                      "target": c["target"], "dir": outdir, "sha256": digest}))

if __name__ == "__main__":
    if len(sys.argv) != 2:
        sys.exit(__doc__)
    main(sys.argv[1])
