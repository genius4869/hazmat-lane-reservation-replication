# Hazardous-materials lane reservation: replication data and algorithms

This repository accompanies *Shaping Cost-Optimal Routing: Robust Facility Location and Lane Reservation for Hazardous Waste Transportation*. It contains the inputs and reference results for Tables 1–4 and Figures 3–9, together with source code for the cutting-plane algorithm (CPA) and branch-and-price algorithm (BPA). Start in the repository root for all commands below.

## Find a result

Open the [paper index](experiment_data/paper_results.csv) to trace a number in the manuscript to its cases, reference files and reproduction command. The [instance manifest](experiment_data/instances/inputs_manifest.csv) connects a case ID to the exact file given to the solver. Each archived input has a SHA-256 digest. The [result files](experiment_data/results/) contain the observations themselves. Output figures and typeset tables can be generated on demand.

| Module | Experiment | What to open |
| --- | --- | --- |
| 1 | CPA and BPA on EM | [108 runs on 54 cases](experiment_data/results/module1/runs.json), with bounds, times and design decisions |
| 2 | Centralized and bilevel planning | [31 paired cases](experiment_data/results/module2/per_case.json), [realized carrier responses](experiment_data/results/module2/realized.json), [task-level alternatives](experiment_data/results/module2/carrier_tasks.csv) and [60 cost–risk alignment cases](experiment_data/results/module2/alignment.json) |
| 3 | Minimum-cost path ties | [Designs, routes and path counts](experiment_data/results/module3/designs.json) for 54 EM, 210 random and 88 sensitivity designs |
| 4 | Joint and sequential planning | [54 paired designs](experiment_data/results/module4/per_case.json), [1,446 task comparisons](experiment_data/results/module4/task_comparison.json) and [54 simultaneous traffic assignments](experiment_data/results/module4/joint_traffic.json) |
| 5 | Random network performance | [230 case outcomes](experiment_data/results/module5/per_case.json), [460 algorithm runs](experiment_data/results/module5/runs.json) and [40 algorithm-level memory outcomes](experiment_data/results/module5/memory_outcomes.json) |
| 6 | CPA sensitivity analysis | 123 configurations from [96 initial cases](experiment_data/results/module6/per_case.json) and [27 additional traffic multipliers](experiment_data/results/module6/additional_impact.json). There are 115 optimal solutions and eight infeasible cases. |
| 7 | Risk overestimation | [690 distinct configurations](experiment_data/results/module7/risk_overestimation_data.json) across 18 instances and the [60 overlaps](experiment_data/results/module7/configuration_overlap.csv) counted only once |
| 8 | Road reservation frequencies | [Directed decisions in 46 designs](experiment_data/results/module8/per_case_roads.json) and [counts for all 129 physical roads](experiment_data/results/module8/road_frequency.csv) |

Tables 3 and 4 use the 12 of 16 EM instances in which at least one carrier can choose a cheaper route. The mean price of carrier autonomy is 0.492% of the centralized optimum. The value of anticipating carrier responses averages 0.908% of the bilevel optimum and reaches 2.113%. The maximum of 3.866% belongs to the separate controlled experiment in Figure 4.

Table 1 compares the 210 random instances solved by both algorithms. Both ran out of Java heap memory on the remaining 20. Figure 7 compares exact and conservative risk on the same routes within each configuration. The two values coincide in 600 of 690 configurations (87.0%). The maximum overestimation is 1.08%. Each physical road in Figure 9 counts once per design if either direction is selected.

## Check the numbers with Python

Python 3.11 can check the published inputs and reference results, then produce the four numerical tables and the statistics quoted in the text. These commands use the standard library.

```sh
python experiment_data/analysis/verify_archive.py
python experiment_data/analysis/build_tables.py --output work/tables
python experiment_data/analysis/verify_archive.py --tables work/tables
```

To evaluate the designs directly, install the analysis dependencies. Each command below reads the published input and decisions. The carrier check compares the assigned and minimum feasible costs. The ties check counts equal-cost paths. The sequential check reconstructs the benchmark, and the risk check evaluates both uncertainty models on the same routes.

```sh
python -m pip install -r experiment_data/analysis/requirements.txt
python experiment_data/analysis/evaluate_designs.py carrier
python experiment_data/analysis/evaluate_designs.py ties
python experiment_data/analysis/evaluate_designs.py sequential
python experiment_data/analysis/evaluate_designs.py risk
```

The plotting command builds Figures 3–9 in PNG and PDF. Figures 1 and 2 illustrate the algorithm and the study network. They have no numerical results to rebuild. The [figure and evaluation guide](experiment_data/results/README.md) lists the plotting environments and optional commands to re-evaluate the new comparisons. The older nine fixed-route checks from `evaluate_designs.py risk` remain available as supplementary data.

```sh
python experiment_data/analysis/build_figures.py --output work/figures
```

## Run the algorithms on an existing instance

Install a licensed copy of IBM ILOG CPLEX Optimization Studio, a JDK and the Kotlin compiler. Set `CPLEX_STUDIO_DIR`, `JAVA_HOME` and `KOTLIN_HOME` to their installation directories. Use an empty build directory and a separate, new output directory for each solve. These commands build the public sources and solve one random case and one EM case with both algorithms.

```sh
python experiment_code/solver.py build
python experiment_code/solver.py solve CPA experiment_data/instances/inputs/R01_seed123.bin.gz work/random_cpa 600
python experiment_code/solver.py solve BPA experiment_data/instances/inputs/R01_seed123.bin.gz work/random_bpa 600
python experiment_code/solver.py solve CPA experiment_data/instances/inputs/EM_SUB_s12_r1_m6.bin.gz work/em_cpa 1800
python experiment_code/solver.py solve BPA experiment_data/instances/inputs/EM_SUB_s12_r1_m6.bin.gz work/em_bpa 1800
```

The expected objectives are 16763.455383 for the random case and 142205.811432 for the EM case. Check the solver status, the certified lower bound, the incumbent objective and the independent design verification. Runtime depends on the machine. The paper reports an Intel Core i5-9300H at 2.40 GHz and 16 GB of RAM. The formal random runs used a 1,024 MiB Java heap and a 600-second limit. The EM time limit was 1,800 seconds. The study used JDK 15.0.1, CPLEX 22.1.0 and the Kotlin 2.1.10 standard library. The release was compiled with Kotlin compiler 2.1.21. See the [solver guide](experiment_code/README.md) for the build options, output fields and policy benchmarks.

## Generate the study inputs

The 380 base inputs comprise 46 six-facility EM samples, 8 twenty-facility EM expansions, 230 random cases and 96 initial sensitivity configurations. The [variant manifest](experiment_data/instances/variants_manifest.csv) adds 60 cost–risk experiments and 27 traffic multiplier inputs. The configurations in Figure 7 use parameter settings applied to existing inputs at evaluation time. The [instance guide](experiment_data/instances/README.md) describes the binary format, units where available, node indexing and two [complete examples in CSV](experiment_data/instances/readable_examples/).

1. For random instances, the generator takes the published network settings and seeds. For EM, start from the four preserved MATLAB base cases. They preserve the realized risks, costs and demands. Some historical scripts and seeds that produced these initial parameters are unavailable.
2. To reconstruct the EM traffic impacts, supply the ordinary-traffic demand file from the pinned public network repository, or let the script retrieve it. The baseline equilibrium and 258 single-road evaluations use the modified study network. Each evaluation removes half of one directed road's ordinary-traffic capacity.
3. Supply the resulting impact matrix to the instance builder. It checks all 380 generated inputs against the published cases and writes a comparison for each ID. Add the JDK bin directory to PATH for this step.

```sh
python -m pip install -r experiment_data/generation/requirements.txt
python experiment_data/generation/traffic_impacts.py solve --workers 4 --output work/traffic
python experiment_data/generation/rebuild_instances.py --impact work/traffic/impact.csv --output work/rebuilt
```

For an offline input rebuild, use the distributed impact matrix by omitting `--impact`. For a faster audit of the traffic calculation, use `traffic_impacts.py audit` with the pinned demand file and the published equilibrium flows. Exact commands, numerical tolerances and the per-instance verification records are in the [generation guide](experiment_data/generation/README.md). The [source register](experiment_data/sources/README.md) identifies the saved study data, upstream attribution and access terms. CPLEX is supplied by the reader under their IBM license.

With NumPy installed, regenerate and check the 87 additional solver inputs in a fresh directory.

```sh
python experiment_data/generation/rebuild_variants.py --output work/variants
```

The [release verification record](experiment_data/results/release_verification.json) gives the four fresh solver timings, bounds, verification outcomes and the checks against the manuscript.
