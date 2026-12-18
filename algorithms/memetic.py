import random
import time

from fitness import (
    calculate_makespan,
    calculate_fitness,
    calculate_utilization,
)
from problem import validate_schedule, allowed_machines
from algorithms.genetic import (
    create_population,
    evaluate_population,
    create_new_generation,
    decode_chromosome,
)


def _score(schedule):
    return (calculate_makespan(schedule), sum(t["end"] for t in schedule))


def hill_climbing(chromosome, jobs, machines, max_iterations=10, deadline=None):
    jobs_by_id = {job["id"]: job for job in jobs}
    current = [gene.copy() for gene in chromosome]
    current_schedule = decode_chromosome(current, jobs)
    current_score = _score(current_schedule)
    n = len(current)

    def out_of_time():
        return deadline is not None and time.time() >= deadline

    for _ in range(max_iterations):
        improved = False
        order = list(range(n))
        random.shuffle(order)


        for i in order:
            gene = current[i]
            operation = next(op for op in jobs_by_id[gene["job"]]["operations"]
                             if op["id"] == gene["operation"])
            for machine in allowed_machines(operation, machines):
                if machine == gene["machine"]:
                    continue
                neighbor = current.copy()
                neighbor[i] = {**gene, "machine": machine}
                schedule = decode_chromosome(neighbor, jobs)
                score = _score(schedule)
                if score < current_score:
                    current, current_schedule = neighbor, schedule
                    current_score = score
                    improved = True
                    break
            if out_of_time():
                return current, current_schedule


        if n >= 2:
            for _try in range(n):
                i, j = random.sample(range(n), 2)
                neighbor = current.copy()
                neighbor[i], neighbor[j] = neighbor[j], neighbor[i]
                schedule = decode_chromosome(neighbor, jobs)
                score = _score(schedule)
                if score < current_score:
                    current, current_schedule = neighbor, schedule
                    current_score = score
                    improved = True
                if out_of_time():
                    return current, current_schedule

        if not improved:
            break

    return current, current_schedule


def apply_local_search(results, jobs, machines, local_search_rate=0.3,
                       max_iterations=10, deadline=None):
    updated = []
    for result in results:
        out_of_time = deadline is not None and time.time() >= deadline
        if not out_of_time and random.random() < local_search_rate:
            chromosome, schedule = hill_climbing(
                result["chromosome"], jobs, machines, max_iterations, deadline)
            updated.append({
                "chromosome": chromosome,
                "schedule": schedule,
                "makespan": calculate_makespan(schedule),
                "fitness": calculate_fitness(schedule),
            })
        else:
            updated.append(result)
    return updated


def memetic_algorithm(jobs, machines, population_size=30, generations=50,
                      crossover_rate=0.8, mutation_rate=0.2,
                      local_search_rate=0.3, elite_size=2,
                      local_search_iterations=10, seed=None,
                      time_limit=None, validate=True,
                      selection="tournament", tournament_size=2,
                      mutation_type="both", crossover_type="ox",
                      survivor="generational"):
    start_time = time.time()
    deadline = None if time_limit is None else start_time + time_limit
    if seed is not None:
        random.seed(seed)

    jobs_by_id = {job["id"]: job for job in jobs}
    population = create_population(jobs, machines, population_size)

    best = None
    history = []
    for generation in range(generations):
        results = evaluate_population(population, jobs, machines)
        results = apply_local_search(results, jobs, machines,
                                     local_search_rate,
                                     local_search_iterations, deadline)

        current_best = max(results, key=lambda r: r["fitness"])
        if best is None or current_best["fitness"] > best["fitness"]:
            best = current_best
        history.append(best["makespan"])

        if deadline is not None and time.time() >= deadline:
            break
        if generation < generations - 1:
            population = create_new_generation(
                results, population_size, jobs_by_id, machines,
                crossover_rate, mutation_rate, elite_size,
                selection, tournament_size, mutation_type,
                crossover_type, survivor)

    if validate and not validate_schedule(best["schedule"], jobs, machines):
        raise ValueError("Invalid Schedule!")

    return {
        "algorithm": "Memetic Algorithm",
        "schedule": best["schedule"],
        "makespan": best["makespan"],
        "fitness": best["fitness"],
        "utilization": calculate_utilization(best["schedule"], machines),
        "execution_time": time.time() - start_time,
        "history": history,
        "generations_run": len(history),
        "chromosome": best["chromosome"],
    }
