#!/usr/bin/env python3
"""Make one demo build for the VSMS intake UAT (dummy files, no real code).

Tag format: <COMPONENT>-<VERSION>[-hw<REV>][-<variant>]
  e.g. BMSAPP-1.0.0.0   BMSAPP-1.1.0.0-hw2.0   ABSAPP-1.2.0.0-badsha
Components, file kinds, sizes and the way each one reaches VSMS: components.json.
Variants (each must be caught by VSMS):
  good (default)  payload file(s) + manifest.json + one .sha256 per payload file
  badsha          the .sha256 files and the manifest carry a wrong digest
  nomanifest      no manifest.json
  badversion      manifest version does not match the dotted-number format
  wronghw         manifest names HW revision 9.9 (not on any branch)
  republish       same version, different bytes (conflict test: publish after the good one)
  nosig           manifest says the build is unsigned
Big files (e.g. SOMREOS, 700 MB) are written in 1 MiB chunks; nothing is held whole in memory.
Output: dist/<COMPONENT>/<VERSION>/ ; prints one JSON line describing the build.
"""
import hashlib, json, os, re, sys

CHUNK = 1 << 20

def seed_block(comp, version, hw, salt):
    seed = f"{comp}|{version}|{hw}|{salt}".encode()
    out, block = bytearray(), seed
    while len(out) < CHUNK:
        block = hashlib.sha256(block).digest()
        out += block
    return bytes(out[:CHUNK])

def write_payload(path, size, block):
    """Deterministic bytes: the seed block with an 8-byte chunk counter in front of each chunk."""
    h = hashlib.sha256()
    with open(path, "wb") as f:
        left, i = size, 0
        while left > 0:
            chunk = (i.to_bytes(8, "big") + block[8:])[:min(CHUNK, left)]
            f.write(chunk); h.update(chunk)
            left -= len(chunk); i += 1
    return h.hexdigest()

def write_hex(path, size, block, base=0x08000000):
    data = block[:size]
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
    body = ("\n".join(lines) + "\n").encode()
    open(path, "wb").write(body)
    return hashlib.sha256(body).hexdigest()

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
    outdir = os.path.join("dist", comp, version)
    os.makedirs(outdir, exist_ok=True)
    block = seed_block(comp, version, hw, "republish" if variant == "republish" else "")
    files = []
    for kind, size in c["files"]:
        ext, _, label = kind.partition(":")
        stem = f"{comp}_{label}" if label else comp
        fname = f"{stem}_{version}_HW{hw}.{ext}"
        path = os.path.join(outdir, fname)
        digest = write_hex(path, size, block) if ext == "hex" else write_payload(path, size, block)
        shown = ("0" * 64) if variant == "badsha" else digest
        open(path + ".sha256", "w").write(f"{shown}  {fname}\n")
        files.append({"name": fname, "sha256": shown, "size": os.path.getsize(path), "real": digest})
    if variant != "nomanifest":
        man = {
            "component": comp, "name": c["name"], "ecu": c["ecu"], "ecuModel": c["model"],
            "version": "v" + version + "-beta" if variant == "badversion" else version,
            "hwRevision": "9.9" if variant == "wronghw" else hw,
            "files": [{k: f[k] for k in ("name", "sha256", "size")} for f in files],
            "signed": False if variant == "nosig" else None,
            "demo": True, "variant": variant,
        }
        man = {k: v for k, v in man.items() if v is not None}
        open(os.path.join(outdir, "manifest.json"), "w").write(json.dumps(man, indent=2) + "\n")
    print(json.dumps({"component": comp, "version": version, "hw": hw, "variant": variant,
                      "way": c["way"], "dir": outdir,
                      "files": [{"name": f["name"], "size": f["size"], "sha256": f["real"]} for f in files]}))

if __name__ == "__main__":
    if len(sys.argv) != 2:
        sys.exit(__doc__)
    main(sys.argv[1])
