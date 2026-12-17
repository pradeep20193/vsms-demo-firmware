#!/usr/bin/env python3
"""Dummy copy of RE VSW 1.0.3 (L1A / C6) for the VSMS intake UAT. HW revisions: 1.0 except OBC 5.4 and BLE 2.36 (the ECU models use a two-part HW format; real R.2/4.5.1/010000/28213/NA are logged as a finding). No real firmware: same file
names, kinds and sizes, deterministic dummy bytes. Each build gets manifest.json + <file>.sha256
(the VSMS intake contract) next to the original-style files (.crc as the supplier gives it)."""
import hashlib, json, os, sys, zipfile, zlib, io
OUT = sys.argv[1] if len(sys.argv) > 1 else "VSW-1.0.3-dummy"
# comp, ecu, slot, version, hw, way, files[(name, size, kind)]
BUILDS = [
 ("BMSAPP","BMS","APP","4.5.16","1.0","Git pull: GitHub release with assets",
  [("DEEP_DISCHARGE_FIX_HP_SAFE.hex",1176082,"hex"),("Deep_Discharge_Fix_CRC.crc",0,"crc:DEEP_DISCHARGE_FIX_HP_SAFE.hex")]),
 ("BMSBL","BMS","BL","10.4.0","1.0","Git pull: Git tag",
  [("Vector_BL_Updater_Maxwell_BMS_V10.4.0.hex",262144,"hex"),("Vector_BL_Updater_Maxwell_BMS_V10.4.0.crc",0,"crc:Vector_BL_Updater_Maxwell_BMS_V10.4.0.hex")]),
 ("MCUAPP","MCU","APP","5.13.7","1.0","Push-in: GitHub Actions with push-in token",
  [("EV_CPME6Tc_SW_F_VBOOT_05_13_07_260608_131305.hex",1534686,"hex"),("EV_CPME6Tc_SW_F_VBOOT_05_13_07_260608_131305.crc",0,"crc:EV_CPME6Tc_SW_F_VBOOT_05_13_07_260608_131305.hex")]),
 ("EHBLAPP","EHBL","APP","010201","1.0","Git webhook: GitHub release event",
  [("ESCL_S32K_1626.hex",384331,"hex"),("FlashDrv.hex",2693,"hex"),("FlashDrv.crc",0,"crc:FlashDrv.hex")]),
 ("EHBLBL","EHBL","BL","3925","1.0","Push-in: curl from Cloud Shell with push-in token",
  [("MQ_FBL.hex",118020,"hex")]),
 ("HUAPP","HU","APP","1.4.29","1.0","GAR pull: generic package",
  [("HU_Application_v1.4.29.bin",3670016,"bin"),("29398_RE_L1A_Release notes_01.04.29.pdf",94630,"pdf")]),
 ("HUBL","HU","BL","1.0.0","1.0","GAR pull: generic package",
  [("HU_Bootloader_v1.0.0.bin",3670016,"bin")]),
 ("OBCAPP","OBC","APP","V257.9.3","5.4","GAR webhook: Pub/Sub push",
  [("UDS_V257.9.3_HW5.4_18_05_26_17_26_BL3.3.bin",123200,"bin")]),
 ("VCUBCMAPP","BCM","APP","4.5.10","1.0","GAR webhook: Pub/Sub push",
  [("4510_451008_K3_VCU_APP_BUILD_M7_0.hex",1493641,"hex")]),
 ("VCUBCMBL","BCM","BL","3.2.1","1.0","GAR pull: Docker image",
  [("K3_BCM_BL_3.2.1.hex",422518,"hex")]),
 ("VCUBLE","BLE","APP","2.3.0","2.36","Emergency intake: Drive link + SHA-256 (two admins)",
  [("BLE_FLASHING_PACK_2_3_0.zip",0,"blezip")]),
]
def stream(seed, n):
    out, b = bytearray(), seed.encode()
    while len(out) < n:
        b = hashlib.sha256(b).digest(); out += b
    return bytes(out[:n])
def ihex(data, base):
    L, up = [], None
    for off in range(0, len(data), 16):
        a = base + off
        if a >> 16 != up:
            up = a >> 16; r = bytes([2,0,0,4,up>>8,up&255]); L.append(":"+r.hex().upper()+f"{(-sum(r))&255:02X}")
        c = data[off:off+16]; r = bytes([len(c),(a>>8)&255,a&255,0])+c
        L.append(":"+r.hex().upper()+f"{(-sum(r))&255:02X}")
    L.append(":00000001FF"); return ("\r\n".join(L)+"\r\n").encode()
def hexfile(seed, target):  # Intel HEX text close to the original file size
    n = max(16, int(target / 2.81)); return ihex(stream(seed, n), 0x00400000)
def pdf(seed, target):
    body = b"%PDF-1.4\n% DUMMY - not a real document\n" + stream(seed, max(0, target-60)) + b"\n%%EOF\n"
    return body
def blezip(seed):
    z = io.BytesIO()
    with zipfile.ZipFile(z, "w", zipfile.ZIP_STORED) as f:
        f.writestr("BLE_FLASHING_PACK_2_3_0/firmware_mac_modified.hex", hexfile(seed+"a", 311489))
        f.writestr("BLE_FLASHING_PACK_2_3_0/Infineon_BT_Check_M7_0.hex", hexfile(seed+"b", 311489))
        f.writestr("BLE_FLASHING_PACK_2_3_0/BLE Flashing Document.pdf", pdf(seed+"c", 648023))
        f.writestr("BLE_FLASHING_PACK_2_3_0/README.txt", b"DUMMY pack for VSMS UAT. The real pack's .exe and .json are left out on purpose.\n")
    return z.getvalue()
summary = []
for comp, ecu, slot, ver, hw, way, files in BUILDS:
    d = os.path.join(OUT, ecu, slot, f"{comp}-{ver}"); os.makedirs(d, exist_ok=True)
    made, payload = [], {}
    for name, size, kind in files:
        seed = f"VSW1.0.3|{comp}|{ver}|{name}"
        if kind == "hex": data = hexfile(seed, size)
        elif kind == "bin": data = stream(seed, size)
        elif kind == "pdf": data = pdf(seed, size)
        elif kind == "blezip": data = blezip(seed)
        elif kind.startswith("crc:"):
            c = zlib.crc32(payload[kind[4:]]) & 0xffffffff
            data = (", ".join(f"0x{b:02X}" for b in c.to_bytes(4,"big")) + " ").encode()
        payload[name] = data
        open(os.path.join(d, name), "wb").write(data)
        h = hashlib.sha256(data).hexdigest()
        open(os.path.join(d, name + ".sha256"), "w").write(f"{h}  {name}\n")
        made.append({"name": name, "sha256": h, "size": len(data)})
    man = {"component": comp, "ecu": ecu, "slot": slot, "version": ver, "hwRevision": hw,
           "vehicleSoftware": "RE-CFG1-L1A-VSW-1.0.3", "model": "C6", "files": made, "demo": True, "variant": "good"}
    open(os.path.join(d, "manifest.json"), "w").write(json.dumps(man, indent=2) + "\n")
    summary.append((comp, ver, hw, way, sum(f["size"] for f in made), d))
for s in summary: print("%-10s %-9s hw %-7s %8.2f MB  %s" % (s[0], s[1], s[2], s[4]/1e6, s[3]))
