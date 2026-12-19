from algorithms.backtracking import solve_backtracking
from algorithms.genetic import genetic_algorithm
from algorithms.memetic import memetic_algorithm
from fitness import calculate_load_balance

BACKTRACKING = "Backtracking"
GENETIC = "Genetic Algorithm"
MEMETIC = "Memetic Algorithm"
ALL_ALGORITHMS = [BACKTRACKING, GENETIC, MEMETIC]


def default_settings():
    return {
        "runs": 5,
        "base_seed": 42,
        "time_limit": 2.0,
        "generations": 10_000,
        "population_size": 30,
        "crossover_rate": 0.8,
        "mutation_rate": 0.2,
        "elite_size": 2,
        "selection": "tournament",
        "tournament_size": 2,
        "mutation_type": "both",
        "crossover_type": "ox",
        "survivor": "generational",
        "local_search_rate": 0.3,
        "local_search_iterations": 10,
        "backtracking_time_limit": 10.0,
        "backtracking_node_limit": None,
    }


def make_backtracking(settings):
    def runner(jobs, machines, seed=None):
        return solve_backtracking(
            jobs, machines,
            time_limit=settings.get("backtracking_time_limit"),
            node_limit=settings.get("backtracking_node_limit"))
    return runner


def make_genetic(settings):
    def runner(jobs, machines, seed=None):
        return genetic_algorithm(
            jobs, machines,
            population_size=settings["population_size"],
            generations=settings["generations"],
            crossover_rate=settings["crossover_rate"],
            mutation_rate=settings["mutation_rate"],
            elite_size=settings["elite_size"],
            selection=settings.get("selection", "tournament"),
            tournament_size=settings.get("tournament_size", 2),
            mutation_type=settings.get("mutation_type", "both"),
            crossover_type=settings.get("crossover_type", "ox"),
            survivor=settings.get("survivor", "generational"),
            seed=seed, time_limit=settings.get("time_limit"))
    return runner


def make_memetic(settings):
    def runner(jobs, machines, seed=None):
        return memetic_algorithm(
            jobs, machines,
            population_size=settings["population_size"],
            generations=settings["generations"],
            crossover_rate=settings["crossover_rate"],
            mutation_rate=settings["mutation_rate"],
            local_search_rate=settings["local_search_rate"],
            elite_size=settings["elite_size"],
            local_search_iterations=settings["local_search_iterations"],
            selection=settings.get("selection", "tournament"),
            tournament_size=settings.get("tournament_size", 2),
            mutation_type=settings.get("mutation_type", "both"),
            crossover_type=settings.get("crossover_type", "ox"),
            survivor=settings.get("survivor", "generational"),
            seed=seed, time_limit=settings.get("time_limit"))
    return runner


FACTORIES = {BACKTRACKING: make_backtracking,
             GENETIC: make_genetic,
             MEMETIC: make_memetic}


def run_algorithm(algorithm, runner, jobs, machines, seed=None, run=1,
                  instance=""):
    record = {
        "instance": instance, "algorithm": algorithm, "run": run,
        "seed": seed, "valid": False, "optimal": None, "makespan": None,
        "fitness": None, "utilization": None, "load_balance": None,
        "execution_time": 0.0, "nodes": None, "error": "",
        "history": None, "schedule": None,
    }
    try:
        result = runner(jobs, machines, seed)
    except Exception as exc:
        record["error"] = f"{type(exc).__name__}: {exc}"
        return record

    record["execution_time"] = result.get("execution_time", 0.0)
    record["nodes"] = result.get("nodes")
    record["history"] = result.get("history")
    if algorithm == BACKTRACKING:
        record["optimal"] = bool(result.get("optimal"))

    if result.get("schedule") is None:
        record["error"] = "no complete schedule found within the limit"
        return record

    record.update({
        "valid": True,
        "makespan": result["makespan"],
        "fitness": result["fitness"],
        "utilization": result["utilization"],
        "load_balance": calculate_load_balance(
            result["schedule"], machines)["balance_percent"],
        "schedule": result["schedule"],
    })
    return record


def compare_algorithms(jobs, machines, settings=None, instance="",
                       algorithms=None):
    cfg = {**default_settings(), **(settings or {})}
    algorithms = algorithms or ALL_ALGORITHMS
    records = []
    for algorithm in ALL_ALGORITHMS:
        if algorithm not in algorithms:
            continue
        runner = FACTORIES[algorithm](cfg)
        if algorithm == BACKTRACKING:
            records.append(run_algorithm(algorithm, runner, jobs, machines,
                                         None, 1, instance))
            continue
        for i in range(cfg["runs"]):
            records.append(run_algorithm(
                algorithm, runner, jobs, machines,
                seed=cfg["base_seed"] + i, run=i + 1, instance=instance))
    return records
