def calculate_makespan(schedule):
    if not schedule:
        return 0
    return max(
        task["end"] for task in schedule
    )


def calculate_fitness(schedule):

    makespan = calculate_makespan(schedule)

    return 1 / ( 1 + makespan )

def calculate_utilization(schedule, machines):

    if not schedule or not machines:
        return 0

    total_processing = sum(
        task["end"] - task["start"]
        for task in schedule
    )

    makespan = calculate_makespan(schedule)

    if makespan == 0:
        return 0

    utilization = (
        total_processing /
        (len(machines) * makespan)
    ) * 100

    return utilization


def calculate_load_balance(schedule, machines):
    loads = {machine: 0 for machine in machines}

    for task in schedule:
        loads[task["machine"]] += task["end"] - task["start"]

    if not loads:
        return {"loads": {}, "max_load": 0, "min_load": 0,
                "imbalance": 0, "balance_percent": 0}

    max_load = max(loads.values())
    min_load = min(loads.values())

    balance_percent = (min_load / max_load * 100) if max_load > 0 else 0

    return {
        "loads": loads,
        "max_load": max_load,
        "min_load": min_load,
        "imbalance": max_load - min_load,
        "balance_percent": balance_percent,
    }
