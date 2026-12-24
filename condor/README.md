# CNAF Tier1 queue submissions: external replicas and internal campaigns

The default detector is `cygno-optics-v5` (33 material contributions, 35 with
optional gas; [geometry](../docs/SINGLE_MODULE_GEOMETRY.md#v5-optics-windows-and-vessel)). One submission is one Condor job:

- **External** (sections 2–5): one job = one hall gamma or neutron replica, 1 CPU.
- **Internal** ([section 6](#6-internal-campaigns-one-job--one-complete-campaign)):
  one job = one complete 33-contribution campaign, `CYGNO_CPUS` CPUs (default 8).
  **Smoke and qualification campaigns only** (up to about 100k primaries per
  contribution); production internal campaigns run from the Jupyter terminal.

Both share the frozen assets of section 1. Rebuild and freeze new assets for the
copper vessel; use fresh internal and external campaigns. Existing campaign
artifacts and frozen replicas are immutable.

> **Status: not yet run on the real queue.** Neither the internal nor the external
> path has been submitted to the CNAF Tier1 queue yet; only the site commands
> themselves are proven (by another CYGNO production). The first real submission
> is the smoke test, and the first thing it checks is the worker's Python: the
> site's generated `execute.sh` sources LCG_105 (whose `python3` is 3.9.12)
> before our worker runs, so the worker uses the first of `python3`,
> `/usr/bin/python3` that is ≥3.10, with `PYTHONPATH`/`PYTHONHOME` and the LCG
> Geant4 dataset variables removed, and prints which one it chose. Whether the
> image's `/usr/bin/python3` qualifies is unverified. Other open risks: the size
> of `worker-assets.tar` (it holds the 2.1 GB of Geant4 datasets and travels with
> **every** job); the site uploader sends each output as one presigned PUT, which
> S3 normally caps at 5 GB (this site's limit is not known), which is why one internal job can only carry a
> campaign up to about 100k primaries per contribution, and why the size of a
> 1B-primary external replica tar also needs checking; whether an 8-CPU request
> is accepted; and the site wall-time, memory and scratch limits, none of which
> the generated `sub` requests (it sets only `request_cpus`). The site wrapper
> does not pass on the worker's exit code: a failed job still leaves the queue
> normally (see [section 3](#3-monitor-retrieve-diagnostics-cancel)).

This replaces the former native Condor workflow. It follows the three historically
working supplied scripts: `prepare_condor_assets.sh`, `run_geant4_worker.sh`, and
`subber_geant4.sh`. Submission **only** uses:

```bash
source /cvmfs/sft-cygno.infn.it/config/lib/subcreator.sh
source /cvmfs/sft-cygno.infn.it/config/cygno_htc -s "$CONFOUTPATH/sub" "$CE"
```

There are no `.sub` files, `site.conf`, native scheduler commands or mounted-worker
workspace assumptions. The site interface deliberately spells the bucket `BACKET`.
**Submit from a fresh CYGNO Jupyter terminal without running `cygno_setup`.**
The terminal must be in Tier1 mode (`SINGULARITY` set, as `cygno_htc -t` does):
only then does the site add the worker image to the job, so the submit script
refuses otherwise.
Compiling/freezing assets is a separate terminal with the Geant4 environment active.
All commands below are instructions for CNAF, not evidence of a live submission.

## 1. Compile and prepare once: Geant4 terminal

Use the Ubuntu 22.04 / CYGNO:v3.0 environment, actual custom **serial Geant4
11.3.1**, and Python >=3.10. In this terminal only:

```bash
export G4LAB=/private/SolarNu/MC30/geant4-private
source "$G4LAB/activate.sh"
export CYGNO_SRC="$G4LAB/projects/CYGNO_30_Sim"
export CYGNO_BUILD="$G4LAB/build/cygno-common-11.3.1-linux"
cd "$CYGNO_SRC"
git switch main
git pull --ff-only origin main
cmake -S . -B "$CYGNO_BUILD" \
  -DGeant4_DIR="$G4LAB/software/geant4-11.3.1-serial/lib/cmake/Geant4" \
  -DWITH_GEANT4_UIVIS=OFF -DCYGNO_BUILD_ANALYSIS=OFF -DCMAKE_BUILD_TYPE=Release
cmake --build "$CYGNO_BUILD" --target rdecay01 geometry_quantities -j2
export CYGNO_ASSETS="$G4LAB/condor-assets"
export CYGNO_TIMEOUT_SECONDS=2592000  # runner limit, 30 days; NOT a scheduler request
bash condor/prepare_condor_assets.sh
(cd "$CYGNO_ASSETS" && sha256sum -c submission-assets.sha256)
du -sh "$CYGNO_ASSETS"
```

Adjust the Geant4 installation directory to the actual serial installation if
needed. Preparation refuses dirty source, missing/stale/foreign executables,
non-Linux binaries, a multithreaded build and any version other than 11.3.1.
It initializes the existing application for an environment probe, **without
transport primaries**, and records receipts, linked libraries and effective data.
It freezes tracked source plus the true originating Git record, the two Linux
executables, non-system linked libraries and every resolved Geant4 dataset.
Only runner timeouts change in copies of the canonical Hall C gamma/neutron
configs. Physics, spectra, fluxes, radius convention, v5 geometry, the configs'
shield (`water-tank`), 11x7 and compact output stay unchanged; the environment
probe uses that same shield. No old LIME/CYGNO04 geometry is used.
The assets directory must be **new and outside source**. Never edit it; prepare
a new directory for a different build/configuration. Keep it until jobs finish.

The executable worker shell is also frozen and checksummed. `OTHERFILE` transfers
`worker-assets.tar`; `EXECUTEPATH`/`EXECUTE` transfer that frozen worker shell.
Source snapshots use `.frozen-source.json` instead of a fabricated Git repository;
the existing runner verifies every original source checksum and records that
original provenance in each campaign. No new simulation engine is introduced.

## 2. Submit nine billion-primary replicas: fresh submission terminal

Open a **new** CYGNO Jupyter terminal. **Do not source `activate.sh` or run
`cygno_setup` in this terminal.** Use the Jupyter Python and the existing site
submission environment, not the Geant4 build environment.

```bash
export G4LAB=/private/SolarNu/MC30/geant4-private
cd "$G4LAB/projects/CYGNO_30_Sim"
export CYGNO_ASSETS="$G4LAB/condor-assets"
export CYGNO_SUBMISSIONS="$G4LAB/condor-submissions"
# Optional: inspect the real original seed before sending anything.
# export CYGNO_EXISTING_CAMPAIGN=/cnaf/cygno-sim/Users/goppedis/SolarNu/ACTUAL_ORIGINAL_1B
bash condor/submit_replicas.sh gamma 9 1000000000
# Optional CE selection: append 3 instead of the default 2.
```

This submits **nine independent one-CPU jobs**, named
`external-gamma-v4-11x7-1B-set01-r01` through `-r09`, using deterministic base
seeds **730000001..730000009**. The actual two Ranecu seeds are generated by the
existing runner's `seeds_for(seed, source_id)` and saved in each macro. Each job
runs one transport process (plus the unchanged initialization/identity probes).
After the site accepts the jobs, the laptop and Jupyter terminal need not stay open.

The original CNAF 1B metadata was unavailable during local development. With
`CYGNO_EXISTING_CAMPAIGN` set, the launcher rejects a base-seed overlap before
submission. The joiner also checks actual derived seed overlap and scientific
identity. **If the original cannot be verified, exclude it and join the nine new
campaigns (9B), or launch ten new replicas for 10B.** Never assume the old seed.

For later batches use both a new prefix and a disjoint seed base, for example:

```bash
CYGNO_REPLICA_PREFIX=external-gamma-v4-11x7-1B-set02 \
CYGNO_SEED_BASE=730001000 bash condor/submit_replicas.sh gamma 9 1000000000 2
```

For one explicit new replica (also useful for still-unsubmitted members after a
partial failure):

```bash
bash condor/subber_geant4.sh gamma external-gamma-v4-11x7-1B-extra01 1000000000 730002001 2
```

The launcher prints name, seed, primary count, CE, asset hash, image and exact
S3 destination, followed by the **verbatim site response/job identifier**. It
saves these under `$CYGNO_SUBMISSIONS/NAME/{request.txt,submission.log,submitted.txt}`.
The site's `subcreator.sh` writes its generated files (`sub`, `execute.sh` and
one `.json` per output) to `$CYGNO_SUBMISSIONS/NAME/logs/G4_NAME/`; the script
refuses a `CYGNO_SUBMISSIONS` inside the checkout. Those `.json` files hold
**presigned upload URLs**: never commit, copy or share them.
Names **and seeds** are reserved atomically before contacting the site. A repeated
command refuses the reservation. On any failure the replica loop stops and reports
how far it got; already submitted jobs remain independent. A random destination
leaf also avoids overwriting old S3 outputs if another host loses its ledger.
Do not delete reservations or blindly rerun after a timeout/ambiguous failure.
Inspect the queue and response first. Submit only definitely unsubmitted replicas
with unused names/seeds; ambiguous submissions need site investigation.

`CPUs` is the only resource request in the supplied site interface (1 for
external jobs). Memory/disk/wall-time requests were **not** documented there:
this implementation does not invent variables for them. Confirm the site's
default memory, scratch, maximum file/transfer sizes and wall time accommodate
1B primaries, or obtain the actual supported site settings. The 30-day runner
timeout does not extend a batch wall-time limit. Frozen datasets/libraries can be
large. Worker scratch needs the input archive, unpacked assets, campaign, and an
uncompressed campaign tar (approximately twice campaign size plus assets).
Submit one small replica first (for example 10000 primaries with a fresh name
and seed) as the smoke test before the billion-primary set.

`CYGNO_WORKER_IMAGE` can select a site-provided image; the historical default is
`/cvmfs/sft-cygno.infn.it/dockers/images/cygno-wn_v2.4.sif`. That old image is **not
assumed compatible**. The frozen libraries/datasets travel with the job; the
image must supply working Linux ABI/system libraries, Bash, tar, sha256sum, ldd
and Python >=3.10. Every real worker verifies SHA256, dependency resolution,
architecture, actual Geant4 version, compiled source/geometry and dataset contents
against the preparation observations. No private paths or alternate Geant4
versions are silently substituted. An image failure is a production failure with
explicit diagnostics, not permission to change physics.

External neutron replicas would use the same command with `neutron` and the
canonical Hall C neutron config, which selects the water tank; neutrons are not
run with the water tank (see the [external guide](../external/README.md#what-is-simulated)).

## 3. Monitor, retrieve diagnostics, cancel

From the fresh submission terminal, for CE 2:

```bash
cygno_htc -q
cygno_htc -m 2
cygno_htc -f JOBID 2
cygno_htc -r JOBID 2
```

Replace JOBID with the identifier in the saved site response. For another CE use
that CE as the final argument. `-q` lists the queue, `-f` prints a job's
output; no other `cygno_htc` flags are assumed.

**A job that left the queue is not a successful job.** The site's `execute.sh`
records the worker's exit code as `Main program return: N` in
`return_G4_NAME.log` (read it with `cygno_htc -f JOBID CE`) and then attempts
the upload anyway. A job succeeded only if that line says `0`, its output ends
with `SUCCESS: ...`, and both declared files exist at the S3 destination. On any
failure the worker deletes its declared outputs first, so nothing is uploaded
under those names. The `copy file ...: 0` lines in the same log prove nothing:
the site uploader exits 0 even when the upload fails.

First-production diagnostics: SHA failure means changed/corrupt transferred
assets; `not found`/GLIBC/GLIBCXX/loader/ELF errors mean image/system ABI; Python
version errors mean the image interpreter is too old; environment/compiled-hash/
geometry errors mean an incompatible build; dataset mismatch means wrong/corrupt
data. Runner failures retain normal receipts, logs, probes and failed status in
worker scratch; retrieve site stdout/stderr with `-f`. Only **completed validated
campaigns** are packaged, so failed jobs have no declared success archive. Site
scratch retention after failure/eviction is unknown; do not promise those local
files survive. Correct assets/image in a new preparation directory and use new
names/seeds; never relabel failed work as complete.

## 4. Locate S3 outputs and restore safely on CNAF

External outputs declared in `FILENAMES` are `NAME.tar` and `NAME.tar.sha256`, containing the
**entire campaign**, not just a ROOT file. Packaging verifies the tar's complete
SHA256 inventory. It uses no compression (ROOT data are already compressed).
Both upload completion and restoration verification are required.

`request.txt` records the requested destination:
`s3://cygno-sim/Users/goppedis/SolarNu/NAME/RANDOM_LEAF/` by default. The exact site
upload response is authoritative if the site appends another prefix. The scripts
do **not** establish that S3 key `K` is mounted at `/cnaf/cygno-sim/K`. Verify that
mapping with site documentation or matching archive and sidecar bytes at both
locations. Do not derive a mount path merely by changing `s3://` to `/cnaf/`.

With an **already configured and authorized S3 client**, these are standard
[AWS CLI list](https://docs.aws.amazon.com/cli/latest/reference/s3/ls.html) and
[download](https://docs.aws.amazon.com/cli/latest/reference/s3/cp.html) operations,
not new site commands. No credential setup is guessed. In a data/analysis terminal:

```bash
export G4LAB=/private/SolarNu/MC30/geant4-private
cd "$G4LAB/projects/CYGNO_30_Sim"
export STORE=/cnaf/cygno-sim/Users/goppedis/SolarNu
export DOWNLOADS="$STORE/replica-transfers-set01"
mkdir "$DOWNLOADS"  # a new directory; do not reuse old downloads
endpoint=https://s3.cr.cnaf.infn.it:7480/
# Paste the actual destination recorded for r01, including its random leaf:
S3_DEST='s3://cygno-sim/Users/goppedis/SolarNu/NAME/ACTUAL_LEAF/'
name=external-gamma-v4-11x7-1B-set01-r01
aws --endpoint-url "$endpoint" s3 ls "$S3_DEST"
aws --endpoint-url "$endpoint" s3 cp "${S3_DEST}${name}.tar" "$DOWNLOADS/$name.tar"
aws --endpoint-url "$endpoint" s3 cp "${S3_DEST}${name}.tar.sha256" "$DOWNLOADS/$name.tar.sha256"
python3 condor/campaign_transfer.py restore "$DOWNLOADS/$name.tar" "$STORE/$name"
```

Repeat download/restore for the other eight exact recorded destinations. If the
mount mapping has been verified and both files are already available there,
restore directly from that archive path without downloading a second copy.
`restore` requires the sidecar, verifies the entire archive and internal index,
rejects traversal/symlinks/devices/duplicate members, validates the completed
campaign, and refuses existing output. Failure leaves a `.partial` directory for
inspection; it never overwrites a campaign. Keep downloads until verification.

## 5. Join and analyze: data/ROOT terminal

See [external/merge](../external/merge/README.md) for complete validation rules,
original-plus-nine and new-only examples, and the analysis commands. Join and
analysis outputs can both remain on CNAF. A join is analysed by the same
`AnalyzeCompactCampaign` and `external/analysis/analyze.py` as a single
campaign; totals above 2^31-1 primaries are supported. Replicas made before the
external grouping became the internal one are refused: submit fresh replicas.

## 6. Internal campaigns: one job = one complete campaign

One job runs the unchanged internal runner `study/simulate.py` on all 33 material
contributions of `config/study/cygno-11x7-v5.json`, `CYGNO_CPUS` of them at a
time (one serial Geant4 process each), with compact output, its mandatory
four-case decay preflight and `--archive`. The job uploads exactly
`NAME.tar.gz` and `NAME.tar.gz.sha256`: the complete campaign, so both internal
analyses work on it unchanged. Seeds are derived per contribution by the runner
from the config, so there is no seed argument. The worker fails, and removes
both declared files so nothing is uploaded, if the worker preflight, the decay
preflight or any contribution fails, or if the archive is larger than
`CYGNO_MAX_ARCHIVE_BYTES` (default 4000000000 bytes, 4 GB, set inside the frozen
worker script; changing it means editing `run_geant4_worker.sh` and preparing
new assets). The queue path runs the materials-only matrix; for the optional gas
scenario (`--gas-bkg yes`) use the [interactive recipe](../internal/docs/WORKFLOW.md#cluster-entry-point).

The sizes and times below were measured with the 22 contributions of v4; they
have not been measured for v5.

**Size limit: smoke and qualification only, not production.** The 3M-primary
internal campaign on CNAF holds 112.9 GB of `compact.root` (RingStrips_U238
alone 28.0 GB), and the archive is about as large because ROOT data are already
compressed. One job uploads its archive with one presigned PUT (normally ≤5 GB),
so the largest campaign one job can carry is about

    112.9 GB × (100k / 3M) ≈ 3.8 GB  →  about 100k primaries per contribution.

Production internal campaigns (millions of primaries per contribution) still run
from the Jupyter terminal with the [interactive recipe](../internal/docs/WORKFLOW.md#cluster-entry-point),
which writes straight to the bucket mount.

Two terminals, as for external jobs:

| Terminal | Prepare it with | Used for |
|---|---|---|
| **build** | `source "$G4LAB/activate.sh"` (Geant4 11.3.1 serial) | step 1 |
| **submit** | a fresh Jupyter terminal, **nothing** sourced (`cygno_setup` breaks the submission) | steps 2–5 |

### 1. Freeze the assets once (build terminal)

Run [section 1](#1-compile-and-prepare-once-geant4-terminal) from a clean,
committed checkout. The same `worker-assets.tar` serves internal and external
jobs: it already holds the internal runner, its config and matrix, the decay
preflight, both executables, the private Geant4 libraries and the datasets.
Do not touch the assets directory between the smoke test and the later job.

### 2. Smoke submission (submit terminal)

```bash
export G4LAB=/private/SolarNu/MC30/geant4-private
cd "$G4LAB/projects/CYGNO_30_Sim"
export CYGNO_ASSETS="$G4LAB/condor-assets"
export CYGNO_SUBMISSIONS="$G4LAB/condor-submissions"
export CYGNO_CPUS=8
bash condor/subber_geant4.sh internal internal-v4-11x7-smoke01 1000
```

The form is `bash condor/subber_geant4.sh internal NAME PRIMARIES [CE=2]`;
`PRIMARIES` is per contribution. The script prints the request (name, primaries,
CE, CPUs, S3 destination with its random leaf) and the site response with the
job identifier, and saves both under `$CYGNO_SUBMISSIONS/NAME/`. The site's
generated files, including presigned upload URLs, are in
`$CYGNO_SUBMISSIONS/NAME/logs/G4_NAME/`: never commit or share them. A NAME
that was already used is refused; pick a new one rather than deleting the
reservation. Smoke with the same `CYGNO_CPUS` you will use later, so the smoke
also tests that CPU request.

### 3. Watch the job (submit terminal)

```bash
cygno_htc -q                # queue
cygno_htc -f JOBID 2        # the job's output and return log; use its CE
```

### 4. Check the smoke

- The job output names the chosen interpreter (`Using Python ...`, version
  ≥3.10). This is the first unverified point; if it reports `No Python >= 3.10`,
  the image is unusable as it is.
- `return_G4_NAME.log` says `Main program return: 0`, and the output ends with
  `SUCCESS: NAME.tar.gz and NAME.tar.gz.sha256`, after the worker preflight line
  and `[DONE 22/22]`.
- `NAME.tar.gz` and `NAME.tar.gz.sha256` are in the bucket at the destination
  printed in step 2. For the BATMAN production, uploads to
  `cygno-sim/TAG` appeared under `/jupyter-workspace/cnaf-storage/cygno-sim/TAG/`,
  here `/jupyter-workspace/cnaf-storage/cygno-sim/Users/goppedis/SolarNu/NAME/LEAF/`.
- Step 6 restores it and both analyses run on it.
- Note the smoke's wall time, archive size and anything the site reports about
  memory.

Any failure: read the job output (`cygno_htc -f`), fix the cause, prepare new
assets if needed, and submit with a new NAME. Section 3 lists what each kind of
worker error means.

### 5. Qualification campaign (submit terminal)

```bash
export CYGNO_CPUS=8
bash condor/subber_geant4.sh internal internal-v4-11x7-100k-qual01 100000
```

Time and CPU, scaled from the earlier 3M campaign run from a Jupyter terminal
(22 processes at once), **not measured on the queue**: that campaign took about
91 CPU-hours, and its longest single contribution 12.4 h. At 100k primaries
(1/30 of 3M) that is about 3 CPU-hours and about 25 min for the longest
contribution, so with 8 CPUs expect well under an hour of transport (a 3M
campaign on 8 CPUs would be 12 to 14 h, up to about 22 h if the longest
contribution starts last). Worker scratch needs the assets (twice: archive and
unpacked), the campaign and its archive, about 2 × 3.8 GB plus the assets at
100k. If the job fails with `ARCHIVE TOO LARGE`, use fewer primaries.

### 6. Restore and analyse (analysis terminal)

```bash
export G4LAB=/private/SolarNu/MC30/geant4-private
cd "$G4LAB/projects/CYGNO_30_Sim"
export CYGNO_RUNS=/cnaf/cygno-sim/Users/goppedis/SolarNu
export CYGNO_ANALYSIS_RUNS="$G4LAB/runs"
export CYGNO_ANALYSIS_BIN="$G4LAB/build/root-analysis"
NAME=internal-v4-11x7-100k-qual01
UPLOAD=/jupyter-workspace/cnaf-storage/cygno-sim/Users/goppedis/SolarNu/$NAME/LEAF  # leaf from request.txt
python3 condor/campaign_transfer.py restore "$UPLOAD/$NAME.tar.gz" "$CYGNO_RUNS/$NAME"
```

`restore` checks the archive against its `.sha256`, rejects unsafe members,
validates the complete internal campaign (all 33 contributions, decay preflight,
checksums) and refuses an existing output directory. Then run the analyses as in
the [internal guide](../internal/README.md#python-analysis), with a new output
directory each:

```bash
# Python (shared analysis environment active); it also accepts the .tar.gz directly.
python internal/study/analyze.py --input "$CYGNO_RUNS/$NAME" \
  --output "$CYGNO_ANALYSIS_RUNS/$NAME-python"
# C++ ROOT (runtime and compiled analyzer from the native guide).
"$CYGNO_ANALYSIS_BIN/AnalyzeCompactCampaign" "$CYGNO_RUNS/$NAME" \
  "$CYGNO_ANALYSIS_RUNS/$NAME-root" --coincidence-ns 1
```

See the [native ROOT guide](../analysis/common_c++/README.md#compile) to compile
`AnalyzeCompactCampaign`.
