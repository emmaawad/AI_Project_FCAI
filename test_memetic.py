import random

from fitness import calculate_makespan
from algorithms.genetic import create_population, evaluate_population, decode_chromosome
from algorithms.memetic import apply_local_search, memetic_algorithm
from problem import validate_schedule
from samples import load_samples

INSTANCES = ["INS002", "INS019", "INS001", "INS018"]
RESULT_KEYS = {"algorithm", "schedule", "makespan", "fitness", "utilization",
               "execution_time", "history", "generations_run", "chromosome"}


def _local_search_run(name, seed, use_restrictions=False):
    jobs, machines = load_samples(
        use_machine_restrictions=use_restrictions)[name]
    random.seed(seed)
    population = create_population(jobs, machines, 10)
    before = evaluate_population(population, jobs, machines)
    after = apply_local_search(before, jobs, machines, local_search_rate=1.0)
    return jobs, machines, before, after


def test_local_search_never_makes_a_solution_worse():
    improved = 0
    for name in INSTANCES:
        for seed in (1, 2, 3):
            jobs, machines, before, after = _local_search_run(name, seed)
            for b, a in zip(before, after):
                assert a["makespan"] <= b["makespan"], (name, seed)
                assert validate_schedule(a["schedule"], jobs, machines)
                improved += a["makespan"] < b["makespan"]
    assert improved > 0, "local search never improved anything"
    print(f"  local search improved {improved} individuals")


def test_chromosome_decodes_back_to_its_schedule():
    for name in INSTANCES:
        jobs, machines, _, after = _local_search_run(name, seed=1)
        for result in after:
            decoded = decode_chromosome(result["chromosome"], jobs)
            assert decoded == result["schedule"], name
            assert calculate_makespan(decoded) == result["makespan"], name


def test_machine_restrictions_are_respected():


    improved = 0
    for name in INSTANCES:
        jobs, machines, before, after = _local_search_run(
            name, seed=1, use_restrictions=True)
        for b, a in zip(before, after):
            assert validate_schedule(a["schedule"], jobs, machines)
            assert a["makespan"] <= b["makespan"], name
            improved += a["makespan"] < b["makespan"]
    assert improved > 0, "order neighbourhood never improved anything"


def test_memetic_algorithm_result():
    jobs, machines = load_samples()["INS019"]
    result = memetic_algorithm(jobs, machines, population_size=10,
                               generations=10, seed=1)
    assert RESULT_KEYS <= set(result)
    assert result["algorithm"] == "Memetic Algorithm"
    assert validate_schedule(result["schedule"], jobs, machines)
    history = result["history"]
    assert len(history) == result["generations_run"] == 10
    assert all(b <= a for a, b in zip(history, history[1:])), \
        "best makespan must never get worse"
    assert history[-1] == result["makespan"]


def test_same_seed_gives_same_result():
    jobs, machines = load_samples()["INS001"]
    first = memetic_algorithm(jobs, machines, population_size=10,
                              generations=8, seed=7)
    second = memetic_algorithm(jobs, machines, population_size=10,
                               generations=8, seed=7)
    assert first["schedule"] == second["schedule"]


def test_time_limit_stops_the_search():
    jobs, machines = load_samples()["INS038"]
    result = memetic_algorithm(jobs, machines, generations=10**6, seed=1,
                               time_limit=1)
    assert result["execution_time"] < 5
    assert result["generations_run"] < 10**6
    assert validate_schedule(result["schedule"], jobs, machines)


if __name__ == "__main__":
    tests = [value for name, value in sorted(globals().items())
             if name.startswith("test_") and callable(value)]
    for test in tests:
        test()
        print("PASS", test.__name__)
    print(f"\nAll {len(tests)} tests passed")
