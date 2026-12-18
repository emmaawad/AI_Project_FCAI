import bisect
import random
import sys
import time

from problem import validate_schedule, allowed_machines
from fitness import (
    calculate_makespan,
    calculate_fitness,
    calculate_utilization,
)

MAX_VISITED_STATES = 1_000_000


def find_earliest_start(intervals, duration, release_time):
    start = release_time
    for task_start, task_end in intervals:
        if start + duration <= task_start:
            break
        if start < task_end:
            start = task_end
    return start


def _topological_order(jobs):
    jobs_by_id = {job["id"]: job for job in jobs}
    order, seen = [], set()

    def visit(job_id):
        if job_id in seen:
            return
        seen.add(job_id)
        for dep in jobs_by_id[job_id].get("dependencies", []):
            visit(dep)
        order.append(job_id)

    for job in jobs:
        visit(job["id"])
    return order


def solve_backtracking(jobs, machines, time_limit=None, initial_schedule=None,
                       use_symmetry=True, use_dedup=True, validate=True,
                       node_limit=None, use_lower_bound=True):
    start_time = time.time()
    if not machines:
        raise ValueError("At least one machine is required.")

    jobs_by_id = {job["id"]: job for job in jobs}
    job_index = {job["id"]: i for i, job in enumerate(jobs)}
    topo = _topological_order(jobs)
    total_operations = sum(len(job["operations"]) for job in jobs)

    sys.setrecursionlimit(max(sys.getrecursionlimit(), total_operations + 500))
    total_work = sum(op["duration"] for job in jobs for op in job["operations"])
    global_lb = -(-total_work // len(machines))
    suffix = {}
    for job in jobs:
        sums = [0]
        for op in reversed(job["operations"]):
            sums.append(sums[-1] + op["duration"])
        suffix[job["id"]] = list(reversed(sums))
    forced = {m: 0 for m in machines}
    for job in jobs:
        for op in job["operations"]:
            allowed = allowed_machines(op, machines)
            if len(allowed) == 1:
                forced[allowed[0]] += op["duration"]
    symmetric = use_symmetry and all(
        set(allowed_machines(op, machines)) == set(machines)
        for job in jobs for op in job["operations"]
    )
    schedule = []
    count = {job["id"]: 0 for job in jobs}
    job_ready = {job["id"]: 0 for job in jobs}
    job_done_end = {}
    machine_tasks = {m: [] for m in machines}
    machine_load = {m: 0 for m in machines}

    best_schedule = None
    best_makespan = float("inf")
    if initial_schedule:
        best_schedule = [task.copy() for task in initial_schedule]
        best_makespan = calculate_makespan(best_schedule)

    nodes = 0
    timed_out = False
    node_limit_reached = False
    stopped = False
    visited = set()
    rng = random.Random(12345)
    zobrist = {}

    def zob(key):
        value = zobrist.get(key)
        if value is None:
            value = rng.getrandbits(64)
            zobrist[key] = value
        return value

    def lower_bound(current_makespan):
        lb = max(current_makespan, global_lb)
        for m in machines:
            lb = max(lb, machine_load[m] + forced[m])
        finish = {}
        for job_id in topo:
            c = count[job_id]
            job = jobs_by_id[job_id]
            if c == len(job["operations"]):
                finish[job_id] = job_done_end[job_id]
                continue
            if c > 0:
                begin = job_ready[job_id]
            else:
                begin = max((finish[d] for d in job.get("dependencies", [])),
                            default=0)
            finish[job_id] = begin + suffix[job_id][c]
            lb = max(lb, finish[job_id])
        return lb

    def backtrack(current_makespan, state_hash):
        nonlocal best_schedule, best_makespan, nodes, timed_out
        nonlocal node_limit_reached, stopped
        if stopped:
            return
        if node_limit is not None and nodes >= node_limit:
            node_limit_reached = stopped = True
            return
        nodes += 1
        if (time_limit is not None and nodes % 256 == 0
                and time.time() - start_time > time_limit):
            timed_out = stopped = True
            return

        if len(schedule) == total_operations:
            if current_makespan < best_makespan:
                best_makespan = current_makespan
                best_schedule = [task.copy() for task in schedule]
            return

        if use_dedup:
            if state_hash in visited:
                return
            if len(visited) < MAX_VISITED_STATES:
                visited.add(state_hash)


        bound = lower_bound(current_makespan) if use_lower_bound else current_makespan
        if bound >= best_makespan:
            return

        candidates = []
        for job in jobs:
            job_id = job["id"]
            c = count[job_id]
            operations = job["operations"]
            if c == len(operations):
                continue
            if c == 0:
                dependencies = job.get("dependencies", [])
                if not all(dep in job_done_end for dep in dependencies):
                    continue
                release = max((job_done_end[d] for d in dependencies), default=0)
            else:
                release = job_ready[job_id]

            operation = operations[c]
            duration = operation["duration"]
            empty_seen = False
            for machine in allowed_machines(operation, machines):
                if symmetric and not machine_tasks[machine]:
                    if empty_seen:
                        continue
                    empty_seen = True
                start = find_earliest_start(machine_tasks[machine],
                                            duration, release)
                candidates.append((start + duration, start,
                                   job_index[job_id], machine, c))

        candidates.sort(key=lambda cand: (cand[0], cand[1], cand[2]))

        for end, start, ji, machine, c in candidates:
            job = jobs[ji]
            job_id = job["id"]
            operation = job["operations"][c]
            duration = operation["duration"]
            schedule.append({"job": job_id, "operation": operation["id"],
                             "machine": machine, "start": start, "end": end})
            bisect.insort(machine_tasks[machine], (start, end))
            count[job_id] += 1
            previous_ready = job_ready[job_id]
            job_ready[job_id] = end
            finished = count[job_id] == len(job["operations"])
            if finished:
                job_done_end[job_id] = end
            machine_load[machine] += duration
            single = len(allowed_machines(operation, machines)) == 1
            if single:
                forced[machine] -= duration

            backtrack(max(current_makespan, end),
                      state_hash ^ zob((job_id, operation["id"], machine, start)))
            if single:
                forced[machine] += duration
            machine_load[machine] -= duration
            if finished:
                del job_done_end[job_id]
            job_ready[job_id] = previous_ready
            count[job_id] -= 1
            tasks = machine_tasks[machine]
            del tasks[bisect.bisect_left(tasks, (start, end))]
            schedule.pop()

            if stopped:
                return

    backtrack(0, 0)
    execution_time = time.time() - start_time

    result = {
        "algorithm": "Backtracking",
        "schedule": None,
        "makespan": None,
        "fitness": None,
        "utilization": None,
        "execution_time": execution_time,
        "nodes": nodes,
        "optimal": not stopped,
        "timed_out": timed_out,
        "node_limit_reached": node_limit_reached,
    }
    if best_schedule is None:
        return result

    if validate and not validate_schedule(best_schedule, jobs, machines):
        raise ValueError("Invalid Schedule!")

    result.update({
        "schedule": best_schedule,
        "makespan": best_makespan,
        "fitness": calculate_fitness(best_schedule),
        "utilization": calculate_utilization(best_schedule, machines),
    })
    return result
