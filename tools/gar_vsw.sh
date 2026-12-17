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
GVER=$(echo "$VER" | tr 'A-Z' 'a-z')   # GAR versions must be lowercase (V257.9.3 -> v257.9.3)
# GAR file names may not contain spaces: upload a copy with spaces turned into underscores
UP=/tmp/vsw-up/$COMP; rm -rf "$UP"; mkdir -p "$UP"
for f in "$DIR"/*; do b=$(basename "$f"); cp "$f" "$UP/${b// /_}"; done
if [ "$KIND" = generic ]; then
  for f in "$UP"/*; do
    gcloud artifacts generic upload --project=$P --location=$L --repository=vsms-demo-generic \
      --package="$PKG" --version="$GVER" --source="$f" --quiet
  done
  echo "uploaded $COMP $GVER to vsms-demo-generic/$PKG"
else
  IMG=$L-docker.pkg.dev/$P/vsms-demo-docker/$PKG:$GVER
  printf 'FROM scratch\nCOPY . /fw/\n' > "$DIR/Dockerfile.vsw"
  gcloud auth configure-docker $L-docker.pkg.dev --quiet >/dev/null 2>&1
  docker build -q -f "$DIR/Dockerfile.vsw" -t "$IMG" "$DIR" && docker push -q "$IMG"
  rm -f "$DIR/Dockerfile.vsw"; echo "pushed $IMG"
fi
