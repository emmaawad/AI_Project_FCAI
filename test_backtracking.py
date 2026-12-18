import itertools

from algorithms.backtracking import solve_backtracking
from algorithms.genetic import genetic_algorithm, decode_chromosome
from algorithms.memetic import memetic_algorithm
from fitness import calculate_makespan
from tiny_problems import MEDIUM_CASE, TINY_CASES
from problem import allowed_machines, validate_schedule
from samples import load_samples


def brute_force(jobs, machines):
    ops = [(j["id"], o) for j in jobs for o in j["operations"]]
    best = float("inf")
    for order in itertools.permutations(range(len(ops))):
        for assign in itertools.product(
                *[allowed_machines(o, machines) for _, o in ops]):
            chromosome = [{"job": ops[i][0], "operation": ops[i][1]["id"],
                           "machine": assign[i]} for i in order]
            best = min(best, calculate_makespan(
                decode_chromosome(chromosome, jobs)))
    return best


def test_backtracking_matches_brute_force():
    for case, (jobs, machines) in enumerate(TINY_CASES):
        result = solve_backtracking(jobs, machines)
        assert result["optimal"]
        assert validate_schedule(result["schedule"], jobs, machines)
        assert result["makespan"] == brute_force(jobs, machines), case


def test_symmetry_and_dedup_do_not_change_optimum():
    jobs, machines = MEDIUM_CASE
    full = solve_backtracking(jobs, machines)
    plain = solve_backtracking(jobs, machines, use_symmetry=False,
                               use_dedup=False)
    assert full["makespan"] == plain["makespan"]
    assert full["nodes"] <= plain["nodes"]


def test_node_limit_is_deterministic_and_respected():
    jobs, machines = load_samples()["INS001"]
    a = solve_backtracking(jobs, machines, node_limit=5000)
    b = solve_backtracking(jobs, machines, node_limit=5000)
    assert a["nodes"] == b["nodes"] == 5000
    assert a["node_limit_reached"] and not a["optimal"]
    assert a["makespan"] == b["makespan"]
    assert a["schedule"] == b["schedule"]


def test_ga_and_ma_never_beat_proven_optimum():
    samples = load_samples()
    for name in ("INS002", "INS007", "INS015", "INS050"):
        jobs, machines = samples[name]
        exact = solve_backtracking(jobs, machines, time_limit=20)
        if not exact["optimal"]:
            continue
        for algo in (genetic_algorithm, memetic_algorithm):
            r = algo(jobs, machines, population_size=20, generations=30,
                     seed=1)
            assert r["makespan"] >= exact["makespan"], (name, algo.__name__)


def test_ga_handles_job_dependencies():
    jobs, machines = load_samples()["INS039"]
    assert any(j["dependencies"] for j in jobs)
    for algo in (genetic_algorithm, memetic_algorithm):
        r = algo(jobs, machines, population_size=10, generations=10, seed=1)
        assert validate_schedule(r["schedule"], jobs, machines)


if __name__ == "__main__":
    tests = [v for n, v in sorted(globals().items())
             if n.startswith("test_") and callable(v)]
    for t in tests:
        t()
        print("PASS", t.__name__)
    print(f"\nAll {len(tests)} tests passed")
