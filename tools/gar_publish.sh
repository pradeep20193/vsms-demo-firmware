#!/usr/bin/env bash
# Publish one demo build to Google Artifact Registry (generic repo vsms-demo-generic, dev project vsms-504810).
# Run in Cloud Shell from a clone of this repo:  bash tools/gar_publish.sh BU-1.0.0.0
set -euo pipefail
tag="$1"
out=$(python3 tools/make_demo.py "$tag"); echo "$out"
dir=$(echo "$out" | python3 -c 'import json,sys;print(json.load(sys.stdin)["dir"])')
comp=$(echo "$out" | python3 -c 'import json,sys;print(json.load(sys.stdin)["component"].lower())')
ver=$(echo "$out" | python3 -c 'import json,sys;print(json.load(sys.stdin)["version"])')
gcloud artifacts generic upload --project=vsms-504810 --location=us-central1 --repository=vsms-demo-generic \
  --package="$comp" --version="$ver" --source-directory="$dir"
