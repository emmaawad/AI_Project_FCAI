import random

from algorithms.genetic import (create_chromosome, crossover, decode_chromosome,
                                genetic_algorithm, mutate)
from samples import load_samples
from problem import allowed_machines, validate_schedule
from fitness import calculate_makespan

def _inst(name, restricted=False):
    return load_samples(use_machine_restrictions=restricted)[name]


RESULT_KEYS = {"algorithm", "schedule", "makespan", "fitness", "utilization",
               "execution_time", "history", "generations_run", "chromosome"}


def _keys(chromosome):
    return sorted((g["job"], g["operation"]) for g in chromosome)


def test_chromosome_has_every_operation_once_on_allowed_machine():
    jobs, machines = _inst("INS004", restricted=True)
    random.seed(0)
    c = create_chromosome(jobs, machines)
    assert _keys(c) == sorted((j["id"], o["id"]) for j in jobs
                              for o in j["operations"])
    ops = {(j["id"], o["id"]): o for j in jobs for o in j["operations"]}
    for g in c:
        assert g["machine"] in allowed_machines(ops[(g["job"], g["operation"])],
                                                machines)


def test_any_chromosome_decodes_to_a_valid_schedule():
    jobs, machines = _inst("INS039")
    random.seed(1)
    for _ in range(50):
        schedule = decode_chromosome(create_chromosome(jobs, machines), jobs)
        assert validate_schedule(schedule, jobs, machines)


def test_crossover_children_are_permutations_of_the_parents():
    jobs, machines = _inst("INS004")
    random.seed(2)
    for _ in range(30):
        p1, p2 = (create_chromosome(jobs, machines) for _ in range(2))
        c1, c2 = crossover(p1, p2)
        assert _keys(c1) == _keys(p1) and _keys(c2) == _keys(p1)


def test_mutation_keeps_genes_and_does_not_touch_the_parent():
    jobs, machines = _inst("INS031", restricted=True)
    jobs_by_id = {j["id"]: j for j in jobs}
    random.seed(3)
    parent = create_chromosome(jobs, machines)
    snapshot = [g.copy() for g in parent]
    child = mutate(parent, jobs_by_id, machines, mutation_rate=1.0)
    assert parent == snapshot
    assert _keys(child) == _keys(parent)


def test_ga_result_history_and_reproducibility():
    jobs, machines = _inst("INS010")
    a = genetic_algorithm(jobs, machines, population_size=12, generations=15, seed=5)
    b = genetic_algorithm(jobs, machines, population_size=12, generations=15, seed=5)
    assert RESULT_KEYS <= set(a)
    assert len(a["history"]) == a["generations_run"] == 15
    assert all(y <= x for x, y in zip(a["history"], a["history"][1:]))
    assert a["history"][-1] == a["makespan"] == calculate_makespan(a["schedule"])
    assert a["schedule"] == b["schedule"]


def test_ga_time_limit_stops_the_search():
    jobs, machines = _inst("INS003")
    r = genetic_algorithm(jobs, machines, generations=10**6, seed=1, time_limit=0.5)
    assert r["execution_time"] < 5 and r["generations_run"] < 10**6


if __name__ == "__main__":
    tests = [v for n, v in sorted(globals().items())
             if n.startswith("test_") and callable(v)]
    for t in tests:
        t()
        print("PASS", t.__name__)
    print(f"\nAll {len(tests)} tests passed")
