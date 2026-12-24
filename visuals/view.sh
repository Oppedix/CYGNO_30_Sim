#!/bin/bash
# Open the detector in the interactive Geant4 (Qt) viewer.
# Usage: visuals/view.sh BUILD internal|external     (Geant4 environment active, WITH_GEANT4_UIVIS=ON)
set -e
if [ $# -ne 2 ] || { [ "$2" != internal ] && [ "$2" != external ]; }; then sed -n '2,3s/^# //p' "$0" >&2; exit 2; fi
here="$(cd "$(dirname "$0")" && pwd)"
build="$(cd "$1" && pwd)"
session="$(mktemp -d "${TMPDIR:-/tmp}/cygno-view.XXXXXX")"
trap 'rm -rf "$session"' EXIT
# rdecay01 executes vis.mac from its working directory.
ln -s "$here/macros" "$session/macros"
ln -s "$here/macros/interactive.mac" "$session/vis.mac"
cd "$session"
unset G4UI_USE_TCSH G4UI_USE_XM
G4UI_USE_QT=1 "$build/rdecay01" --mode "$2" --layout cygno-11x7-v1 --model cygno-optics-v5
