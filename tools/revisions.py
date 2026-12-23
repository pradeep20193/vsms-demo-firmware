#!/usr/bin/env python3
"""Write REVISIONS.md: every uploaded revision of every ECU, with download links. Needs GH_TOKEN and GITHUB_REPOSITORY."""
import json, os, re, subprocess

ROOT = os.path.join(os.path.dirname(os.path.abspath(__file__)), "..")


def api(*args):
    return subprocess.run(["gh", "api", *args], capture_output=True, text=True, check=True).stdout


def cell(text, n=90):  # form text is untrusted: keep it on one line and out of the table's syntax
    t = re.sub(r"[|<>`@\[\]\\*_#]", " ", " ".join(str(text or "").split()))
    return (t[: n - 1] + "…") if len(t) > n else (t or "-")


def page(releases, manifest, ecus, comps, repo):
    rows = {}
    for r in releases:
        m = manifest(r)
        if r.get("draft") or not m or r["tag_name"] != f"{m.get('component')}-{m.get('version')}":
            continue  # test variants (badsha and so on) are not revisions
        rows.setdefault(m["component"], []).append((m.get("uploadedAt") or r["published_at"], r, m))
    known = {c: e["name"] for k, e in ecus.items() if not k.startswith("_") for c in e["components"]}
    groups = {}
    for c in rows:
        groups.setdefault(known.get(c) or comps.get(c, {}).get("ecu", "Other"), []).append(c)
    total = sum(len(v) for v in rows.values())
    out = ["# All uploaded revisions", "",
           f"{total} revisions, {len(rows)} SW components, {len(groups)} ECUs. Written by the upload form: do not edit. Dummy files only.", "",
           "Upload: " + " · ".join(f"[{e['name']}](https://github.com/{repo}/issues/new?template={e['form']})" for k, e in ecus.items() if not k.startswith("_")), ""]
    for g in sorted(groups):
        out += [f"## {g}", ""]
        for c in sorted(groups[g]):
            out += [f"### {c} · {comps.get(c, {}).get('name', c)}", "",
                    "| Version | HW | SW branch | Uploaded | By | Files | What changed |", "|---|---|---|---|---|---|---|"]
            for when, r, m in sorted(rows[c], key=lambda x: x[0], reverse=True):
                names = {f["name"] for f in m.get("files", [])}
                links = "<br>".join(f"[{a['name']}]({a['browser_download_url']})" for a in r["assets"] if a["name"] in names)
                out.append(f"| [{cell(m['version'])}]({r['html_url']}) | {cell(m.get('hwRevision'))} | {cell(m.get('swBranch'))} | {when[:10]} | "
                           f"{cell(m.get('uploadedBy'))} | {links or '-'} | {cell(m.get('changes'))} |")
            out.append("")
    return "\n".join(out)


if __name__ == "__main__":
    repo = os.environ["GITHUB_REPOSITORY"]
    releases = [r for p in json.loads(api("--paginate", "--slurp", f"repos/{repo}/releases?per_page=100")) for r in p]

    def manifest(r):
        a = next((a for a in r["assets"] if a["name"] == "manifest.json"), None)
        try:
            return a and json.loads(api("-H", "Accept: application/octet-stream", f"repos/{repo}/releases/assets/{a['id']}"))
        except (subprocess.CalledProcessError, ValueError):
            return None

    load = lambda n: json.load(open(os.path.join(ROOT, n)))
    open(os.path.join(ROOT, "REVISIONS.md"), "w").write(page(releases, manifest, load("ecus.json"), load("components.json"), repo))
