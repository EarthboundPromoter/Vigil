#!/bin/sh
# Create a fresh package without the Windows speech libraries.
set -eu
cd "$(dirname "$0")"
case "$#:${1-}" in
    0:|1:--silent) ;;
    *) echo "Usage: $0 [--silent]" >&2; exit 2 ;;
esac
mkdir -p dist
out=$(mktemp -d dist/mac.XXXXXXXX)
zip -qj "$out/vigil.rpe" src/stub/autorun.py
mkdir "$out/vigil"
rsync -r --exclude natives --exclude __pycache__ --exclude '*.py[co]' \
    --exclude .DS_Store src/vigil/ "$out/vigil/"
if [ "${1-}" = --silent ]; then
    touch "$out/vigil/silent"
fi
echo "$out"
