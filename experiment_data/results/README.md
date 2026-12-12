# Reference solutions and fixed-design evaluations

`case_id` identifies a base input in `../instances/inputs_manifest.csv`. Its `input_sha256` identifies the compressed solver input. Node, arc and task indices start at zero in the result files. Facility lists contain node IDs. An arc `[u,v]` points from `u` to `v`. A route is the sequence of visited node IDs in task order. A one-node route serves a task at its origin. CSV records from the carrier audit encode lists with semicolons and arcs as `u-v`.

An upper bound is the objective of an independently checked feasible design. A lower bound is a certified solver bound. Small numerical differences can occur within the study's absolute optimality tolerance of `1e-4`. Elapsed solver seconds include model construction and optimization. Independent post-solve checks are timed separately. Empty solver values for out-of-memory outcomes do not contribute to objective or time comparisons.

| Module | Records | Contents |
| --- | --- | --- |
| 1. EM performance | `module1/runs.json` | One row per algorithm and input, with 108 rows from the 54 paired CPA/BPA solves. Each includes bounds, measured time, objective components and the selected infrastructure and routes. `cuts` counts CPA carrier-optimality cuts. BPA's `pathCount` includes initial columns. |
| 2. Centralized and bilevel planning | `module2/per_case.json`, `module2/carrier_tasks.csv` | SL and BL objective components, bounds and infrastructure for 16 EM and 15 random cases. Each task has its selected route, cost and independently minimized cost on the reserved network. The task file contains both models. The conditional objective gaps in Table 3 use only affected cases. Table 4 and Figure 3 use `realized.json`. Figure 4 uses `alignment.json` with 60 paired solutions. |
| 3. Carrier ties | `module3/designs.json` | Fixed design, selected routes, exact enumeration counts and minimum costs for each task. Coverage includes 54 EM designs, 210 completed random designs and 88 feasible sensitivity configurations. Each case has one canonical design, including 31 cases from the initial screen and 321 from its extension. The counts concern exact equality of costs calculated from the stored binary64 coefficients. |
| 4. Joint versus sequential planning | `module4/per_case.json`, `module4/task_comparison.json` | Side-by-side designs, bounds, costs and robust risks for all 54 EM instances, together with task routes and carrier checks. In the sequential benchmark each task minimizes cost on the full physical network with all candidate destinations and its original deadline. Open the destinations used by those routes and reserve the union of the traversed directed arcs. |
| 5. Random performance | `module5/runs.json`, `module5/per_case.json`, `module5/memory_outcomes.json` | All 460 algorithm outcomes for 230 seeded inputs. The 420 successful solves include design decisions and objective components. The pair file adds dimensions and comparisons. The memory file retains all 40 algorithm outcomes on the 20 instances in R21 and R23. The 210 paired optima enter Table 1. |
| 6. Sensitivity | `module6/per_case.json`, `module6/curves.json`, `module6/additional_impact.json` | 96 initial configurations plus 27 additional traffic multipliers. Reusing the three baselines in five curves yields 135 plotted settings from 123 distinct configurations. Figures 5 and 6 use the uncertainty and traffic/budget series, respectively. |
| 7. Risk overestimation | `module7/risk_overestimation_data.json`, `module7/configuration_overlap.csv` | Figure 7 uses the 690 distinct combinations of instance, demand budget, arc budget and deviation multiplier. The previous nine evaluations on three fixed designs in `module7/per_case.json` and their certificates are supplementary. |
| 8. Road frequencies | `module8/per_case_roads.json`, `module8/topology.json`, `module8/road_frequency.csv` | The 46 six-facility BPA solutions, 129 physical roads and their per-road counts. Each design contributes at most once to a road regardless of the selected direction. The display labels in Figure 9 add one to the stored endpoints. |

## Reconstruct the paper statistics

Run the following commands from the repository root. Choose a writable output location.

```shell
python experiment_data/analysis/build_tables.py --output reproduced/tables
```

This writes `table1_random.csv`, `table2_em.csv`, `table3_carrier_response.csv` and `table4_realized_response.csv` at the paper's display precision. `runtime_summary.csv` contains arithmetic means and the shifted geometric means with a one-second shift. `prose_statistics.csv` contains the counts, percentages and component-level changes used in the text. For Table 1, the sparse density is mean out-degree and the dense density is the generator probability. Empty gap cells in Table 3 denote an empty conditional sample.

## Re-evaluate the reference decisions from solver inputs

The following commands use the Python dependencies in `../analysis/requirements.txt`. Each command compares its recomputed values against the per-instance or per-task evidence and fails on a discrepancy. Add `--case ID` to check a single case, or `--output path.csv` to save the results.

```shell
python experiment_data/analysis/evaluate_designs.py carrier
python experiment_data/analysis/evaluate_designs.py ties
python experiment_data/analysis/evaluate_designs.py sequential
python experiment_data/analysis/evaluate_designs.py risk
```

* `carrier` checks every task on each of the 31 SL and BL designs. Under SL, the planner selects routes to optimize its own objective. Under BL, each route must also minimize carrier cost. The check holds the design fixed and searches for a cheaper feasible route to any open destination. To optimize a new SL design, use the `solve SL` command in the solver guide.
* `ties` searches the reserved arcs of each design, enumerating feasible elementary paths whose cost can match or improve the selected path. Reverse shortest-path distances bound the remaining cost. The minimum and number of minimizers are calculated with exact rational arithmetic on the binary64 arc costs and travel times. All 5,164 task checks found one minimum-cost route. The risk under worst-case tie-breaking therefore equals the selected-route risk on these designs.
* `sequential` checks the benchmark routes against all physical arcs and candidate facilities. It reconstructs the infrastructure, checks the construction budget and recalculates the robust government objective for each case. The solver guide also provides a command for generating a new sequential solution.
* The supplementary `risk` command rebuilds the original risk, conservative risk and uniform theoretical factor from the three published inputs and fixed baseline routes. At the baseline budgets all traversed roads can deviate fully. For the two smaller budget pairs, the procedure enumerates demand vertices and optimizes the shared road budget at each vertex. For the conservative LP, SciPy/HiGHS proposes primal and dual solutions; rational bounds certify the value to an absolute tolerance of `1e-5`. The reported overestimation divides the difference between the two risk functions by the original risk.

## Reproduce the empirical comparisons

The scripts below run from the repository root. Table and figure generation reads the archived observations directly. The optional solver-based checks require the extra packages shown below.

### Tables 3–4 and Figures 3–4

In `module2/realized.json`, `SL_obj` is the centralized optimum, `BL_obj` is the bilevel optimum and `naive_obj` is the realized objective after carriers choose their least-cost paths on the SL infrastructure. In `alignment.json`, `NV_objective` denotes the same realized quantity. Figure 3 measures each decision change as the size of the symmetric difference divided by the size of the union. Route arcs are indexed by task. `route_counts.json` follows the order of the paired cases and then the task index within each family.

The response check uses the recorded infrastructure and routes. It verifies all 31 primary cases and the 60 cases in Figure 4, including the control where the ratio of deviation width to nominal risk is constant across arcs within a task. The horizontal bars in Figure 4(b) use the 32 cases with deviations.

```sh
python -m pip install -r experiment_data/analysis/requirements.txt -r experiment_data/analysis/requirements-risk.txt
python experiment_data/analysis/reevaluate.py responses
```

### Traffic impacts and sensitivity

`module4/joint_traffic.json` compares the additive values against equilibrium assignments after halving capacity on all reserved arcs at once. The mean absolute relative error uses all 54 designs. The optional check uses the pinned OD file and saved baseline equilibrium. Omit `--case` to run all designs. Supply a local copy with `--od` to work offline. The target relative gap is 1e-8.

```sh
python -m pip install -r experiment_data/generation/requirements.txt
python experiment_data/generation/joint_traffic.py --case EM_SUB_s12_r1_m6 --output work/joint
```

Figure 6 reports changes in traffic impact and robust risk relative to the multiplier of one. For every design, `D0` uses the original traffic coefficients. For 12, 18 and 24 tasks, the first tested multipliers at which the selected arcs change are 200, 20 and 5.

### Figure 7

The joint grid has 29 settings on each of 18 instances. Twelve instances also have 19 one-at-a-time settings, of which five occur in both grids. The analysis retains 522 joint observations and 168 additional observations. `study_results.risk_grid` reconstructs both grids. The archive verifier checks the 60 overlapping keys and all 690 retained keys. Positive overestimation occurs in 79 of 303 EM and 11 of 387 random configurations.

The commands below require the optional HiGHS dependencies listed above. Each solve optimizes the conservative bilevel model, fixes the resulting routes, computes exact bilinear risk by MILP and evaluates the linear risk counterpart. The first command checks the maximum observed overestimation. Omit both filters for the full grid. The archived data contain the per-configuration risk values and route arc counts. For a fresh evaluation the script solves for the routes again, so alternative optimal designs can affect the comparison.

```sh
python experiment_data/analysis/reevaluate.py risk --instance R12_seed125 --setting iu0.1_v2
python experiment_data/analysis/reevaluate.py risk --instance EM_ORIG_s12_m6 --setting base
```

### Plotting environments

The default requirements can render every figure. The manuscript used Matplotlib 3.7.1 for Figures 5 and 7–9. For Figures 3, 4 and 6, use a separate Python 3.12 environment with Matplotlib 3.11.2 to match the original plotting template. Font metrics and bounding boxes can vary slightly across platforms.

```sh
python -m pip install -r experiment_data/analysis/requirements-figures-346.txt
python experiment_data/analysis/build_figures.py --figures 3 4 6 --output work/figures
```
