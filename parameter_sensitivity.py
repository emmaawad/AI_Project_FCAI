import argparse
import os
import statistics

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
import pandas as pd

import comparison
from samples import load_samples

OUT_DIR = "sensitivity_results"

GRID = {

    "population_size":   (comparison.GENETIC, [10, 20, 30, 50, 100]),
    "mutation_rate":     (comparison.GENETIC, [0.0, 0.1, 0.2, 0.4, 0.6]),
    "crossover_rate":    (comparison.GENETIC, [0.2, 0.5, 0.8, 1.0]),
    "local_search_rate": (comparison.MEMETIC, [0.0, 0.1, 0.3, 0.6, 1.0]),
}


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--instances", nargs="*", default=["INS001", "INS016", "INS038"])
    ap.add_argument("--runs", type=int, default=5)
    ap.add_argument("--time-limit", type=float, default=1)
    args = ap.parse_args()

    samples = load_samples()
    factories = {comparison.GENETIC: comparison.make_genetic,
                 comparison.MEMETIC: comparison.make_memetic}
    base = comparison.default_settings()
    rows = []
    for name in args.instances:
        jobs, machines = samples[name]
        for param, (algo, values) in GRID.items():
            for value in values:
                settings = {**base, param: value, "time_limit": args.time_limit}
                runner = factories[algo](settings)
                spans = []
                for i in range(args.runs):
                    r = comparison.run_algorithm(
                        algo, runner, jobs, machines, seed=base["base_seed"] + i)
                    if r["valid"]:
                        spans.append(r["makespan"])
                if not spans:
                    print(f"{name} {param}={value}: no valid run, skipped")
                    continue
                rows.append({"instance": name, "algorithm": algo,
                             "parameter": param, "value": value,
                             "avg_makespan": statistics.mean(spans),
                             "best_makespan": min(spans),
                             "stdev": statistics.stdev(spans) if len(spans) > 1 else 0})
                print(f"{name} {param}={value}: avg {rows[-1]['avg_makespan']:.2f}")

    os.makedirs(OUT_DIR, exist_ok=True)
    df = pd.DataFrame(rows)
    df.to_csv(os.path.join(OUT_DIR, "sensitivity.csv"), index=False)

    for param in GRID:
        part = df[df["parameter"] == param].copy()

        part["rel"] = part["avg_makespan"] / part.groupby("instance")["avg_makespan"].transform("min")
        ax = part.pivot(index="value", columns="instance", values="rel").plot(
            marker="o", figsize=(7, 4))
        ax.set_title(f"Effect of {param} ({GRID[param][0]})")
        ax.set_xlabel(param); ax.set_ylabel("Avg makespan / best avg (lower is better)")
        plt.tight_layout()
        plt.savefig(os.path.join(OUT_DIR, f"{param}.png"), dpi=130)
        plt.close()
    print(f"\nSaved to {OUT_DIR}/")


if __name__ == "__main__":
    main()
