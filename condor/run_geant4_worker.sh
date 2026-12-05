#!/usr/bin/env bash
# External: ONE serial transport process. Internal: ONE complete campaign, CPUS serial processes.
# No private/Jupyter filesystem is needed here.
set -Eeuo pipefail
# The site's execute.sh ignores our exit code and uploads whatever exists under the declared names,
# so a failure must remove them (the list is filled only after the names are validated).
declared=()
trap 'rm -f -- ${declared[@]+"${declared[@]}"}; printf "WORKER FAILED at line %s; retrieve stdout/stderr with cygno_htc -f JOBID CE.\n" "$LINENO" >&2' ERR
[[ $# == 5 ]] || { echo 'Expected assets SHA256, gamma|neutron campaign primaries seed, or internal campaign primaries cpus' >&2; exit 2; }
ASSET_SHA=$1 PARTICLE=$2 SAMPLE=$3 EVENTS=$4 SEED=$5 CPUS=$5
[[ $ASSET_SHA =~ ^[a-f0-9]{64}$ && $SAMPLE =~ ^[a-zA-Z0-9_-]+$ && $EVENTS =~ ^[1-9][0-9]*$ && $SEED =~ ^[1-9][0-9]*$ ]]
[[ $PARTICLE == gamma || $PARTICLE == neutron || $PARTICLE == internal ]]
[[ ! -e runtime && ! -e "$SAMPLE" && ! -e "$SAMPLE.tar" && ! -e "$SAMPLE.tar.gz" ]]
declared=("$SAMPLE.tar" "$SAMPLE.tar.sha256" "$SAMPLE.tar.gz" "$SAMPLE.tar.gz.sha256")
# One presigned PUT per output; S3 single PUTs are normally capped at 5 GB.
MAX_ARCHIVE_BYTES=${CYGNO_MAX_ARCHIVE_BYTES:-4000000000}
[[ $MAX_ARCHIVE_BYTES =~ ^[1-9][0-9]*$ ]]
printf '%s  worker-assets.tar\n' "$ASSET_SHA" | sha256sum -c -
# Archive produced and checksummed by prepare; never unpack a substituted asset.
mkdir runtime
tar -xf worker-assets.tar -C runtime
export PYTHONDONTWRITEBYTECODE=1
export G4FORCENUMBEROFTHREADS=1 G4RUN_MANAGER_TYPE=Serial OMP_NUM_THREADS=1
export LD_LIBRARY_PATH="$PWD/runtime/lib${LD_LIBRARY_PATH:+:$LD_LIBRARY_PATH}"
# The site's execute.sh sources LCG_105 first: its python3 (likely 3.9), PYTHONPATH and Geant4 11.2
# dataset variables must not leak in. Every Python call below uses $PY; the runners start no Python children.
unset PYTHONPATH PYTHONHOME
for key in $(compgen -e | grep -E '^G4.*DATA$' || true); do unset "$key"; done
PY=
for candidate in python3 /usr/bin/python3; do
  found=$(command -v "$candidate") || { echo "Python candidate $candidate: not found"; continue; }
  version=$("$found" -c 'import sys; print(sys.version.split()[0])' 2>&1) || version="unusable ($version)"
  echo "Python candidate $found: $version"
  if "$found" -c 'import sys; sys.exit(sys.version_info < (3, 10))' 2>/dev/null; then PY=$found; break; fi
done
[[ -n $PY ]] || { echo 'No Python >= 3.10 among the candidates above (python3, /usr/bin/python3); the worker image is unusable.' >&2; exit 1; }
echo "Using Python $PY"
for binary in rdecay01 geometry_quantities; do
  ldd "runtime/build/$binary" > "$binary.ldd"
  if grep -q 'not found' "$binary.ldd"; then
    cat "$binary.ldd" >&2; echo 'Incompatible worker libraries/ABI; no Geant4 fallback allowed.' >&2; exit 1
  fi
done
for key in G4NEUTRONHPDATA G4LEDATA G4LEVELGAMMADATA G4RADIOACTIVEDATA G4PARTICLEXSDATA G4PIIDATA G4REALSURFACEDATA G4SAIDXSDATA G4ABLADATA G4INCLDATA G4ENSDFSTATEDATA G4CHANNELINGDATA; do
  export "$key=$PWD/runtime/datasets/$key"
done
"$PY" runtime/source/condor/assets.py check "$PWD/runtime"
if [[ $PARTICLE == internal ]]; then
  # Exit 0 only for a complete campaign: --archive refuses a partial one, and a failed decay preflight exits 1.
  "$PY" runtime/source/study/simulate.py \
    --config runtime/source/config/study/cygno-11x7-v4.json --build runtime/build --output "$SAMPLE" \
    --primaries "$EVENTS" --jobs "$CPUS" --output-mode compact --archive
  sha256sum -c "$SAMPLE.tar.gz.sha256"
  size=$(( $(wc -c < "$SAMPLE.tar.gz") ))
  if (( size > MAX_ARCHIVE_BYTES )); then
    rm -f -- "${declared[@]}"
    echo "ARCHIVE TOO LARGE: $SAMPLE.tar.gz is $size bytes > $MAX_ARCHIVE_BYTES (one presigned upload); nothing uploaded. Use fewer primaries, or run this campaign from the Jupyter terminal." >&2
    exit 1
  fi
  echo "SUCCESS: $SAMPLE.tar.gz and $SAMPLE.tar.gz.sha256 (complete verified internal campaign)"
  exit 0
fi
"$PY" runtime/source/external/study/simulate.py \
  --config "runtime/$PARTICLE.json" --build runtime/build --output "$SAMPLE" \
  --primaries "$EVENTS" --seed "$SEED" --output-mode compact
mkdir "$SAMPLE/worker"
cp -r worker-preflight "$SAMPLE/worker/"
cp rdecay01.ldd geometry_quantities.ldd runtime/requirements.json "$SAMPLE/worker/"
printf '%s  worker-assets.tar\n' "$ASSET_SHA" > "$SAMPLE/worker/assets.sha256"
# Preserve all probes, source snapshots, manifests, receipts, logs and ROOT data.
"$PY" runtime/source/condor/campaign_transfer.py pack "$SAMPLE" "$SAMPLE.tar"
echo "SUCCESS: $SAMPLE.tar and $SAMPLE.tar.sha256 (complete verified campaign)"
