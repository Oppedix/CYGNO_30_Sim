# CNAF queue

How to run campaigns as jobs on the CNAF Tier1 queue (HTCondor).

- **External**: one job is one campaign with its own seed, on 1 CPU (sections 2 to 5).
- **Internal**: one job is one complete small campaign, on `CYGNO_CPUS` CPUs
  ([section 6](#6-internal-campaigns)). For large internal campaigns use a
  [cluster node](../internal/README.md#5-on-a-cluster-node) instead.

> **Status.** In December 2026, 500 external v4 jobs of 2 × 10⁸ gammas ran on CE 2 with these scripts, and all
> results were restored and joined. Internal and v5 jobs have not been tried: start with one small job
> and read [what we know and do not know](#what-we-know-and-do-not-know) first.

You need **two terminals**, and must not mix them:

| Terminal | Prepare it with | Used for |
|---|---|---|
| **build** | the [setup of the private workspace](../docs/SETUP.md#private-linux-machine-and-cnaf) | sections 1, 4 and 5 |
| **submit** | a **new** CYGNO Jupyter terminal in Tier1 mode (`cygno_htc -t`); do not source `activate.sh` and do not run `cygno_setup` | submitting and watching jobs |

## 1. Freeze the program once (build terminal)

The jobs do not see your workspace. This step packs the source, the two executables,
their libraries and the Geant4 datasets into one directory that travels with every job.

The checkout must be clean and committed, and Geant4 must be the serial 11.3.1.

```bash
cd "$CYGNO_SRC"
git status --short          # must print nothing
cmake -S . -B "$CYGNO_BUILD" -DCMAKE_BUILD_TYPE=Release -DGeant4_DIR="$Geant4_DIR" \
  -DWITH_GEANT4_UIVIS=OFF -DBUILD_TESTING=OFF
cmake --build "$CYGNO_BUILD" --target rdecay01 geometry_quantities -j2
export CYGNO_ASSETS="$G4LAB/condor-assets"     # a new directory, outside the checkout
export CYGNO_TIMEOUT_SECONDS=2592000           # our limit for external jobs: 30 days
bash condor/prepare_condor_assets.sh
(cd "$CYGNO_ASSETS" && sha256sum -c submission-assets.sha256)
```

The script refuses a modified checkout, an old build, a multithreaded Geant4 or another
Geant4 version. It changes only the time limit in the configs: detector v5, layout 11x7,
water tank and compact output stay. Never edit the directory. For new code, make a new one;
keep the old one until its jobs have finished.

## 2. Submit external jobs (submit terminal)

```bash
export G4LAB=/private/SolarNu/MC30/geant4-private
export CYGNO_ASSETS="$G4LAB/condor-assets" CYGNO_SUBMISSIONS="$G4LAB/condor-submissions"
cd "$G4LAB/projects/CYGNO_30_Sim"
bash condor/subber_geant4.sh gamma external-gamma-v5-test01 10000 730002001
```

The arguments are particle, name, number of particles, seed and, if you want, the computing
element (CE; default 2). When this test has come back correctly, send the production, here
nine jobs of 10⁹ gammas:

```bash
export CYGNO_REPLICA_PREFIX=external-gamma-v5-11x7-1B-set01 CYGNO_SEED_BASE=730000000
bash condor/submit_replicas.sh gamma 9 1000000000
```

The jobs are called `…-set01-r01` to `-r09` and use the seeds 730000001 to 730000009.
**Always set `CYGNO_REPLICA_PREFIX`**: the default name in the script still says `v4`. For
another batch, change the prefix and choose a seed base that does not overlap, for example
730001000.

To add the new jobs to a campaign that you already have, set `CYGNO_EXISTING_CAMPAIGN` to
its directory first. The script then refuses a seed that was already used. If you cannot
check the old campaign, do not join it.

What you should know:

- Names and seeds are reserved before the site is contacted. A used name or seed is refused.
- The site sometimes refuses one submission (for example `Failed to securely exchange session key`).
  If a submission fails or the answer is unclear, the script stops. Jobs already sent go on.
  **Look at the queue before you send anything again**, and never delete a reservation.
- For each job, `$CYGNO_SUBMISSIONS/NAME/` keeps `request.txt` (seed, S3 destination),
  `submission.log` (site answer with the job number) and `logs/G4_NAME/`. The `.json`
  files there contain **upload links that work without a password: never share or commit them**.
- You can close the terminal and the laptop after the submission.
- Look for **held** jobs after every batch. If the queue lost their `worker-assets.tar`, releasing them does not help:
  cancel them and submit replacements with new names and seeds. The queue shows the jobs of all CYGNO users;
  touch only your own.
- Do not submit neutrons: the config uses the water tank
  ([why not](../external/docs/PHYSICS.md#neutrons)).

## 3. Watch the jobs (submit terminal)

```bash
cygno_htc -q              # the queue
cygno_htc -m 2            # monitor CE 2
cygno_htc -f JOBID 2      # output of a job
cygno_htc -r JOBID 2      # cancel a job
```

Use the job number from `submission.log`, and the CE you submitted to.

**A job that has left the queue has not necessarily worked.** It has worked only if

1. its output ends with `SUCCESS: …`,
2. `return_G4_NAME.log` says `Main program return: 0`, and
3. both output files are in the bucket.

The lines `copy file …: 0` prove nothing: the site prints 0 even when the upload fails.
A failed job deletes its outputs before the upload. Its files on the worker may be lost, so
save the output of `cygno_htc -f`.

| Message in the output | Cause |
|---|---|
| `worker-assets.tar: FAILED` | the frozen files were changed or damaged |
| `not found`, GLIBC, GLIBCXX, ELF | the worker image does not fit our executables |
| `No Python >= 3.10` | the image has only an older Python |
| environment, source, geometry or dataset mismatch | executables or data are not the frozen ones |
| `ARCHIVE TOO LARGE` | internal campaign too big: use fewer decays |

Fix the cause, freeze a new directory if needed, and submit with a **new name and seed**.

## 4. Get the results (build terminal)

Each job uploads `NAME.tar` and `NAME.tar.sha256`: the complete campaign. The destination,
with a random last directory, is in `request.txt`:
`s3://cygno-sim/Users/goppedis/SolarNu/NAME/RANDOM/`. Other users must set `CYGNO_S3_PREFIX` to their own
directory before they submit.

The files appear in the Jupyter workspace below `/cnaf/cygno-sim/` a minute or two after the job ends. Check that **both**
are there, then restore from that path to the **private disk**: this storage cannot rename directories, so
restoring into it fails. Reading 500 archives took about 45 minutes.
If the files are not there, download them with an S3 client that already has
access:

```bash
S3_DEST='s3://cygno-sim/Users/goppedis/SolarNu/NAME/RANDOM/'   # from request.txt
aws --endpoint-url https://s3.cr.cnaf.infn.it:7480/ s3 cp "$S3_DEST" . --recursive
```

Restore checks the archive and the campaign, and never overwrites:

```bash
python3 condor/campaign_transfer.py restore /path/to/NAME.tar "$CYGNO_RUNS/NAME"
```

If it fails, it leaves a `.partial` directory for inspection. Delete the archive only after
a successful restore.

## 5. Join and analyse (build terminal)

[Join](../external/merge/README.md) the restored campaigns by name, not with a wildcard,
then analyse the join as [one campaign](../external/README.md#6-analyse). The join needs the
[Python packages](../docs/SETUP.md#python-packages).

```bash
members=(); for i in 01 02 03 04 05 06 07 08 09; do
  members+=("$CYGNO_RUNS/external-gamma-v5-11x7-1B-set01-r$i"); done
python3 external/merge/merge.py --output "$CYGNO_RUNS/external-gamma-v5-11x7-9B-set01" \
  --inputs "${members[@]}"
```

## 6. Internal campaigns

One job runs the normal internal runner: preflight, all 33 contributions, archive. There is no
seed to give; each contribution gets its own from the config. Gas isotopes are not
available on the queue. In the submit terminal, with the variables of section 2:

```bash
export CYGNO_CPUS=8        # contributions run at the same time
bash condor/subber_geant4.sh internal internal-v5-11x7-smoke01 1000
```

The arguments are `internal`, name, decays **per contribution** and, if you want, the CE. In a
good job the output shows `Using Python …`, then `[DONE 33/33]`, then `SUCCESS`. The files
are `NAME.tar.gz` and `NAME.tar.gz.sha256`; restore them as in section 4 and
[analyse](../internal/README.md#7-analyse) the result. Note the time, memory and archive
size, then send the larger campaign with the same `CYGNO_CPUS`:

```bash
bash condor/subber_geant4.sh internal internal-v5-11x7-100k 100000
```

**Limit: about 100,000 decays per contribution.** One job uploads its archive in one piece,
and S3 normally accepts at most 5 GB. A v4 campaign with 3 million decays per contribution
holds 112.9 GB, so 100,000 decays make about 3.8 GB. The job fails if the archive is over
4 GB (`CYGNO_MAX_ARCHIVE_BYTES` in `run_geant4_worker.sh`; to change it, freeze again).

That v4 campaign took about 91 CPU hours, and its longest contribution 12.4 h. For 100,000
decays this gives about 3 CPU hours, and less than one hour on 8 CPUs. **v5 has 33 contributions
instead of 22 and has not been measured.**

## What we know and do not know

From the external jobs of December 2026:

- The default worker image has Python 3.10.12 in `/usr/bin`, which our worker finds by itself.
- The frozen archive, with 2.1 GB of Geant4 data, is accepted with every job.
- A job used about 225 MB of memory. One water-tank gamma took about 180 µs, twice as long as on the Jupyter machine.

Still unknown, so check it with the first small job:

- whether 8 CPUs are accepted for internal jobs, and the limits of the site on time, memory and disk. Our own limits
  (30 days external, 7 days per internal contribution) do not extend them. The disk must hold the frozen files
  twice (packed and unpacked) and the campaign twice;
- whether the upload accepts files of several GB, as internal jobs need. Another image can be chosen with
  `CYGNO_WORKER_IMAGE`.
