# AI_Project_FCAI
# Job Scheduling Problem Solver

**AI310 / CS361 - Project 17**

A job-scheduling solver that minimises the **makespan** (the finishing time of the
last operation). Jobs are made of ordered operations that run on several machines,
with optional machine restrictions and job dependencies. The project compares three
algorithms under equal conditions:

- **Backtracking** (branch and bound): exact search that can prove optimality on small instances
- **Genetic Algorithm (GA)**: order-based chromosome with a schedule decoder
- **Memetic Algorithm (MA)**: GA combined with hill-climbing local search

The full report is in [`docs/Job_Scheduling_Problem_Solver_Project_Report.docx`](docs/Job_Scheduling_Problem_Solver_Project_Report.docx).

## Features

- Enter a problem manually or load one of the 50 instances of the dataset
- Validation of the problem (unique ids, integer durations, known machines, no dependency cycles)
- Adjustable GA / MA / Backtracking parameters
- Fair comparison: same instance, same time budget, same random seeds
- Validation of every produced schedule
- Results table (makespan, gap, utilisation, load balance, time), Gantt charts, convergence curves, CSV download

## Install and run

    pip install -r requirements.txt
    python main.py                      # Streamlit UI
    python run_tests.py                 # all unit tests

## Results summary

Average gap to the best known makespan (10 runs per instance for GA/MA, 2 s per run,
Backtracking stopped at 200,000 nodes):

| Experiment | Instances | Backtracking | Genetic Algorithm | Memetic Algorithm |
|---|---|---|---|---|
| A: free machines | 12 | 0.18 % | 0.14 % | **0.00 %** |
| B: restricted machines | 12 | **0.00 %** | 0.44 % | 0.31 % |
| C: hard instances (Backtracking hits its limit) | 6 | 12.41 % | 1.15 % | **0.05 %** |

Backtracking is fastest and proves optimality on the small and medium instances, but on
the hard instances it stops at its limit and the Memetic Algorithm finds clearly better
schedules. Details and plots are in `experiment_results*/`, `operator_results/`,
`sensitivity_results/` and `ablation_results/`.

### Example Gantt charts (instance INS039)

| Backtracking | Genetic | Memetic |
|---|---|---|
| ![Backtracking](gantt_results/gantt_INS039_Backtracking.png) | ![Genetic](gantt_results/gantt_INS039_Genetic.png) | ![Memetic](gantt_results/gantt_INS039_Memetic.png) |

## Team

| Member | Contribution |
|---|---|
| Menna Alaa | Dataset preprocessing, problem representation, objective function, report |
| Habiba Essam | Genetic Algorithm, operators, parameter sensitivity |
| Rahma Abd Eltawab | Memetic Algorithm, local search, experiments |
| Nermeen Labib | User interface |
| Habiba Hossam | Backtracking Algorithm |
| Mohammed Bekhet | Comparison, testing |

## Layout
| File | Purpose |
|---|---|
| `problem.py` | console input, problem validation, schedule validation |
| `fitness.py` | makespan, fitness = 1/(1+makespan), utilization, load balance |
| `algorithms/backtracking.py` | exact search: lower bound, symmetry breaking, state dedup, node/time limit |
| `algorithms/genetic.py` | chromosome, decoder, tournament selection, order crossover, mutation, elitism |
| `algorithms/memetic.py` | GA + local search (machine reassignment, order swap) |
| `comparison.py` | runs the 3 algorithms under equal conditions, returns run records |
| `results/results.py` | statistics, console table, CSV |
| `samples.py` | loads the instances of the dataset |
| `tiny_problems.py` | small hand-written problems for the unit tests |
| `datapreprocessing.py` | dataset.csv -> dataset_clean.csv (incl. job dependencies), EDA plots |
| `run_experiments.py` | batch experiments -> `experiment_results/` |
| `parameter_sensitivity.py` | hyper-parameter study -> `sensitivity_results/` |
| `backtracking_ablation.py` | effect of lower bound / symmetry breaking / state dedup on nodes and time -> `ablation_results/` |
| `make_gantt_images.py` | Gantt PNGs of real schedules -> `gantt_results/` |
| `operators_experiment.py` | effect of selection / tournament size / crossover / mutation / elitism / population / local search -> `operator_results/` |
| `visualization.py`, `main.py` | Streamlit UI and launcher |

## GA / MA operators
All GA operators follow the lecture (Lecture 7).
`selection`: tournament (default size 2) | roulette (fitness proportionate) |
rank (k-th best chosen with probability ~ 1/k) - crossover: order crossover (OX) -
`mutation_type`: both (swap + machine reassignment) | swap | machine | inversion -
`crossover_type`: ox (order crossover, TSP example) | one_point (one-point order crossover, 8-Queens example) -
survivors (`survivor`): generational (default, with `elite_size` elitism) | replace_first_worse
(Lecture 7: sort the population by decreasing fitness and replace the first member that is worse than the new child).

## Dataset
There is ONE dataset: `dataset.csv` (50 instances). It contains the job
dependencies in the column `job_dependencies` ("J1;J3" = the job starts only
after J1 and J3 end, empty = none). `datapreprocessing.py` cleans everything,
including the dependency checks, into `dataset_clean.csv`.

## Experiments for the report
Settings used in the report (all runs: 10 runs per instance for GA/MA, 2 s per run,
Backtracking stopped at 200,000 nodes). Instances are the 12 picked by
`--per-size 4` (A, free machines; B, restricted) and the 6 instances that
Backtracking cannot prove optimal (C).

    python datapreprocessing.py
    # A: 12 neutral instances, free machines
    python run_experiments.py --per-size 4 --runs 10 --time-limit 2
    # B: same instances, restricted machines
    python run_experiments.py --restricted --per-size 4 --runs 10 --time-limit 2 --out-dir experiment_results_restricted
    # C: hard instances (Backtracking hits the node limit)
    python run_experiments.py --runs 10 --time-limit 2 --out-dir experiment_results_hard --instances INS001 INS004 INS016 INS046 INS032 INS038
    # operator / parameter studies (default instances: INS001 INS016 INS038 INS032)
    python operators_experiment.py --groups selection tournament_size crossover mutation
    python operators_experiment.py --groups crossover_type survivor survivor_ma
    python operators_experiment.py --groups elitism population population_ma local_search ls_iterations
    python parameter_sensitivity.py --runs 5 --time-limit 0.8
    python backtracking_ablation.py
    python make_gantt_images.py
    # long runs can be split with --instances / --out-dir and combined with:
    python run_experiments.py --merge dirA dirB dirC --out-dir experiment_results

Notes: "optimal" for Backtracking means optimal within the decoder's search
space (each operation placed at its earliest feasible start on a machine);
when it stops at its limit the result is only the best found.
