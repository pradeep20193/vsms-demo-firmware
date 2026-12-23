#!/usr/bin/env python3
"""Turn a filled "Upload ECU software" form (a GitHub issue) into a build folder for a release.

Usage: upload_form.py <event.json> <outdir>
Writes the files, one .sha256 per file and manifest.json into <outdir>, and prints one JSON line:
{"ok": bool, "tag": ..., "errors": [...], "notes": [...], "files": [...]}
The form text is untrusted: it is only ever read here, never passed to a shell.
"""
import datetime, hashlib, io, json, os, re, sys, urllib.request, zipfile

ROOT = os.path.join(os.path.dirname(os.path.abspath(__file__)), "..")

LABELS = {"SW component": "component", "Version": "version", "HW revision": "hw", "SW branch": "branch",
          "Software files": "files", "SHA-256 from the supplier": "sha", "Flash start address": "address",
          "Release notes": "notes", "What changed": "changes", "Works with and flash order": "works"}
PAYLOAD = {".bin", ".hex", ".s19", ".srec", ".img"}
ALLOWED = PAYLOAD | {".crc", ".pdf", ".docx", ".txt"}
MAX_FILE, MAX_TOTAL = 26 * 2**20, 200 * 2**20
LINK = re.compile(r"https://github\.com/(?:user-attachments/(?:files|assets)|[\w.-]+/[\w.-]+/files)/[\w./%-]+")
SECRET = re.compile(rb'PRIVATE KEY-----|"private_key"|AKIA[0-9A-Z]{16}')


def fields(body):
    out, key = {}, None
    for line in (body or "").replace("\r\n", "\n").split("\n"):
        m = re.fullmatch(r"### (.+?)\s*", line)
        if m and m[1] in LABELS and LABELS[m[1]] not in out:
            key = LABELS[m[1]]
            out[key] = []
        elif key:
            out[key].append(line)
    vals = {k: "\n".join(v).strip() for k, v in out.items()}
    return {k: "" if v == "_No response_" else v for k, v in vals.items()}


def fetch(url):
    req = urllib.request.Request(url, headers={"User-Agent": "sw-upload"})
    with urllib.request.urlopen(req, timeout=60) as r:
        data = r.read(MAX_FILE + 1)
    if len(data) > MAX_FILE:
        raise ValueError("the file is larger than 25 MB")
    return data


def safe_name(name):
    # GitHub changes spaces and brackets in asset names, which would break the manifest: do it here, visibly.
    return re.sub(r"[^A-Za-z0-9._-]+", "_", os.path.basename(name.replace("\\", "/"))).lstrip(".")


def link_name(text, url):
    m = re.search(r"\[([^\]]+)\]\(" + re.escape(url), text)
    return m[1] if m else url.rsplit("/", 1)[-1]


def ecu_of(comp):
    ecus = json.load(open(os.path.join(ROOT, "ecus.json")))
    return next((e for k, e in ecus.items() if not k.startswith("_") and comp in e["components"]), None)


def build(body, outdir, people, get=fetch, issue=None):
    """people: everyone behind this request (who opened the form, who sent or edited it). All must be owners."""
    err, notes, made = [], [], {}
    f = fields(body)
    comp = f.get("component", "").split(" - ")[0].strip()
    comps = json.load(open(os.path.join(ROOT, "components.json")))
    ecu = ecu_of(comp)
    if comp not in comps or not ecu:
        return {"ok": False, "tag": None, "errors": ["Pick a SW component from the list."], "notes": [], "files": []}
    owners = {o.lower() for o in ecu["owners"]}
    if not people or not all(p.lower() in owners for p in people):  # before any file is opened
        return {"ok": False, "refused": True, "tag": None, "notes": [], "files": [],
                "errors": [f"Only the {ecu['name']} owner can upload {comp}. You can still view and download the files."]}
    version, hw = f.get("version", ""), f.get("hw", "")
    branch = f.get("branch", "") or "main"
    if not re.fullmatch(r"[A-Za-z0-9](?:[A-Za-z0-9._]{0,28}[A-Za-z0-9])?", version) or ".." in version:
        err.append("Version: use letters, numbers and dots only, for example 4.5.16.")
    if not re.fullmatch(r"[A-Za-z0-9][A-Za-z0-9._-]{0,19}", hw):
        err.append("HW revision: use letters, numbers and dots only, for example 1.0 or R.2.")
    if not re.fullmatch(r"[A-Za-z0-9][A-Za-z0-9 ._-]{0,39}", branch):
        err.append("SW branch: use letters, numbers, spaces, dots and dashes only.")
    address = f.get("address", "")
    if address and not re.fullmatch(r"0x[0-9A-Fa-f]{1,8}", address):
        err.append("Flash start address: write it like 0x08010000.")
    sha = f.get("sha", "").lower()
    if sha and not re.fullmatch(r"[0-9a-f]{64}", sha):
        err.append("SHA-256 from the supplier: it must be 64 characters, 0-9 and a-f.")

    def add(name, data):
        new = safe_name(name)
        ext = os.path.splitext(new)[1].lower()
        if new.lower() == "manifest.json":
            err.append("Leave manifest.json out of the zip: it is written from this form.")
        elif ext not in ALLOWED:
            err.append(f"`{new}`: this file type is not allowed.")
        elif SECRET.search(data):
            err.append(f"`{new}`: it looks like it contains a secret key. Remove the key and tell the SW owner.")
        elif not data:
            err.append(f"`{new}` is empty.")
        elif new.lower() in (n.lower() for n in made):
            err.append(f"`{new}` is in the upload twice.")
        else:
            made[new] = data
            if new != os.path.basename(name.replace("\\", "/")):
                notes.append(f"Renamed to `{new}`: spaces and special characters are not kept in file names.")

    zips = LINK.findall(f.get("files", ""))
    if not zips:
        err.append("Software files: add one .zip.")
    total = 0
    for url in zips:
        try:
            z = zipfile.ZipFile(io.BytesIO(get(url)))
            for i in z.infolist():
                if i.is_dir() or "__MACOSX" in i.filename:
                    continue
                total += i.file_size
                if total > MAX_TOTAL:
                    raise ValueError("the unzipped files are larger than 200 MB")
                add(i.filename, z.read(i))
        except zipfile.BadZipFile:
            err.append("Software files: this is not a valid .zip.")
        except Exception as e:  # download or size problem: say so, never crash without an answer
            err.append(f"Software files: {str(e)[:150]}.")
    payload = [n for n in made if os.path.splitext(n)[1].lower() in PAYLOAD]
    if zips and not payload and not err:
        err.append("The zip has no .bin or .hex file.")
    if any(n.lower().endswith((".bin", ".img")) for n in payload) and not address:
        err.append("Flash start address is needed, because the zip has a .bin file.")
    for url in LINK.findall(f.get("notes", "")):
        try:
            add(link_name(f["notes"], url), get(url))
        except Exception as e:
            err.append(f"Release notes: {str(e)[:150]}.")

    digest = {n: hashlib.sha256(d).hexdigest() for n, d in made.items()}
    if sha and re.fullmatch(r"[0-9a-f]{64}", sha):
        if sha in (digest[n] for n in payload):
            notes.append("The supplier's SHA-256 matches.")
        elif payload:
            err.append("The supplier's SHA-256 does not match any .bin or .hex in the zip. The file may have changed on the way.")
    tag = f"{comp}-{version}"
    if err:
        return {"ok": False, "tag": None, "errors": err, "notes": notes, "files": []}

    os.makedirs(outdir, exist_ok=True)
    listed = []
    for n, d in made.items():
        open(os.path.join(outdir, n), "wb").write(d)
        open(os.path.join(outdir, n + ".sha256"), "w").write(f"{digest[n]}  {n}\n")
        listed.append({"name": n, "sha256": digest[n], "size": len(d), "role": "payload" if n in payload else "document"})
    man = {"component": comp, "name": comps[comp]["name"], "ecu": comps[comp]["ecu"], "ecuModel": comps[comp]["model"],
           "version": version, "hwRevision": hw, "swBranch": branch, "flashStartAddress": address or None,
           "supplierSha256": sha or None, "changes": f.get("changes", "")[:4000], "worksWith": f.get("works", "")[:2000] or None,
           "uploadedBy": people[0], "uploadedAt": datetime.datetime.now(datetime.timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ"),
           "form": issue, "files": listed, "demo": True}
    man = {k: v for k, v in man.items() if v is not None}
    open(os.path.join(outdir, "manifest.json"), "w").write(json.dumps(man, indent=2) + "\n")
    return {"ok": True, "tag": tag, "errors": [], "notes": notes, "files": [{"name": x["name"], "sha256": x["sha256"]} for x in listed]}


if __name__ == "__main__":
    event = json.load(open(sys.argv[1]))
    i = event["issue"]
    print(json.dumps(build(i.get("body"), sys.argv[2], [i["user"]["login"], event["sender"]["login"]], issue=i["number"])))
