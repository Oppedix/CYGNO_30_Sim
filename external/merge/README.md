# Join completed external campaigns without copying ROOT data

```bash
python3 external/merge/merge.py \
  --output JOINED_CAMPAIGN --inputs CAMPAIGN_0 CAMPAIGN_1 CAMPAIGN_2
python3 external/analysis/analyze.py --input JOINED_CAMPAIGN --output NEW_PYTHON_OUTPUT
AnalyzeCompactCampaign JOINED_CAMPAIGN NEW_ROOT_OUTPUT
```

A join is a small `campaign.json` referencing immutable **absolute paths** to the
original completed external campaigns. There is no `hadd`, ROOT copying, event
renumbering or mutation of any input (including locks/manifests). Empty primaries
remain in the denominator. Gamma and neutron, models, layouts, shielding, output
mode or flux conventions cannot be mixed. Only compact/both external campaigns
are supported.

## How a join is analysed

Both analyzers run the internal analysis on a join
([external analysis](../README.md#analysis-same-as-internal)). Each member
campaign is a separate contribution: its ROOT file is grouped and cut on its
own, so groups and topology partners never mix events of two members (event
numbers restart at 0 in every member). All members share one scale:

```
N = sum(GeneratedPrimaries_i)
scale_per_year = incident_rate_s * 31536000 / N
rate_per_year = sum(groups_i) * scale_per_year
variance_per_year2 = sum(groups_i) * scale_per_year^2
```

Counts are e-/e+ groups, as for internal. The estimator is for identical
incident distributions, not a mixture of different fluxes. Totals use 64-bit
integers, limited to 2^53-1 for exact JSON/double metadata; each member keeps
the valid Geant4 32-bit count limit. Contributions are named `<config id>_m1`,
`_m2`, … in join order.

The Python analysis first runs `merge.py --verify` on the join (all saved
checksums and manifests), then the full per-member check and raw/compact parity.
The native analyzer checks that each member's `campaign.json` still equals the
copy in the join and that config, geometry and attempt manifests agree, but does
not hash files; run the Python analysis or `merge.py --verify` for that.

## Validation and compatibility

Creation streams all ROOT event/group/track/volume relationships through the
existing external reader. It verifies complete status, matching attempt manifest,
artifact SHA256 (including ROOT), source/config/geometry snapshots, canonical
macro, successful non-interrupted/non-timed-out simulation receipt, exact
requested/generated/processed primaries with no aborts, ROOT metadata/accounting,
physical radius and incident normalization. It requires two or more distinct
canonical input directories; repeated ROOT inode/content, base seeds or either
of the actual derived Ranecu seeds are rejected. Selected attempts must be
complete. Earlier retry attempts, if any, are preserved as historical files and
are never added to the sample; the active complete attempt alone contributes.

Historical attempts must have matching identities, terminal status and valid
artifact inventories. Every file in the originals is inventoried, including previous attempts, probes
and source snapshots; nothing is written there. A second inventory detects changes
during creation. Ordinary file permissions need not be changed; existing read-only
storage works. There must be no symlinks inside inputs. Keep the inputs immutable
and at the recorded paths; to relocate them, create a **new** join after moving.
New outputs and `.partial` paths must be separate from all inputs. Failures never
publish a completed join; stale `.partial` outputs are retained for inspection.

Physics compatibility compares the entire config except primary count, base seed,
source label `id`, and runner timeout. Full spectrum weights/edges, provenance
citations/scientific status, flux convention, layout, model and shielding agree.
It compares geometry, radius, physics/Geant4 environment and every dataset's file
count/content SHA256, allowing dataset relocation. Source/geometry hashes in each
ROOT file remain tied to that member's original source identity.

The compiled source hash is reconstructed from each saved snapshot. All transport
build inputs (`app/`, `src/`, `include/`, `common/`, top-level and validation CMake)
must agree. Different Git revisions/status or analysis-only files do not alone
imply changed physics; original identities are retained per member. If executable
bytes differ, compatibility is accepted **only** for differences in the compiled
analysis inputs with matching frozen worker compiler/flags/architecture, Geant4
configuration and linked non-system libraries. An older campaign without this
extra build evidence must have the same executable SHA256. Unknown/missing
provenance or unexplained binaries are rejected, never declared compatible by
an override flag. A rejected original can be omitted; newly frozen replicas share
one executable/source environment.

## CNAF worked example: original 1B plus nine new 1B replicas

Restore the new archives first using
[condor/campaign_transfer.py](../../condor/README.md#4-locate-s3-outputs-and-restore-safely-on-cnaf).
Use a **data/analysis terminal**, not the fresh submission terminal. Joining needs
Python >=3.10 and the existing analysis dependencies (uproot, awkward, numpy).
It needs no Geant4 runtime and does not open writable ROOT files.

```bash
export G4LAB=/private/SolarNu/MC30/geant4-private
cd "$G4LAB/projects/CYGNO_30_Sim"
export STORE=/cnaf/cygno-sim/Users/goppedis/SolarNu
python3 -m venv "$G4LAB/analysis-python"  # once, if no suitable environment exists
source "$G4LAB/analysis-python/bin/activate"
python3 -m pip install -r study/requirements-analysis.txt
# Replace this one path with the actual completed original 1B directory:
ORIGINAL="$STORE/ACTUAL_ORIGINAL_1B"
inputs=("$ORIGINAL")
for i in {01..09}; do inputs+=("$STORE/external-gamma-v4-11x7-1B-set01-r$i"); done
python3 external/merge/merge.py \
  --output "$STORE/external-gamma-v4-11x7-10B-joined-set01" --inputs "${inputs[@]}"
```

Expect 10 members and 10,000,000,000 primaries **only if** the original is truly
1B and passes all seed/physics/build checks. Its seed and exact source/build were
not available locally. Do not relabel an incompatible original to force a join.
For a new-only 9B sample, omit the original:

```bash
inputs=()
for i in {01..09}; do inputs+=("$STORE/external-gamma-v4-11x7-1B-set01-r$i"); done
python3 external/merge/merge.py \
  --output "$STORE/external-gamma-v4-11x7-9B-joined-set01" --inputs "${inputs[@]}"
```

Join only the specified complete runs, never a recursive glob selecting old
attempts/partial campaigns or a previous join. Nested joins are unsupported.
The input and output locations above stay on CNAF; analysis output may too.

## Analyze

Compile `AnalyzeCompactCampaign` as in the
[native ROOT guide](../../analysis/common_c++/README.md#compile) (ROOT 6.30.02 or
6.40.x, no Geant4, no Python at run time), then:

```bash
python3 external/merge/merge.py --output "$STORE/external-gamma-v4-11x7-10B-joined-set01" --verify --full
"$CYGNO_ANALYSIS_BIN/AnalyzeCompactCampaign" "$STORE/external-gamma-v4-11x7-10B-joined-set01" \
  "$STORE/external-gamma-v4-11x7-10B-analysis-set01"
python3 external/analysis/analyze.py --input "$STORE/external-gamma-v4-11x7-10B-joined-set01" \
  --output "$STORE/external-gamma-v4-11x7-10B-python-set01"
```

`--verify --full` streams every member through the Python reader; the Python
analysis needs the shared analysis environment (uproot, awkward, numpy,
matplotlib). Keep the members immutable and at their recorded paths during
analysis. A failed native analysis keeps its `.partial` output and does not
publish success; retry in a new analysis directory after investigating.

## Offline scientific regression tests

```bash
python3 -m unittest discover -s tests -p test_external_merge.py -v
python3 -m unittest discover -s tests -p test_condor.py -v
python3 -m unittest discover -s tests -p test_external.py -v
```

Synthetic campaigns include billion-primary denominators with few stored hits
(zero-hit primaries remain counted), unequal primary counts totaling 2.5B,
read-only checks, duplicate seeds/inputs, failed receipts/campaigns,
incompatible physics/data/source, unexplained binaries and checksum tampering.
A join test gives the second member a surviving group 50 mm from the first
member's, in the same event number: the prompt multi-site cut keeps both only
if members stay separate. Python and native ROOT must agree exactly on every
window and bin. These fixtures are software tests, **not** transport results or
worker-image compatibility evidence; missing ROOT explicitly skips C++ tests.
