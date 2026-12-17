#!/usr/bin/env bash
# VSW 1.0.3 dummy builds into GAR (Cloud Shell): bash tools/gar_vsw.sh <COMP> [generic|docker]
# generic: one generic package <comp lowercase>, version = build version, every file uploaded
# docker : image <comp lowercase>:<version> in vsms-demo-docker with the files under /fw/
set -euo pipefail
COMP=$1; KIND=${2:-generic}; P=vsms-504810; L=us-central1
python3 tools/make_vsw103.py /tmp/vsw >/dev/null
DIR=$(ls -d /tmp/vsw/*/*/"$COMP"-* | head -1)
VER=$(python3 -c "import json;print(json.load(open('$DIR/manifest.json'))['version'])")
PKG=$(echo "$COMP" | tr 'A-Z' 'a-z')
if [ "$KIND" = generic ]; then
  for f in "$DIR"/*; do
    gcloud artifacts generic upload --project=$P --location=$L --repository=vsms-demo-generic \
      --package="$PKG" --version="$VER" --source="$f" --quiet
  done
  echo "uploaded $COMP $VER to vsms-demo-generic/$PKG"
else
  IMG=$L-docker.pkg.dev/$P/vsms-demo-docker/$PKG:$VER
  printf 'FROM scratch\nCOPY . /fw/\n' > "$DIR/Dockerfile.vsw"
  gcloud auth configure-docker $L-docker.pkg.dev --quiet >/dev/null 2>&1
  docker build -q -f "$DIR/Dockerfile.vsw" -t "$IMG" "$DIR" && docker push -q "$IMG"
  rm -f "$DIR/Dockerfile.vsw"; echo "pushed $IMG"
fi
