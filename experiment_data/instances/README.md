# Published instances

`inputs/` contains the original 380 solver inputs. The manifest lists case identifiers, seeds, sampled task records, graph sizes, budgets, relative paths and compressed SHA-256 digests. The two smaller lists identify reused cases for the policy comparisons and fixed-route risk evaluation.

| Family | Instances | Construction |
| --- | ---: | --- |
| em_sample | 46 | Five samples at each even size 12 through 28, plus the full 30-task set; six candidate facilities. |
| em_expanded | 8 | Sizes 30, 36, 42, 48, 60, 80, 100 and 120, with 20 candidate facilities. Extra tasks are sampled with replacement. |
| random | 230 | 23 configurations, each with seeds 123 through 132. |
| sensitivity | 96 | 32 distinct configurations for each of the saved 12-, 18- and 24-task bases. |

## Additional inputs

[`variants_manifest.csv`](variants_manifest.csv) links each file in `variants/` to its base case, parameter values and SHA-256 digests. There are 87 additional files. Use the same exporter and solver commands for either directory.

* **Alignment** uses 10 EM base cases, five target correlations and one within-task constant-ratio control. The `main` cases retain the arc-specific deviation ratios. The `propmid` control uses their task-specific mean at a correlation of one. The manifest records the random seed for every variant.
* **Traffic impact** uses nine extra multipliers for each of three EM cases. Only the traffic-impact coefficients change. The baseline multiplier of one already appears in the original 96 sensitivity configurations.
* **Risk overestimation** uses 18 existing inputs. For `EM_ORIG` identifiers, append `__base` to find the file. The analysis applies each row's demand budget, arc budget and risk-deviation multiplier before optimizing. The same physical network is shared across settings.

Run `python experiment_data/generation/rebuild_variants.py --output work/variants` from the repository root with NumPy installed. The generator compares uncompressed bytes to avoid gzip header differences. If floating-point arithmetic differs, it checks the coefficients against the archived input with absolute tolerance 1e-11 and relative tolerance 1e-13.

## Readable examples

`readable_examples/` contains complete CSV tables for one EM instance and one random instance. To export any other instance at the repository root, run

```sh
python experiment_data/generation/export_instance.py experiment_data/instances/inputs/EM_SUB_s30_full_m6.bin.gz work/em30
```

Node, task and facility indices in exported tables start at zero. Several tasks can share a node. Transport cost, time, impact and reservation cost are attached to the directed arc from tail to head. The risk table gives the nominal coefficient and its deviation for each task on each active arc. A task index of `all` means the coefficients are shared. Exported decimals preserve binary64 values on round-trip. In the manifest the `task_records` field identifies zero-based source records for EM cases. Repeated indices represent draws with replacement. `source_facility_overlap` counts tasks whose origin is also a facility. `unreachable_tasks` counts tasks without a graph path to a candidate site.

## Binary record layout

A GZIP member contains Java DataOutputStream records. Integers and binary64 numbers are big-endian. Each boolean occupies one byte.

1. Java writeUTF header, with a two-byte length and ASCII string `HAZMAT_EFFECTIVE_INPUT_V1`.
2. Four int32 counts for nodes, tasks, facilities and directed arcs. Three binary64 values for the construction budget, Gamma_u and Gamma_v, followed by the nominal-risk inclusion flag.
3. For every facility, int32 node followed by binary64 opening cost.
4. For every task, int32 origin followed by binary64 nominal demand, demand deviation and time window.
5. A boolean indicating whether risks are task-specific.
6. For each active arc, int32 tail and head, then binary64 transport cost, travel time, traffic impact and reservation cost. Finally a binary64 pair for nominal risk and risk deviation, repeated in task order if task-specific, or once otherwise.
