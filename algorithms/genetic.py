import bisect
import random
import time

from fitness import (
    calculate_makespan,
    calculate_fitness,
    calculate_utilization,
)
from problem import allowed_machines, validate_schedule

def create_chromosome(jobs, machines):
    chromosome = []
    for job in jobs:
        for operation in job["operations"]:
            chromosome.append({
                "job": job["id"],
                "operation": operation["id"],
                "machine": random.choice(allowed_machines(operation, machines)),
            })
    random.shuffle(chromosome)
    return chromosome


def create_population(jobs, machines, population_size):
    return [create_chromosome(jobs, machines) for _ in range(population_size)]
def _earliest_start(intervals, duration, release_time):
    start = release_time
    for task_start, task_end in intervals:
        if start + duration <= task_start:
            break
        if start < task_end:
            start = task_end
    return start


def decode_chromosome(chromosome, jobs):
    jobs_by_id = {job["id"]: job for job in jobs}
    next_op = {job["id"]: 0 for job in jobs}
    job_ready = {job["id"]: 0 for job in jobs}
    job_end = {}
    machine_intervals = {}
    schedule = []

    pending = list(chromosome)
    while pending:
        remaining = []
        progress = False
        for gene in pending:
            job_id = gene["job"]
            job = jobs_by_id[job_id]
            operations = job["operations"]
            operation = operations[next_op[job_id]]

            dependencies = job.get("dependencies", [])
            if (operation["id"] != gene["operation"]
                    or not all(dep in job_end for dep in dependencies)):
                remaining.append(gene)
                continue

            release = job_ready[job_id]
            if next_op[job_id] == 0:
                for dep in dependencies:
                    release = max(release, job_end[dep])

            machine = gene["machine"]
            intervals = machine_intervals.setdefault(machine, [])
            start = _earliest_start(intervals, operation["duration"], release)
            end = start + operation["duration"]
            bisect.insort(intervals, (start, end))

            schedule.append({
                "job": job_id,
                "operation": operation["id"],
                "machine": machine,
                "start": start,
                "end": end,
            })
            job_ready[job_id] = end
            next_op[job_id] += 1
            if next_op[job_id] == len(operations):
                job_end[job_id] = end
            progress = True

        if not progress:
            raise ValueError("Could not create a valid schedule!")
        pending = remaining
    return schedule
def evaluate_population(population, jobs, machines):
    results = []
    for chromosome in population:
        schedule = decode_chromosome(chromosome, jobs)
        results.append({
            "chromosome": chromosome,
            "schedule": schedule,
            "makespan": calculate_makespan(schedule),
            "fitness": calculate_fitness(schedule),
        })
    return results
def select_parent(results, tournament_size=2):
    tournament = random.sample(results, min(tournament_size, len(results)))
    return max(tournament, key=lambda result: result["fitness"])


def select_parent_by(results, method="tournament", tournament_size=2):
    if method == "tournament":
        return select_parent(results, tournament_size)
    if method == "roulette":
        weights = [r["fitness"] for r in results]
    elif method == "rank":
        order = sorted(range(len(results)), key=lambda i: results[i]["fitness"],
                       reverse=True)
        weights = [0] * len(results)
        for rank, i in enumerate(order, 1):
            weights[i] = 1 / rank
    else:
        raise ValueError(f"unknown selection method: {method}")
    return random.choices(results, weights=weights, k=1)[0]


def crossover(parent1, parent2):
    n = len(parent1)
    if n != len(parent2):
        raise ValueError("parents must have the same length!")
    if n < 2:
        return [g.copy() for g in parent1], [g.copy() for g in parent2]

    point1, point2 = sorted(random.sample(range(n), 2))

    def make_child(first, second):
        child = [None] * n
        child[point1:point2 + 1] = [g.copy() for g in first[point1:point2 + 1]]
        used = {(g["job"], g["operation"]) for g in child if g is not None}
        second_order = second[point2 + 1:] + second[:point2 + 1]
        remaining = [g for g in second_order
                     if (g["job"], g["operation"]) not in used]
        positions = list(range(point2 + 1, n)) + list(range(0, point1))
        for position, gene in zip(positions, remaining):
            child[position] = gene.copy()
        return child

    return make_child(parent1, parent2), make_child(parent2, parent1)


def crossover_one_point(parent1, parent2):
    n = len(parent1)
    if n != len(parent2):
        raise ValueError("parents must have the same length!")
    if n < 2:
        return [g.copy() for g in parent1], [g.copy() for g in parent2]
    cut = random.randint(1, n - 1)

    def make_child(first, second):
        head = [g.copy() for g in first[:cut]]
        used = {(g["job"], g["operation"]) for g in head}
        tail = [g.copy() for g in second
                if (g["job"], g["operation"]) not in used]
        return head + tail

    return make_child(parent1, parent2), make_child(parent2, parent1)


CROSSOVERS = {"ox": crossover, "one_point": crossover_one_point}


def crossover_by(parent1, parent2, kind="ox"):
    if kind not in CROSSOVERS:
        raise ValueError(f"unknown crossover type: {kind}")
    return CROSSOVERS[kind](parent1, parent2)


def mutate(chromosome, jobs_by_id, machines, mutation_rate=0.2,
           mutation_type="both"):
    chromosome = [gene.copy() for gene in chromosome]

    if (mutation_type in ("both", "swap") and len(chromosome) >= 2
            and random.random() < mutation_rate):
        i, j = random.sample(range(len(chromosome)), 2)
        chromosome[i], chromosome[j] = chromosome[j], chromosome[i]

    if (mutation_type == "inversion" and len(chromosome) >= 2
            and random.random() < mutation_rate):
        i, j = sorted(random.sample(range(len(chromosome)), 2))
        chromosome[i:j + 1] = chromosome[i:j + 1][::-1]

    if mutation_type in ("both", "machine") and random.random() < mutation_rate:
        gene = random.choice(chromosome)
        operation = next(op for op in jobs_by_id[gene["job"]]["operations"]
                         if op["id"] == gene["operation"])
        gene["machine"] = random.choice(allowed_machines(operation, machines))

    return chromosome


def create_new_generation(results, population_size, jobs_by_id, machines,
                          crossover_rate=0.8, mutation_rate=0.2, elite_size=2,
                          selection="tournament", tournament_size=2,
                          mutation_type="both", crossover_type="ox",
                          survivor="generational"):
    if survivor not in ("generational", "replace_first_worse"):
        raise ValueError(f"unknown survivor selection: {survivor}")
    ranked = sorted(results, key=lambda r: r["fitness"], reverse=True)
    if survivor == "generational":
        elite_size = min(elite_size, population_size)
        new_population = [[g.copy() for g in r["chromosome"]]
                          for r in ranked[:elite_size]]
    else:
        new_population = []

    while len(new_population) < population_size:
        parent1 = select_parent_by(results, selection, tournament_size)["chromosome"]
        parent2 = select_parent_by(results, selection, tournament_size)["chromosome"]
        if random.random() < crossover_rate:
            child1, child2 = crossover_by(parent1, parent2, crossover_type)
        else:
            child1 = [g.copy() for g in parent1]
            child2 = [g.copy() for g in parent2]
        new_population.append(mutate(child1, jobs_by_id, machines,
                                     mutation_rate, mutation_type))
        if len(new_population) < population_size:
            new_population.append(mutate(child2, jobs_by_id, machines,
                                         mutation_rate, mutation_type))

    if survivor == "replace_first_worse":
        children = evaluate_population(new_population,
                                       list(jobs_by_id.values()), machines)
        population = list(ranked)
        for child in children:
            population.sort(key=lambda r: r["fitness"], reverse=True)
            for i, member in enumerate(population):
                if member["fitness"] < child["fitness"]:
                    population[i] = child
                    break
        new_population = [[g.copy() for g in r["chromosome"]]
                          for r in population]
    return new_population


def genetic_algorithm(jobs, machines, population_size=50, generations=100,
                      crossover_rate=0.8, mutation_rate=0.2, elite_size=2,
                      seed=None, time_limit=None, validate=True,
                      selection="tournament", tournament_size=2,
                      mutation_type="both", crossover_type="ox",
                      survivor="generational"):
    start_time = time.time()
    if seed is not None:
        random.seed(seed)

    jobs_by_id = {job["id"]: job for job in jobs}
    population = create_population(jobs, machines, population_size)

    best = None
    history = []
    for generation in range(generations):
        results = evaluate_population(population, jobs, machines)
        current_best = max(results, key=lambda r: r["fitness"])
        if best is None or current_best["fitness"] > best["fitness"]:
            best = current_best
        history.append(best["makespan"])

        if time_limit is not None and time.time() - start_time >= time_limit:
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
        "algorithm": "Genetic Algorithm",
        "schedule": best["schedule"],
        "makespan": best["makespan"],
        "fitness": best["fitness"],
        "utilization": calculate_utilization(best["schedule"], machines),
        "execution_time": time.time() - start_time,
        "history": history,
        "generations_run": len(history),
        "chromosome": best["chromosome"],
    }
