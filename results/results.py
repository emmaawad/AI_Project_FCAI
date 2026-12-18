import csv
import os
import statistics


RESULTS_DIR = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
RESULTS_PATH = os.path.join(RESULTS_DIR, "comparison_results.csv")

CSV_FIELDS = [
    "record",
    "instance",
    "algorithm",
    "run",
    "seed",
    "valid",
    "optimal",
    "makespan",
    "fitness",
    "utilization",
    "load_balance",
    "execution_time_s",
    "error",
    "successful_runs",
    "total_runs",
    "avg_makespan",
    "best_makespan",
    "makespan_stdev",
    "gap_to_best_percent",
    "avg_fitness",
    "fitness_stdev",
    "avg_utilization",
    "utilization_stdev",
    "avg_load_balance",
    "load_balance_stdev",
    "avg_execution_time_s",
    "execution_time_stdev",
]


def _mean(values):
    if not values:
        return None
    return statistics.mean(values)


def _stdev(values):
    if len(values) < 2:
        return None
    return statistics.stdev(values)


def _summarize_algorithm(results, name):
    group = [run for run in results if run["algorithm"] == name]
    successful = [run for run in group if run["valid"]]
    balances = [
        run["load_balance"] for run in successful
        if run.get("load_balance") is not None
    ]
    proofs = [
        run["optimal"] for run in group if run.get("optimal") is not None
    ]

    return {
        "algorithm": name,
        "instance": group[0].get("instance", "") if group else "",
        "valid_count": len(successful),
        "total_runs": len(group),
        "optimal": all(proofs) if proofs else None,
        "makespan": _mean([run["makespan"] for run in successful]),
        "fitness": _mean([run["fitness"] for run in successful]),
        "utilization": _mean([run["utilization"] for run in successful]),
        "load_balance": _mean(balances),
        "best_makespan": min(
            (run["makespan"] for run in successful),
            default=None,
        ),
        "makespan_stdev": _stdev([run["makespan"] for run in successful]),
        "fitness_stdev": _stdev([run["fitness"] for run in successful]),
        "utilization_stdev": _stdev([run["utilization"] for run in successful]),
        "load_balance_stdev": _stdev(balances),
        "gap_to_best": None,
        "avg_execution_time": _mean([run["execution_time"] for run in group]),
        "execution_time_stdev": _stdev(
            [run["execution_time"] for run in group]
        ),
        "errors": [run["error"] for run in group if run["error"]],
    }


def calculate_statistics(results):
    names = []
    for run in results:
        name = run["algorithm"]
        if name not in names:
            names.append(name)

    summary = [_summarize_algorithm(results, name) for name in names]

    bests = [
        item["best_makespan"] for item in summary
        if item["best_makespan"] is not None
    ]
    overall_best = min(bests, default=None)
    if overall_best:
        for item in summary:
            if item["makespan"] is not None:
                item["gap_to_best"] = (
                    (item["makespan"] - overall_best) / overall_best * 100
                )

    return summary


def _csv_value(value):
    if value is None:
        return ""
    if isinstance(value, bool):
        return "yes" if value else "no"
    return value


def _summary_fields(summary):
    return {
        "successful_runs": summary["valid_count"],
        "total_runs": summary["total_runs"],
        "avg_makespan": _csv_value(summary["makespan"]),
        "best_makespan": _csv_value(summary["best_makespan"]),
        "makespan_stdev": _csv_value(summary["makespan_stdev"]),
        "gap_to_best_percent": _csv_value(summary["gap_to_best"]),
        "avg_fitness": _csv_value(summary["fitness"]),
        "fitness_stdev": _csv_value(summary["fitness_stdev"]),
        "avg_utilization": _csv_value(summary["utilization"]),
        "utilization_stdev": _csv_value(summary["utilization_stdev"]),
        "avg_load_balance": _csv_value(summary["load_balance"]),
        "load_balance_stdev": _csv_value(summary["load_balance_stdev"]),
        "avg_execution_time_s": _csv_value(summary["avg_execution_time"]),
        "execution_time_stdev": _csv_value(summary["execution_time_stdev"]),
    }


def save_results_csv(results, summary, filepath=RESULTS_PATH):
    folder = os.path.dirname(filepath)
    if folder:
        os.makedirs(folder, exist_ok=True)

    by_name = {item["algorithm"]: item for item in summary}

    with open(filepath, "w", newline="", encoding="utf-8") as csv_file:
        writer = csv.DictWriter(csv_file, fieldnames=CSV_FIELDS)
        writer.writeheader()

        for run in results:
            algorithm_summary = by_name[run["algorithm"]]
            writer.writerow({
                "record": "run",
                "instance": run.get("instance", ""),
                "algorithm": run["algorithm"],
                "run": run["run"],
                "seed": _csv_value(run["seed"]),
                "valid": _csv_value(run["valid"]),
                "optimal": _csv_value(run.get("optimal")),
                "makespan": _csv_value(run["makespan"]),
                "fitness": _csv_value(run["fitness"]),
                "utilization": _csv_value(run["utilization"]),
                "load_balance": _csv_value(run.get("load_balance")),
                "execution_time_s": run["execution_time"],
                "error": run["error"] or "",
                **_summary_fields(algorithm_summary),
            })

        for algorithm_summary in summary:
            writer.writerow({
                "record": "summary",
                "instance": algorithm_summary["instance"],
                "algorithm": algorithm_summary["algorithm"],
                "run": "",
                "seed": "",
                "valid": (
                    f"{algorithm_summary['valid_count']}/"
                    f"{algorithm_summary['total_runs']}"
                ),
                "optimal": _csv_value(algorithm_summary["optimal"]),
                "makespan": _csv_value(algorithm_summary["makespan"]),
                "fitness": _csv_value(algorithm_summary["fitness"]),
                "utilization": _csv_value(algorithm_summary["utilization"]),
                "load_balance": _csv_value(algorithm_summary["load_balance"]),
                "execution_time_s": _csv_value(
                    algorithm_summary["avg_execution_time"]
                ),
                "error": " | ".join(algorithm_summary["errors"]),
                **_summary_fields(algorithm_summary),
            })

    return filepath


def _format_number(value, digits):
    if value is None:
        return "n/a"
    return f"{value:.{digits}f}"


def _optimal_text(value):
    if value is None:
        return "-"
    return "Yes" if value else "No"


def display_results(summary):
    headers = [
        "Algorithm",
        "Valid",
        "Optimal",
        "Makespan",
        "Gap (%)",
        "Fitness",
        "Utilization (%)",
        "Load Balance (%)",
        "Avg Time (s)",
    ]
    table = []

    for item in summary:
        if item["total_runs"] == 1:
            valid_text = "Yes" if item["valid_count"] == 1 else "No"
        else:
            valid_text = f"{item['valid_count']}/{item['total_runs']}"

        table.append([
            item["algorithm"],
            valid_text,
            _optimal_text(item["optimal"]),
            _format_number(item["makespan"], 4),
            _format_number(item["gap_to_best"], 2),
            _format_number(item["fitness"], 4),
            _format_number(item["utilization"], 4),
            _format_number(item["load_balance"], 2),
            _format_number(item["avg_execution_time"], 4),
        ])

    widths = [
        max([len(headers[column])] + [len(row[column]) for row in table])
        for column in range(len(headers))
    ]

    def format_row(cells):
        padded = [
            cell.ljust(widths[index]) for index, cell in enumerate(cells)
        ]
        return "| " + " | ".join(padded) + " |"

    separator = "+" + "+".join("-" * (width + 2) for width in widths) + "+"

    print("\n===== COMPARISON =====")
    print(separator)
    print(format_row(headers))
    print(separator)
    for row in table:
        print(format_row(row))
    print(separator)

    print(
        "\nMakespan, fitness, utilization and load balance are averages "
        "of valid schedules."
    )
    print(
        "Gap is the distance of the average makespan from the best makespan "
        "any algorithm found in this comparison."
    )
    print(
        "Optimal: Yes means the exact search finished; No means it stopped "
        "at its time limit; - means the algorithm cannot prove optimality."
    )
    print("Average time includes failed runs.")
    print("\nBest makespan and standard deviation (valid runs only):")

    for item in summary:
        print(
            f"  {item['algorithm']}: "
            f"best makespan {_format_number(item['best_makespan'], 4)}, "
            f"makespan stdev {_format_number(item['makespan_stdev'], 4)}, "
            f"fitness stdev {_format_number(item['fitness_stdev'], 4)}, "
            f"utilization stdev {_format_number(item['utilization_stdev'], 4)}"
        )

    failures = [
        (item["algorithm"], item["errors"])
        for item in summary
        if item["errors"]
    ]
    if failures:
        print("\nRuns that were not counted as successful:")
        for name, errors in failures:
            print(f"  {name}: {len(errors)} failed run(s). First message: {errors[0]}")
