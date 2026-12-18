import argparse
import os
import statistics

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
import pandas as pd

import comparison
from samples import load_samples

OUT_DIR = "operator_results"
GA, MA = comparison.GENETIC, comparison.MEMETIC


GROUPS = {
    "selection": (GA, "Parent selection",
                  [(m, {"selection": m}) for m in ("tournament", "roulette", "rank")]),
    "tournament_size": (GA, "Tournament size",
                        [(str(k), {"tournament_size": k}) for k in (2, 3, 5, 7)]),
    "crossover": (GA, "Crossover",
                  [("OX", {}),
                   ("none (rate 0)", {"crossover_rate": 0.0})]),
    "crossover_type": (GA, "Crossover type",
                       [("OX", {"crossover_type": "ox"}),
                        ("one-point order", {"crossover_type": "one_point"}),
                        ("none (rate 0)", {"crossover_rate": 0.0})]),
    "survivor": (GA, "Survivor selection (GA)",
                 [("generational + elite 2", {"survivor": "generational"}),
                  ("replace first worse", {"survivor": "replace_first_worse"})]),
    "survivor_ma": (MA, "Survivor selection (MA)",
                    [("generational + elite 2", {"survivor": "generational"}),
                     ("replace first worse", {"survivor": "replace_first_worse"})]),
    "mutation": (GA, "Mutation",
                 [(m, {"mutation_type": m}) for m in
                  ("both", "swap", "machine", "inversion")]
                 + [("none (rate 0)", {"mutation_rate": 0.0})]),
    "elitism": (GA, "Elite size",
                [(str(k), {"elite_size": k}) for k in (0, 1, 2, 5, 10)]),
    "population": (GA, "Population size (GA)",
                   [(str(k), {"population_size": k}) for k in (10, 30, 50, 100)]),
    "population_ma": (MA, "Population size (MA)",
                      [(str(k), {"population_size": k}) for k in (10, 30, 50, 100)]),
    "local_search": (MA, "Local-search rate",
                     [(str(k), {"local_search_rate": k}) for k in (0.0, 0.1, 0.3, 0.6, 1.0)]),
    "ls_iterations": (MA, "Local-search iterations",
                      [(str(k), {"local_search_iterations": k}) for k in (1, 5, 10, 20)]),
}
FACTORIES = {GA: comparison.make_genetic, MA: comparison.make_memetic}


def run_group(name, samples, instances, runs, time_limit):
    algo, title, levels = GROUPS[name]
    base = comparison.default_settings()
    rows = []
    for label, override in levels:
        settings = {**base, **override, "time_limit": time_limit}
        runner = FACTORIES[algo](settings)
        for inst in instances:
            jobs, machines = samples[inst]
            spans = []
            for i in range(runs):
                r = comparison.run_algorithm(algo, runner, jobs, machines,
                                             seed=base["base_seed"] + i)
                if r["valid"]:
                    spans.append(r["makespan"])
            rows.append({"group": name, "factor": title, "algorithm": algo,
                         "level": label, "instance": inst,
                         "avg_makespan": statistics.mean(spans),
                         "best_makespan": min(spans),
                         "stdev": statistics.stdev(spans) if len(spans) > 1 else 0.0,
                         "valid_runs": len(spans)})
        print(f"{name} / {label}: done", flush=True)
    return rows


def plot_all(df):
    summary = []
    for name, (algo, title, levels) in GROUPS.items():
        part = df[df["group"] == name].copy()
        if part.empty:
            continue
        order = [lab for lab, _ in levels if lab in set(part["level"])]
        best = part.groupby("instance")["avg_makespan"].transform("min")
        part["rel"] = part["avg_makespan"] / best
        g = part.groupby("level").agg(rel=("rel", "mean"), rel_std=("rel", "std"),
                                      avg_makespan=("avg_makespan", "mean")).loc[order]
        g["rel_std"] = g["rel_std"].fillna(0)
        summary.append(g.reset_index().assign(group=name, factor=title, algorithm=algo))
        fig, ax = plt.subplots(figsize=(6.5, 4))
        ax.bar(g.index, (g["rel"] - 1) * 100, yerr=g["rel_std"] * 100, capsize=4)
        ax.set_title(f"{title} - {'GA' if algo == GA else 'MA'}")
        ax.set_ylabel("Mean gap to best level (%)  (lower is better)")
        plt.xticks(rotation=20); fig.tight_layout()
        fig.savefig(os.path.join(OUT_DIR, f"{name}.png"), dpi=130)
        plt.close(fig)
    if summary:
        pd.concat(summary).to_csv(os.path.join(OUT_DIR, "operators_summary.csv"),
                                  index=False)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--groups", nargs="*", choices=list(GROUPS))
    ap.add_argument("--instances", nargs="*",
                    default=["INS001", "INS016", "INS038", "INS032"])
    ap.add_argument("--runs", type=int, default=6)
    ap.add_argument("--time-limit", type=float, default=0.5)
    ap.add_argument("--plot-only", action="store_true")
    args = ap.parse_args()

    os.makedirs(OUT_DIR, exist_ok=True)
    path = os.path.join(OUT_DIR, "operators.csv")
    old = pd.read_csv(path) if os.path.exists(path) else pd.DataFrame()
    if not args.plot_only:
        samples = load_samples()
        new = []
        for name in args.groups or []:
            new += run_group(name, samples, args.instances, args.runs,
                             args.time_limit)
        if new:
            df_new = pd.DataFrame(new)
            if len(old):
                old = old[~old["group"].isin(df_new["group"].unique())]
            old = pd.concat([old, df_new], ignore_index=True)
            old.to_csv(path, index=False)
    if len(old):
        plot_all(old)
        print(f"Saved to {OUT_DIR}/")


if __name__ == "__main__":
    main()
