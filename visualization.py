import altair as alt
import pandas as pd
import streamlit as st

import comparison
from problem import validate_problem
from results.results import calculate_statistics
from samples import load_samples, load_sizes

st.set_page_config(page_title="Job Scheduling Solver", layout="wide")


def gantt_frame(schedule):
    return pd.DataFrame(schedule).rename(columns={"job": "Job"})


def gantt_chart(schedule, machines):
    df = gantt_frame(schedule)
    df["label"] = df["Job"] + " " + df["operation"]
    return (alt.Chart(df).mark_bar().encode(
        x=alt.X("start:Q", title="Time"), x2="end:Q",
        y=alt.Y("machine:N", sort=machines, title="Machine"),
        color=alt.Color("Job:N"),
        tooltip=["Job", "operation", "machine", "start", "end"],
    ).properties(height=40 * max(len(machines), 2) + 60))


def summary_frame(summary):
    rows = []
    for s in summary:
        rows.append({
            "Algorithm": s["algorithm"],
            "Valid runs": f'{s["valid_count"]}/{s["total_runs"]}',
            "Optimal": {None: "-", True: "Yes", False: "No"}[s["optimal"]],
            "Avg makespan": s["makespan"], "Best makespan": s["best_makespan"],
            "Stdev": s["makespan_stdev"], "Gap to best (%)": s["gap_to_best"],
            "Utilization (%)": s["utilization"],
            "Load balance (%)": s["load_balance"],
            "Avg time (s)": s["avg_execution_time"],
        })
    return pd.DataFrame(rows)


def manual_input():
    c1, c2 = st.columns(2)
    n_jobs = c1.number_input("Number of jobs", 1, 30, 3)
    n_machines = c2.number_input("Number of machines", 1, 15, 2)
    machines = [f"M{i + 1}" for i in range(int(n_machines))]
    restrict = st.checkbox("Some operations need specific machines")
    jobs = []
    for i in range(int(n_jobs)):
        jid = f"J{i + 1}"
        with st.expander(jid, expanded=i < 2):
            n_ops = int(st.number_input(f"Operations of {jid}", 1, 10, 2,
                                        key=f"nops{i}"))
            operations = []
            for k in range(n_ops):
                cols = st.columns([1, 2])
                duration = int(cols[0].number_input(
                    f"{jid} O{k + 1} duration", 1, 999, 3, key=f"d{i}_{k}"))
                operation = {"id": f"O{k + 1}", "duration": duration}
                if restrict:
                    allowed = cols[1].multiselect(
                        f"{jid} O{k + 1} allowed machines (empty = any)",
                        machines, key=f"m{i}_{k}")
                    if allowed:
                        operation["machines"] = allowed
                operations.append(operation)
            deps = []
            if i > 0:
                deps = st.multiselect(f"{jid} depends on",
                                      [f"J{d + 1}" for d in range(i)],
                                      key=f"dep{i}")
            jobs.append({"id": jid, "operations": operations,
                         "dependencies": deps})
    return jobs, machines, "manual"


DATASET_PATH = "dataset_clean.csv"


@st.cache_data(show_spinner=False)
def _dataset(path, restricted):
    return (load_samples(path, use_machine_restrictions=restricted),
            load_sizes(path))


def dataset_input():
    restricted = st.checkbox("Use the machine given by the dataset "
                             "(restricted machines)")
    samples, sizes = _dataset(DATASET_PATH, restricted)
    size = st.selectbox("Size class", ["Small", "Medium", "Large"])
    names = sorted(n for n in samples if sizes[n] == size)
    name = st.selectbox("Instance", names)
    jobs, machines = samples[name]
    return jobs, machines, name


st.title("Job Scheduling Problem Solver")
st.caption("Backtracking Search  |  Genetic Algorithm  |  Memetic Algorithm "
           "- objective: minimise the makespan")

source = st.sidebar.radio("Problem source",
                          ["Manual input", "Dataset"])
algorithms = st.sidebar.multiselect("Algorithms", comparison.ALL_ALGORITHMS,
                                    default=comparison.ALL_ALGORITHMS)
defaults = comparison.default_settings()
with st.sidebar.expander("Parameters"):
    s = dict(defaults)
    s["runs"] = st.number_input("GA / MA runs", 1, 30, defaults["runs"])
    s["time_limit"] = st.number_input("GA / MA time limit (s)", 0.2, 120.0,
                                      defaults["time_limit"])
    stop_by = st.radio("GA / MA stop by", ["Time limit", "Number of generations"],
                       horizontal=True)
    if stop_by == "Number of generations":
        s["generations"] = int(st.number_input("Generations", 1, 100000, 100))
        s["time_limit"] = None
    s["population_size"] = st.number_input("Population size", 4, 500,
                                           defaults["population_size"])
    s["crossover_rate"] = st.slider("Crossover rate", 0.0, 1.0,
                                    defaults["crossover_rate"])
    s["mutation_rate"] = st.slider("Mutation rate", 0.0, 1.0,
                                   defaults["mutation_rate"])
    s["elite_size"] = st.number_input("Elite size", 0, 50, defaults["elite_size"])
    s["selection"] = st.selectbox("Parent selection",
                                  ["tournament", "roulette", "rank"])
    s["tournament_size"] = st.number_input("Tournament size", 2, 20,
                                           defaults["tournament_size"])
    s["mutation_type"] = st.selectbox("Mutation",
                                      ["both", "swap", "machine", "inversion"])
    s["local_search_iterations"] = st.number_input(
        "MA local-search iterations", 1, 100, defaults["local_search_iterations"])
    s["local_search_rate"] = st.slider("MA local-search rate", 0.0, 1.0,
                                       defaults["local_search_rate"])
    s["backtracking_time_limit"] = st.number_input(
        "Backtracking time limit (s)", 1.0, 600.0,
        defaults["backtracking_time_limit"])

if source == "Manual input":
    jobs, machines, label = manual_input()
else:
    jobs, machines, label = dataset_input()

n_ops = sum(len(j["operations"]) for j in jobs)
st.info(f"**{label}**: {len(jobs)} jobs, {len(machines)} machines, "
        f"{n_ops} operations")

if st.button("Solve", type="primary"):
    errors = validate_problem(jobs, machines)
    if errors:
        st.error("Invalid problem:\n\n" + "\n".join(f"- {e}" for e in errors))
    elif not algorithms:
        st.warning("Select at least one algorithm.")
    else:
        with st.spinner("Running the algorithms..."):
            records = comparison.compare_algorithms(
                jobs, machines, s, label, algorithms)
        st.session_state["records"] = records
        st.session_state["machines"] = machines

records = st.session_state.get("records")
if records:
    machines = st.session_state["machines"]
    summary = calculate_statistics(records)
    st.subheader("Comparison")
    st.dataframe(summary_frame(summary), hide_index=True)
    st.caption("Optimal = Yes: exhaustive search finished (proven optimum). "
               "No: it stopped at its limit, so its result is only the best "
               "found. '-': the algorithm cannot prove optimality.")

    failed = [r for r in records if not r["valid"]]
    if failed:
        st.warning(f"{len(failed)} run(s) failed, first message: "
                   f"{failed[0]['error']}")

    st.subheader("Best schedule per algorithm")
    for item in summary:
        runs = [r for r in records if r["algorithm"] == item["algorithm"]
                and r["valid"]]
        if not runs:
            continue
        best = min(runs, key=lambda r: r["makespan"])
        st.markdown(f"**{item['algorithm']}** - makespan {best['makespan']}")
        st.altair_chart(gantt_chart(best["schedule"], machines),
                        use_container_width=True)
        with st.expander("Schedule table"):
            st.dataframe(gantt_frame(best["schedule"])
                         .sort_values(["start", "machine"]), hide_index=True)


    for algo in (comparison.GENETIC, comparison.MEMETIC):
        histories = [r["history"] for r in records
                     if r["algorithm"] == algo and r["history"]]
        if not histories:
            continue
        length = min(len(h) for h in histories)
        rows = [{"Generation": g + 1, "Run": f"run {k + 1}", "Makespan": h[g],
                 "kind": "single run"}
                for k, h in enumerate(histories) for g in range(length)]
        rows += [{"Generation": g + 1, "Run": "mean", "kind": "mean",
                  "Makespan": sum(h[g] for h in histories) / len(histories)}
                 for g in range(length)]
        frame = pd.DataFrame(rows)
        st.subheader(f"{algo} - convergence over generations")
        y = alt.Y("Makespan:Q", scale=alt.Scale(zero=False),
                  title="Best makespan so far")
        runs_layer = alt.Chart(frame[frame["kind"] == "single run"]).mark_line(
            opacity=0.3).encode(x="Generation:Q", y=y, detail="Run:N")
        mean_layer = alt.Chart(frame[frame["kind"] == "mean"]).mark_line(
            strokeWidth=3, color="red").encode(x="Generation:Q", y=y)
        st.altair_chart(runs_layer + mean_layer, use_container_width=True)
        st.caption(f"{len(histories)} runs, first {length} generations "
                   "(thin = single runs, red = mean).")

    runs_frame = pd.DataFrame([{k: r[k] for k in (
        "instance", "algorithm", "run", "seed", "valid", "optimal", "makespan",
        "fitness", "utilization", "load_balance", "execution_time", "nodes",
        "error")} for r in records])
    st.download_button("Download runs as CSV",
                       runs_frame.to_csv(index=False).encode("utf-8"),
                       "runs.csv", "text/csv")
