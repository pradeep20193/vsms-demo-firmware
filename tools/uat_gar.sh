#!/usr/bin/env bash
# The GAR part of a UAT set: dummy files into vsms-demo-generic (dev project vsms-504810 only).
# Cloud Shell:  cd ~/vsms-demo-firmware && git pull && bash tools/uat_gar.sh first|next|bad|bundles
set -euo pipefail
cd "$(dirname "$0")/.."; out=$(mktemp -d); python3 tools/uat_sources.py "$1" "$out" >/dev/null
P=(--project=vsms-504810 --location=us-central1 --repository=vsms-demo-generic)
[ -d "$out/gar" ] || { echo "nothing for GAR in this set"; exit 0; }
for d in "$out"/gar/*/*/; do
  v=$(basename "$d"); p=$(basename "$(dirname "$d")")
  if gcloud artifacts versions describe "$v" --package="$p" "${P[@]}" >/dev/null 2>&1; then echo "there already: $p $v"; continue; fi
  gcloud artifacts generic upload "${P[@]}" --package="$p" --version="$v" --source-directory="$d" --quiet >/dev/null && echo "published: $p $v"
done
