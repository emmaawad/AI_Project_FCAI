import csv
import os
import tempfile

import comparison
from samples import load_samples
from results.results import calculate_statistics, save_results_csv

FAST = {"runs": 2, "time_limit": 0.3, "backtracking_time_limit": 1}


def test_compare_returns_all_records_with_required_keys():
    jobs, machines = load_samples()["INS010"]
    records = comparison.compare_algorithms(jobs, machines, FAST, "T1")
    assert [r["algorithm"] for r in records].count(comparison.BACKTRACKING) == 1
    assert len(records) == 1 + 2 + 2
    for r in records:
        assert r["valid"] and r["instance"] == "T1" and "nodes" in r
        assert r["makespan"] >= 1 and 0 < r["utilization"] <= 100


def test_same_seeds_are_used_for_ga_and_ma():
    jobs, machines = load_samples()["INS010"]
    records = comparison.compare_algorithms(jobs, machines, FAST, "T")
    seeds = lambda name: [r["seed"] for r in records if r["algorithm"] == name]
    assert seeds(comparison.GENETIC) == seeds(comparison.MEMETIC) == [42, 43]


def test_algorithm_subset_and_failure_are_reported_not_raised():
    jobs, machines = load_samples()["INS010"]
    only = comparison.compare_algorithms(
        jobs, machines, FAST, "T", algorithms=[comparison.GENETIC])
    assert {r["algorithm"] for r in only} == {comparison.GENETIC}

    def boom(jobs, machines, seed=None):
        raise ValueError("boom")
    r = comparison.run_algorithm("X", boom, jobs, machines)
    assert not r["valid"] and "boom" in r["error"]


def test_statistics_and_csv_roundtrip():
    jobs, machines = load_samples()["INS010"]
    records = comparison.compare_algorithms(jobs, machines, FAST, "T")
    summary = calculate_statistics(records)
    assert len(summary) == 3
    assert min(s["gap_to_best"] for s in summary) == 0
    with tempfile.TemporaryDirectory() as d:
        path = save_results_csv(records, summary, os.path.join(d, "r.csv"))
        rows = list(csv.DictReader(open(path, encoding="utf-8")))
    assert len(rows) == len(records) + 3


if __name__ == "__main__":
    tests = [v for n, v in sorted(globals().items())
             if n.startswith("test_") and callable(v)]
    for t in tests:
        t()
        print("PASS", t.__name__)
    print(f"\nAll {len(tests)} tests passed")
