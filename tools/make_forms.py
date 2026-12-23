#!/usr/bin/env python3
"""Write one upload form per ECU from ecus.json. Run it after adding an ECU: python3 tools/make_forms.py"""
import json, os, re

os.chdir(os.path.join(os.path.dirname(os.path.abspath(__file__)), ".."))
comps, folder = json.load(open("components.json")), ".github/ISSUE_TEMPLATE/"
base = open(folder + "sw-upload.yml").read()
for key, e in json.load(open("ecus.json")).items():
    if key.startswith("_"):
        continue
    options = "".join(f"        - {c} - {comps[c]['name']}\n" for c in e["components"])
    t = re.sub(r"(?m)^name: .*$", f"name: Upload {e['name']} software", base, count=1)
    t = re.sub(r"(?m)^description: .*$", f"description: For the {e['name']} owner only. DEMO - dummy files only, this repository is public.", t, count=1)
    t = re.sub(r"(?m)^title: .*$", f'title: "[SW upload] {e["name"]} "', t, count=1)
    t = re.sub(r"(      options:\n)(?:        - .*\n)+", lambda m: m[1] + "        - Pick a SW component\n" + options, t, count=1)
    open(folder + e["form"], "w").write(t)
    print(folder + e["form"])
