def _ask_int(prompt, minimum=1):

    while True:
        try:
            value = int(input(prompt))
        except ValueError:
            print("Please enter a whole number.")
            continue
        if value < minimum:
            print(f"The value must be at least {minimum}.")
            continue
        return value


def _ask_yes_no(prompt):
    while True:
        answer = input(prompt).strip().lower()
        if answer in ("yes", "y"):
            return True
        if answer in ("no", "n"):
            return False
        print("Please answer yes or no.")


def _ask_number_list(prompt, low, high):

    while True:
        text = input(prompt).strip()
        if not text:
            return []
        try:
            values = [int(x) for x in text.split(",")]
        except ValueError:
            print("Use numbers separated by commas, e.g. 1,3")
            continue
        if any(v < low or v > high for v in values):
            print(f"Every number must be between {low} and {high}.")
            continue
        return sorted(set(values))


def get_problem_input():
    num_jobs = _ask_int("Enter number of Jobs: ")
    num_machines = _ask_int("Enter number of Machines: ")
    machines = [f"M{i + 1}" for i in range(num_machines)]
    restrict = _ask_yes_no(
        "Do some operations need specific machines? (yes/no): "
    )

    jobs = []
    for i in range(num_jobs):
        job_id = f"J{i + 1}"
        n_ops = _ask_int(f"Enter number of operations for {job_id}: ")

        operations = []
        for k in range(n_ops):
            duration = _ask_int(f"Enter duration of {job_id} O{k + 1}: ")
            operation = {"id": f"O{k + 1}", "duration": duration}
            if restrict:
                allowed = _ask_number_list(
                    f"Allowed machines for {job_id} O{k + 1} "
                    f"(e.g. 1,3 - Enter for any): ",
                    1, num_machines,
                )
                if allowed:
                    operation["machines"] = [f"M{m}" for m in allowed]
            operations.append(operation)

        dependencies = []
        if i > 0 and _ask_yes_no(f"Does {job_id} have dependencies? (yes/no): "):
            deps = _ask_number_list(
                "Enter job numbers it depends on, separated by commas: ",
                1, i,
            )
            dependencies = [f"J{d}" for d in deps]

        jobs.append({"id": job_id, "operations": operations,
                     "dependencies": dependencies})

    return jobs, machines


def validate_problem(jobs, machines):
    errors = []
    if not machines:
        errors.append("There must be at least one machine.")
    if len(set(machines)) != len(machines):
        errors.append("Machine names must be unique.")
    if not jobs:
        errors.append("There must be at least one job.")

    ids = [j.get("id") for j in jobs]
    if len(set(ids)) != len(ids):
        errors.append("Job ids must be unique.")
    known = set(ids)

    for job in jobs:
        jid = job.get("id")
        ops = job.get("operations") or []
        if not ops:
            errors.append(f"{jid}: needs at least one operation.")
        op_ids = [op.get("id") for op in ops]
        if len(set(op_ids)) != len(op_ids):
            errors.append(f"{jid}: operation ids must be unique.")
        for op in ops:
            duration = op.get("duration")
            if not isinstance(duration, int) or duration < 1:
                errors.append(f"{jid} {op.get('id')}: duration must be an "
                              f"integer >= 1.")
            for m in op.get("machines", []):
                if m not in machines:
                    errors.append(f"{jid} {op.get('id')}: unknown machine {m}.")
        for dep in job.get("dependencies", []):
            if dep not in known:
                errors.append(f"{jid}: depends on unknown job {dep}.")
            if dep == jid:
                errors.append(f"{jid}: cannot depend on itself.")

    if not errors and _has_cycle(jobs):
        errors.append("Job dependencies contain a cycle.")
    return errors


def _has_cycle(jobs):
    deps = {j["id"]: list(j.get("dependencies", [])) for j in jobs}
    state = {}

    def visit(node):
        if state.get(node) == 2:
            return False
        if state.get(node) == 1:
            return True
        state[node] = 1
        if any(visit(d) for d in deps[node]):
            return True
        state[node] = 2
        return False

    return any(visit(j) for j in deps)


def allowed_machines(operation, machines):
    return operation.get("machines") or machines


def check_schedule(schedule, jobs, machines):
    jobs_by_id = {j["id"]: j for j in jobs}
    expected = {(j["id"], op["id"]) for j in jobs for op in j["operations"]}
    problems = []

    seen = set()
    for task in schedule:
        try:
            jid, oid = task["job"], task["operation"]
            machine, start, end = task["machine"], task["start"], task["end"]
        except KeyError as missing:
            problems.append(f"Task {task} is missing field {missing}.")
            continue
        if jid not in jobs_by_id:
            problems.append(f"Unknown job {jid}.")
            continue
        operation = next((o for o in jobs_by_id[jid]["operations"]
                          if o["id"] == oid), None)
        if operation is None:
            problems.append(f"Unknown operation {jid} {oid}.")
            continue
        if (jid, oid) in seen:
            problems.append(f"{jid} {oid} is scheduled more than once.")
        seen.add((jid, oid))
        if machine not in machines:
            problems.append(f"{jid} {oid}: unknown machine {machine}.")
        elif machine not in allowed_machines(operation, machines):
            problems.append(f"{jid} {oid}: not allowed on {machine}.")
        if start < 0:
            problems.append(f"{jid} {oid}: starts before time 0.")
        if end - start != operation["duration"]:
            problems.append(f"{jid} {oid}: length {end - start} != "
                            f"duration {operation['duration']}.")

    for jid, oid in sorted(expected - seen):
        problems.append(f"{jid} {oid} is not scheduled.")
    if problems:
        return problems


    for machine in machines:
        tasks = sorted((t for t in schedule if t["machine"] == machine),
                       key=lambda t: t["start"])
        for a, b in zip(tasks, tasks[1:]):
            if a["end"] > b["start"]:
                problems.append(
                    f"{machine}: {a['job']} {a['operation']} overlaps "
                    f"{b['job']} {b['operation']}.")

    by_job = {}
    for t in schedule:
        by_job.setdefault(t["job"], {})[t["operation"]] = t
    for job in jobs:
        ops = [by_job[job["id"]][op["id"]] for op in job["operations"]]
        for a, b in zip(ops, ops[1:]):
            if a["end"] > b["start"]:
                problems.append(
                    f"{job['id']}: {b['operation']} starts before "
                    f"{a['operation']} finishes.")
        for dep in job.get("dependencies", []):
            last = by_job[dep][jobs_by_id[dep]["operations"][-1]["id"]]
            if ops[0]["start"] < last["end"]:
                problems.append(
                    f"{job['id']} starts before its dependency {dep} "
                    f"finishes.")
    return problems


def validate_schedule(schedule, jobs, machines):
    return not check_schedule(schedule, jobs, machines)
